#!/usr/bin/python3
"""Controlled public-image custody and a read-only offline guest registry.

The fetcher is trusted provisioning code, never an untrusted test guest. It
uses anonymous, certificate-verified Skopeo without a Docker socket or inherited
credentials. Live download requires separate review of the fetcher confinement.
The guest registry has no outbound networking and serves only hash-bound files.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import http.client
import http.server
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import signal
import socketserver
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

SHA = re.compile(r'sha256:[0-9a-f]{64}\Z')
NAME = re.compile(r'[a-z0-9]+(?:[._-][a-z0-9]+)*\Z')
TAG = re.compile(r'[0-9][A-Za-z0-9_.-]{0,127}\Z')
MAX_METADATA = 1024 * 1024
MAX_SCRATCH = 2 * 1024**3
MAX_ARCHIVE = 1024**3
MAX_DECLARED = 1024**3
MAX_DISK = 4 * 1024**3
INDEX_TYPES = {'application/vnd.docker.distribution.manifest.list.v2+json',
               'application/vnd.oci.image.index.v1+json'}
IMAGE_TYPES = {'application/vnd.docker.distribution.manifest.v2+json',
               'application/vnd.oci.image.manifest.v1+json'}


class ArtifactError(Exception):
    """A content-free rejection; never include source errors or credentials."""


def require(condition):
    if not condition:
        raise ArtifactError()


def strict_json(raw):
    require(len(raw) <= MAX_METADATA)
    def pairs(values):
        result = {}
        for key, value in values:
            require(key not in result)
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise ArtifactError() from None


def digest(raw):
    return 'sha256:' + hashlib.sha256(raw).hexdigest()


def hash_file(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1)
        checksum = hashlib.sha256()
        with os.fdopen(descriptor, 'rb', closefd=False) as source:
            for chunk in iter(lambda: source.read(65536), b''):
                checksum.update(chunk)
        after = os.fstat(descriptor)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns))
        return {'bytes': before.st_size, 'sha256': checksum.hexdigest()}
    finally:
        os.close(descriptor)


def read_metadata(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_METADATA)
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            data = stream.read(MAX_METADATA + 1)
        require(len(data) <= MAX_METADATA)
        return data
    finally:
        os.close(descriptor)


@dataclass(frozen=True)
class Reference:
    original: str
    repository: str
    tag: str | None
    digest: str | None

    @property
    def canonical(self):
        return 'docker.io/' + self.repository + (':' + self.tag if self.tag else '') + ('@' + self.digest if self.digest else '')


def parse_reference(value):
    require(isinstance(value, str) and len(value) <= 300 and value.isascii()
            and not any(char.isspace() for char in value) and value.count('@') <= 1)
    name, separator, pinned = value.partition('@')
    require(not separator or SHA.fullmatch(pinned))
    tag = None
    if ':' in name:
        require(name.count(':') == 1)
        name, tag = name.rsplit(':', 1)
        require(TAG.fullmatch(tag) is not None and tag.lower() != 'latest')
    require(tag is not None or bool(separator))
    if name.startswith('docker.io/'):
        name = name[len('docker.io/'):]
    parts = name.split('/')
    if len(parts) == 1:
        parts.insert(0, 'library')
    require(len(parts) == 2 and parts[0] in ('library', 'testcontainers')
            and all(NAME.fullmatch(part) for part in parts))
    return Reference(value, '/'.join(parts), tag, pinned if separator else None)


def parse_recipe(raw, expected_hash):
    require(re.fullmatch(r'[0-9a-f]{64}', expected_hash) is not None
            and hashlib.sha256(raw).hexdigest() == expected_hash and len(raw) <= 16384)
    data = strict_json(raw)
    require(isinstance(data, dict) and data.keys() <= {'version', 'architecture', 'images'}
            and type(data.get('version')) is int and data['version'] == 1
            and data.get('architecture', 'amd64') in ('amd64', 'arm64')
            and isinstance(data.get('images'), list) and 1 <= len(data['images']) <= 4)
    references = [parse_reference(value) for value in data['images']]
    require(len({reference.canonical for reference in references}) == len(references))
    return data.get('architecture', 'amd64'), references


def tree_bytes(root):
    total, count = 0, 0
    for directory, names, files in os.walk(root, followlinks=False):
        for name in names + files:
            info = (Path(directory) / name).lstat()
            require(stat.S_ISDIR(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink == 1))
            count += 1
            total += info.st_size if stat.S_ISREG(info.st_mode) else 0
            require(count <= 2048 and total <= MAX_SCRATCH)
    return total


class Skopeo:
    def __init__(self, scratch, references, architecture, binary='/usr/bin/skopeo'):
        self.scratch, self.architecture, self.binary = Path(scratch), architecture, binary
        self.config = self.scratch / 'config'
        self.config.mkdir(mode=0o700)
        (self.config / 'auth.json').write_text('{"auths":{}}')
        (self.config / 'registries.d').mkdir()
        # Unsigned public images are accepted only in the operator-selected
        # exact repositories; immutable manifest/config/layer digests are then
        # checked. This is not a signature-verification claim.
        image_policy = {'default': [{'type': 'reject'}], 'transports': {
            'docker': {'docker.io/' + reference.repository: [{'type': 'insecureAcceptAnything'}]
                       for reference in references},
            'dir': {str(self.scratch): [{'type': 'insecureAcceptAnything'}]}}}
        (self.config / 'policy.json').write_text(json.dumps(image_policy))
        self.environment = {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'HOME': str(self.config),
                            'XDG_CONFIG_HOME': str(self.config), 'XDG_RUNTIME_DIR': str(self.config),
                            'REGISTRY_AUTH_FILE': str(self.config / 'auth.json'),
                            'TMPDIR': str(self.scratch)}

    def run(self, args, timeout=900):
        # No shell, proxy environment, host auth configuration, or daemon
        # transport is accepted. The caller can select neither executable nor
        # extra CLI flags through an image reference.
        command = [self.binary, '--override-os', 'linux', '--override-arch', self.architecture,
                   '--policy', str(self.config / 'policy.json'), '--registries.d', str(self.config / 'registries.d'),
                   '--tmpdir', str(self.scratch), '--command-timeout', str(timeout) + 's', *args]
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, env=self.environment,
                                   start_new_session=True)
        output, errors = bytearray(), 0
        deadline = time.monotonic() + timeout
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ, True)
        selector.register(process.stderr, selectors.EVENT_READ, False)
        try:
            while selector.get_map():
                require(time.monotonic() < deadline)
                tree_bytes(self.scratch)
                for key, _ in selector.select(0.1):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                    elif key.data:
                        output.extend(chunk)
                    else:
                        errors += len(chunk)
                    require(len(output) <= MAX_METADATA and errors <= 65536)
            require(process.wait(timeout=max(1, deadline - time.monotonic())) == 0)
            tree_bytes(self.scratch)
            return bytes(output)
        except BaseException:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.wait()
            raise
        finally:
            selector.close()
            process.stdout.close()
            process.stderr.close()

    def inspect(self, source):
        return self.run(['inspect', '--raw', '--no-creds', '--tls-verify=true',
                         '--authfile', str(self.config / 'auth.json'), 'docker://' + source], timeout=60)

    def directory(self, source, destination):
        self.run(['copy', '--quiet', '--preserve-digests', '--src-no-creds', '--src-tls-verify=true',
                  '--authfile', str(self.config / 'auth.json'), 'docker://' + source, 'dir:' + str(destination)])

    def archive(self, source, destination, reference):
        self.run(['copy', '--quiet', 'dir:' + str(source),
                  'docker-archive:' + str(destination) + ':docker.io/' + reference.repository + ':' + reference.tag])


def selected_manifest(reference, architecture, skopeo):
    # Docker transport in the pinned containers/image rejects a combined
    # tag+digest reference. The tag is retained only for the offline registry
    # and archive; acquisition uses the approved immutable digest directly.
    source = ('docker.io/' + reference.repository + '@' + reference.digest
              if reference.digest else reference.canonical)
    top = skopeo.inspect(source)
    top_digest = digest(top)
    require(reference.digest is None or top_digest == reference.digest)
    data = strict_json(top)
    require(isinstance(data, dict) and data.get('schemaVersion') == 2)
    if data.get('mediaType') in INDEX_TYPES:
        require(isinstance(data.get('manifests'), list) and 1 <= len(data['manifests']) <= 64)
        matches = [entry for entry in data['manifests'] if isinstance(entry, dict)
                   and entry.get('platform', {}).get('os') == 'linux'
                   and entry.get('platform', {}).get('architecture') == architecture]
        require(len(matches) == 1 and SHA.fullmatch(matches[0].get('digest', '')))
        chosen_digest = matches[0]['digest']
        chosen = skopeo.inspect('docker.io/' + reference.repository + '@' + chosen_digest)
        require(digest(chosen) == chosen_digest)
        selected = strict_json(chosen)
    else:
        chosen, chosen_digest, selected = top, top_digest, data
    require(isinstance(selected, dict) and selected.get('schemaVersion') == 2
            and selected.get('mediaType') in IMAGE_TYPES
            and isinstance(selected.get('config'), dict) and isinstance(selected.get('layers'), list)
            and len(selected['layers']) <= 128)
    descriptors = [selected['config'], *selected['layers']]
    for descriptor in descriptors:
        require(isinstance(descriptor, dict) and SHA.fullmatch(descriptor.get('digest', ''))
                and type(descriptor.get('size')) is int and 0 < descriptor['size'] <= MAX_DECLARED
                and not descriptor.get('urls'))
    require(selected['config']['size'] <= MAX_METADATA
            and sum(item['size'] for item in descriptors) <= MAX_DECLARED)
    return top, top_digest, chosen, chosen_digest, selected


def safe_tar_name(name):
    path = PurePosixPath(name)
    require(isinstance(name, str) and len(name) <= 256 and not path.is_absolute()
            and all(part not in ('', '.', '..') for part in path.parts)
            and str(path) == name.rstrip('/'))
    return name.rstrip('/')


def verify_archive(path, expected_config, expected_diffs, reference):
    require(path.stat().st_size <= MAX_ARCHIVE)
    hashes, captured, seen, count, total = {}, {}, set(), 0, 0
    with tarfile.open(path, 'r|') as archive:
        for member in archive:
            count += 1
            require(count <= 1024)
            name = safe_tar_name(member.name)
            require(name not in seen)
            seen.add(name)
            if member.issym():
                # Skopeo writes these exact legacy compatibility links after
                # the physical, uncompressed layer. Never extract/follow a
                # link, accept link chains, or use one as a manifest layer.
                require(re.fullmatch(r'[0-9a-f]{64}/layer\.tar', name) is not None
                        and re.fullmatch(r'\.\./[0-9a-f]{64}\.tar', member.linkname) is not None
                        and member.size == 0)
                target = member.linkname[3:]
                expected = 'sha256:' + target[:-4]
                require(expected in expected_diffs and hashes.get(target) == expected)
                continue
            require(member.isdir() or member.isfile())
            if member.isdir():
                continue
            total += member.size
            require(total <= MAX_ARCHIVE)
            stream = archive.extractfile(member)
            checksum = hashlib.sha256()
            payload = bytearray()
            for chunk in iter(lambda: stream.read(65536), b''):
                checksum.update(chunk)
                if name == 'manifest.json' or name == expected_config[7:] + '.json':
                    payload.extend(chunk)
                    require(len(payload) <= MAX_METADATA)
            hashes[name] = 'sha256:' + checksum.hexdigest()
            if payload:
                captured[name] = bytes(payload)
    entries = strict_json(captured.get('manifest.json', b''))
    require(isinstance(entries, list) and len(entries) == 1 and isinstance(entries[0], dict))
    entry = entries[0]
    config = entry.get('Config')
    require(config == expected_config[7:] + '.json' and hashes.get(config) == expected_config)
    require(strict_json(captured[config]).get('rootfs', {}).get('diff_ids') == expected_diffs
            and isinstance(entry.get('Layers'), list) and len(entry['Layers']) == len(expected_diffs))
    for name, expected in zip(entry['Layers'], expected_diffs):
        require(hashes.get(safe_tar_name(name)) == expected)
    tags = entry.get('RepoTags')
    require(isinstance(tags, list) and len(tags) == 1)
    tag = parse_reference(tags[0])
    require(tag.repository == reference.repository and tag.tag == reference.tag and tag.digest is None)


def write_new(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())


def file_entry(root, path):
    return {'file': str(path.relative_to(root)), **hash_file(path)}


def fetch_assets(recipe, expected_hash, assets, scratch, skopeo_factory=Skopeo):
    architecture, references = parse_recipe(recipe, expected_hash)
    assets, scratch = Path(assets), Path(scratch)
    assets.mkdir(mode=0o700)
    (assets / 'blobs').mkdir(mode=0o700)
    (assets / 'manifests').mkdir(mode=0o700)
    registry = {'version': 1, 'architecture': architecture, 'repositories': {}, 'blobs': {}}
    images, provenance, declared_total = [], [], 0
    skopeo = skopeo_factory(scratch, references, architecture)
    for index, reference in enumerate(references):
        top, top_hash, chosen, chosen_hash, manifest = selected_manifest(reference, architecture, skopeo)
        declared_total += sum(entry['size'] for entry in [manifest['config'], *manifest['layers']])
        require(declared_total <= MAX_DECLARED)
        staged = scratch / ('stage-' + str(index))
        skopeo.directory('docker.io/' + reference.repository + '@' + chosen_hash, staged)
        require(read_metadata(staged / 'manifest.json') == chosen)
        repo = registry['repositories'].setdefault(reference.repository,
                {'references': {}, 'manifests': {}, 'blobs': []})
        for raw, checksum in ((top, top_hash), (chosen, chosen_hash)):
            path = assets / 'manifests' / (checksum[7:] + '.json')
            if not path.exists():
                write_new(path, raw)
            item = file_entry(assets, path)
            item['media_type'] = strict_json(raw)['mediaType']
            repo['manifests'][checksum] = item
            repo['references'][checksum] = checksum
        if reference.tag:
            require(reference.tag not in repo['references'] or repo['references'][reference.tag] == top_hash)
            repo['references'][reference.tag] = top_hash
        for descriptor in [manifest['config'], *manifest['layers']]:
            checksum = descriptor['digest']
            source = staged / checksum[7:]
            checked = hash_file(source)
            require(checked['bytes'] == descriptor['size'] and checked['sha256'] == checksum[7:])
            destination = assets / 'blobs' / checksum[7:]
            if not destination.exists():
                with source.open('rb') as stream:
                    descriptor_out = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                    with os.fdopen(descriptor_out, 'wb') as target:
                        for chunk in iter(lambda: stream.read(65536), b''):
                            target.write(chunk)
            final_entry = file_entry(assets, destination)
            require(final_entry['sha256'] == checksum[7:] and final_entry['bytes'] == descriptor['size'])
            registry['blobs'][checksum] = final_entry
            if checksum not in repo['blobs']:
                repo['blobs'].append(checksum)
        image_id = manifest['config']['digest']
        config = strict_json(read_metadata(assets / 'blobs' / image_id[7:]))
        require(config.get('architecture') == architecture and config.get('os') == 'linux'
                and isinstance(config.get('rootfs', {}).get('diff_ids'), list)
                and len(config['rootfs']['diff_ids']) == len(manifest['layers'])
                and all(isinstance(value, str) and SHA.fullmatch(value) for value in config['rootfs']['diff_ids']))
        if reference.tag:
            archive = assets / ('image-' + str(index) + '.tar')
            skopeo.archive(staged, archive, reference)
            verify_archive(archive, image_id, config['rootfs']['diff_ids'], reference)
            images.append({**file_entry(assets, archive), 'image_id': image_id})
        provenance.append({'reference': reference.original, 'canonical_reference': reference.canonical,
                           'source_digest': top_hash, 'selected_manifest_digest': chosen_hash,
                           'image_id': image_id, 'digest_lookup': 'offline-registry'})
        tree_bytes(scratch)
    registry_raw = (json.dumps(registry, sort_keys=True, separators=(',', ':')) + '\n').encode()
    write_new(assets / 'registry.json', registry_raw)
    manifest = {'version': 1, 'images': images, 'registry': file_entry(assets, assets / 'registry.json')}
    write_new(assets / 'manifest.json', (json.dumps(manifest, sort_keys=True) + '\n').encode())
    write_new(assets / 'provenance.json', (json.dumps({'version': 1, 'recipe_sha256': expected_hash,
              'architecture': architecture, 'images': provenance}, sort_keys=True) + '\n').encode())
    return manifest, provenance


class RegistryStore:
    def __init__(self, root, expected_hash, require_readonly=True):
        self.root = Path(root)
        require(re.fullmatch(r'[0-9a-f]{64}', expected_hash) is not None)
        if require_readonly:
            require(bool(os.statvfs(self.root).f_flag & os.ST_RDONLY))
        raw = read_metadata(self.root / 'registry.json')
        require(len(raw) <= MAX_METADATA and hashlib.sha256(raw).hexdigest() == expected_hash)
        data = strict_json(raw)
        require(isinstance(data, dict) and data.keys() == {'version', 'architecture', 'repositories', 'blobs'}
                and type(data['version']) is int and data['version'] == 1
                and data['architecture'] in ('amd64', 'arm64')
                and isinstance(data['repositories'], dict) and 1 <= len(data['repositories']) <= 4
                and isinstance(data['blobs'], dict) and len(data['blobs']) <= 512)
        self.data = data
        self.identities = {}
        for checksum, item in data['blobs'].items():
            require(isinstance(checksum, str) and SHA.fullmatch(checksum)
                    and isinstance(item, dict) and item.get('file') == 'blobs/' + checksum[7:])
            self.validate_file(item, checksum, False)
        for name, repo in data['repositories'].items():
            require(parse_reference('docker.io/' + name + ':1').repository == name
                    and isinstance(repo, dict) and repo.keys() == {'references', 'manifests', 'blobs'}
                    and isinstance(repo['references'], dict) and len(repo['references']) <= 32
                    and isinstance(repo['manifests'], dict) and len(repo['manifests']) <= 8
                    and isinstance(repo['blobs'], list) and len(repo['blobs']) <= 256)
            for checksum, item in repo['manifests'].items():
                require(isinstance(checksum, str) and SHA.fullmatch(checksum)
                        and isinstance(item, dict) and item.get('file') == 'manifests/' + checksum[7:] + '.json')
                self.validate_file(item, checksum, True)
            for ref, checksum in repo['references'].items():
                require((SHA.fullmatch(ref) or TAG.fullmatch(ref)) and checksum in repo['manifests'])
            require(all(checksum in data['blobs'] for checksum in repo['blobs']))

    def validate_file(self, item, checksum, manifest):
        keys = {'file', 'bytes', 'sha256', 'media_type'} if manifest else {'file', 'bytes', 'sha256'}
        require(isinstance(item, dict) and item.keys() == keys and type(item['bytes']) is int
                and 0 < item['bytes'] <= MAX_DECLARED and item['sha256'] == checksum[7:])
        if manifest:
            require(item['media_type'] in INDEX_TYPES | IMAGE_TYPES)
        path = self.root / item['file']
        require(not path.parent.is_symlink() and not path.is_symlink())
        observed = hash_file(path)
        require(observed['bytes'] == item['bytes'] and observed['sha256'] == item['sha256'])
        info = path.stat()
        self.identities[item['file']] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    def resolve(self, target):
        require(isinstance(target, str) and len(target) <= 512 and '%' not in target)
        path, separator, query = target.partition('?')
        require(not separator or query == 'ns=docker.io')
        if path == '/v2/':
            return None, None, None
        match = re.fullmatch(r'/v2/([a-z0-9._-]+/[a-z0-9._-]+)/(manifests|blobs)/([^/?]+)', path)
        require(match is not None)
        name, kind, ref = match.groups()
        repo = self.data['repositories'].get(name)
        require(repo is not None)
        if kind == 'manifests':
            checksum = repo['references'].get(ref)
            require(checksum is not None)
            item = repo['manifests'][checksum]
            return item, checksum, item['media_type']
        require(SHA.fullmatch(ref) and ref in repo['blobs'])
        return self.data['blobs'][ref], ref, 'application/octet-stream'

    def open(self, item):
        descriptor = os.open(self.root / item['file'], os.O_RDONLY | os.O_NOFOLLOW)
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) != self.identities[item['file']]:
            os.close(descriptor)
            raise ArtifactError()
        return os.fdopen(descriptor, 'rb')


def byte_range(value, size):
    if value is None:
        return 0, size - 1, 200
    require(isinstance(value, str) and len(value) <= 64)
    match = re.fullmatch(r'bytes=([0-9]{0,20})-([0-9]{0,20})', value)
    require(match is not None and bool(match[1] or match[2]))
    if not match[1]:
        suffix = int(match[2])
        require(suffix > 0)
        return max(0, size - suffix), size - 1, 206
    start = int(match[1])
    end = min(int(match[2]), size - 1) if match[2] else size - 1
    require(0 <= start <= end < size)
    return start, end, 206


class OfflineRegistry(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    block_on_close = False
    request_queue_size = 8

    def __init__(self, store):
        self.store, self.slots = store, threading.BoundedSemaphore(16)
        self.lock, self.served, self.requests = threading.Lock(), 0, 0
        super().__init__(('127.0.0.1', 5000), RegistryHandler)
        self.timeout = 1

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(10)
        return connection, address

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        pass  # Never log an untrusted request/credential header.

    def reserve(self, size):
        with self.lock:
            self.requests += 1
            require(self.requests <= 8192 and self.served + size <= 8 * 1024**3)
            self.served += size


class HeaderReader:
    def __init__(self, source):
        self.source, self.total = source, 0

    def readline(self, limit=-1):
        maximum = min(4097, 8193 - self.total, limit if limit >= 0 else 4097)
        if maximum <= 0:
            raise http.client.LineTooLong('header')
        line = self.source.readline(maximum)
        self.total += len(line)
        if len(line) > 4096 or self.total > 8192:
            raise http.client.LineTooLong('header')
        return line


class RegistryHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def log_request(self, *args):
        pass

    def parse_request(self):
        if len(self.raw_requestline) > 4096:
            self.request_version = 'HTTP/1.1'
            self.reply(414)
            return False
        original = self.rfile
        self.rfile = HeaderReader(original)
        try:
            return super().parse_request()
        finally:
            self.rfile = original

    def send_error(self, code, message=None, explain=None):
        self.reply(code)

    def reply(self, status_code, size=0, content_type='application/octet-stream', checksum=None, range_header=None):
        self.send_response(status_code)
        self.send_header('Content-Length', str(size))
        self.send_header('Content-Type', content_type)
        self.send_header('Docker-Distribution-Api-Version', 'registry/2.0')
        self.send_header('Connection', 'close')
        if checksum:
            self.send_header('Docker-Content-Digest', checksum)
        if range_header:
            self.send_header('Content-Range', range_header)
        self.end_headers()
        self.close_connection = True

    def do_GET(self):
        self.read_only_request(False)

    def do_HEAD(self):
        self.read_only_request(True)

    def read_only_request(self, head):
        try:
            require(len(self.raw_requestline) <= 4096 and len(self.headers) <= 32
                    and sum(len(key) + len(value) for key, value in self.headers.items()) <= 8192
                    and not self.headers.get('Transfer-Encoding')
                    and self.headers.get('Content-Length', '0') == '0')
            item, checksum, content_type = self.server.store.resolve(self.path)
            if item is None:
                self.server.reserve(1024)
                self.reply(200)
                return
            try:
                start, end, status_code = byte_range(self.headers.get('Range'), item['bytes'])
            except ArtifactError:
                self.reply(416)
                return
            length = end - start + 1
            self.server.reserve(1024 + (0 if head else length))
            with self.server.store.open(item) as stream:
                self.reply(status_code, length, content_type, checksum,
                           'bytes ' + str(start) + '-' + str(end) + '/' + str(item['bytes']) if status_code == 206 else None)
                if not head:
                    stream.seek(start)
                    remaining = length
                    while remaining:
                        chunk = stream.read(min(65536, remaining))
                        require(bool(chunk))
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
        except ArtifactError:
            self.reply(404)

    def do_POST(self):
        self.reply(405)

    do_PUT = do_PATCH = do_DELETE = do_POST


def build_disk(recipe, expected_hash, output, scratch, skopeo_factory=Skopeo, mkfs=None):
    output, scratch = Path(output), Path(scratch)
    require(not output.exists() and output.name == 'assets.ext4' and scratch.is_dir()
            and not scratch.is_symlink() and not output.parent.is_symlink())
    # /scratch is required to be bounded by the external provisioner. Keeping
    # every downloaded blob/archive here avoids persistent scratch amplification.
    assets = scratch / 'assets'
    manifest, provenance = fetch_assets(recipe, expected_hash, assets, scratch, skopeo_factory)
    size = tree_bytes(scratch)
    capacity = max(64 * 1024**2, math.ceil((size * 1.15 + 32 * 1024**2) / (1024**2)) * 1024**2)
    require(capacity <= MAX_DISK)
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.ftruncate(descriptor, capacity)
    finally:
        os.close(descriptor)
    command = ['/sbin/mke2fs', '-q', '-t', 'ext4', '-F', '-m', '0', '-d', str(assets), str(output)]
    if mkfs is None:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=120,
                                env={'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'HOME': '/nonexistent'})
        require(result.returncode == 0)
    else:
        mkfs(command)
    checked = hash_file(output)
    receipt = {'version': 1, 'kind': 'kandev-offline-assets', 'recipe_sha256': expected_hash,
               'manifest_sha256': hash_file(assets / 'manifest.json')['sha256'],
               'registry_sha256': manifest['registry']['sha256'], 'disk_bytes': checked['bytes'],
               'disk_sha256': checked['sha256'], 'images': provenance}
    write_new(output.parent / 'receipt.json', (json.dumps(receipt, sort_keys=True) + '\n').encode())
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    build = commands.add_parser('build-disk')
    build.add_argument('--recipe', default='-')
    build.add_argument('--recipe-sha256', required=True)
    build.add_argument('--output', default='/out/assets.ext4')
    build.add_argument('--scratch', default='/scratch')
    serve = commands.add_parser('serve')
    serve.add_argument('--root', default='/opt/kandev-assets')
    serve.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.mode == 'build-disk':
            if args.recipe == '-':
                recipe = sys.stdin.buffer.read(16385)
            else:
                descriptor = os.open(args.recipe, os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(descriptor, 'rb') as source:
                    recipe = source.read(16385)
            print(json.dumps(build_disk(recipe, args.recipe_sha256, args.output, args.scratch), sort_keys=True))
        else:
            store = RegistryStore(args.root, args.manifest_sha256)
            deadline = time.monotonic() + 7200
            with OfflineRegistry(store) as server:
                print('{"version":1,"status":"ready","listen":"127.0.0.1:5000"}', flush=True)
                while time.monotonic() < deadline:
                    server.handle_request()
    except (ArtifactError, OSError, ValueError, subprocess.SubprocessError, tarfile.TarError):
        print('kandev-test-worker-artifacts: unavailable', file=sys.stderr)
        return 78
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
