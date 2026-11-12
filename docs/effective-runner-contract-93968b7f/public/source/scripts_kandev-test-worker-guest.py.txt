#!/usr/bin/env python3
"""Single-job control agent for a disposable KVM guest, not a host executor.

Wire format: a bounded JSON line, then source_bytes bytes of tar. Response is
a JSON line containing stdout_bytes/stderr_bytes, followed by those streams.
The exclusive virtio-serial channel belongs to the host's authenticated worker
controller. No TCP control listener, SSH key, host mount or host Docker socket
is created here. A fresh guest accepts exactly one job.

A caller may prepare only its own task-local Maven cache with:
  mvn -Dmaven.repo.local=<own_task_root>/.kandev-test-worker/maven-repository dependency:go-offline
This stages dependencies; it is not a test pass. The source archive/header hash
binds those cache bytes too. The guest links this confined cache into its fixed
HOME without changing native Maven argv. A root-manifest preloaded Maven cache
and a source-owned cache are mutually exclusive. No global host cache is read.
"""
from __future__ import annotations

import argparse
import grp
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import signal
import subprocess
import sys
import tarfile
import tempfile
import time

VERSION = 1
MAX_HEADER = 64 * 1024
MAX_SOURCE = 2 * 1024**3
MAX_EXPANDED_SOURCE = 4 * 1024**3
MAX_MEMBERS = 200000
MAX_OUTPUT = 16 * 1024**2
MAX_TIMEOUT = 3600
SHA256 = re.compile(r'^[0-9a-f]{64}$')
ENV_NAME = re.compile(r'^[A-Za-z_][A-Za-z_0-9]{0,127}$')
INIT = '''#!/bin/sh
set -eu
mount -o remount,rw /
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /dev/shm /sys/fs/cgroup /run /tmp
mount -t devpts devpts /dev/pts
mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /tmp
mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs /run
mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /dev/shm
mount -t cgroup2 cgroup2 /sys/fs/cgroup
hostname test-worker
printf '%s\\n' '127.0.0.1 localhost test-worker' '::1 localhost' > /etc/hosts
printf '%s\\n' 'nameserver 127.0.0.1' > /etc/resolv.conf
for module in virtio_console overlay bridge br_netfilter nf_tables ip_tables iptable_nat veth; do
    modprobe "$module" 2>/dev/null || true
done
ip link set lo up
echo 1 > /proc/sys/net/ipv4/ip_forward
python3 /usr/local/lib/kandev/test-worker-guest.py || true
sync
poweroff -f
while :; do sleep 1; done
'''


class ProtocolError(Exception):
    """A constant error code, never untrusted data or exception text."""


def require(condition, code):
    if not condition:
        raise ProtocolError(code)


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate_request_field')
        result[key] = value
    return result


def validate_request(request):
    require(isinstance(request, dict), 'invalid_request')
    required = {'version', 'argv', 'cwd', 'root', 'source_bytes', 'source_sha256', 'timeout_seconds'}
    require(required <= request.keys() <= required | {'environment'}, 'invalid_request_fields')
    require(type(request['version']) is int and request['version'] == VERSION, 'unsupported_protocol')
    argv = request['argv']
    require(isinstance(argv, list) and 1 <= len(argv) <= 512, 'invalid_argv')
    require(all(isinstance(arg, str) and '\x00' not in arg and len(arg.encode()) <= 16384 for arg in argv), 'invalid_argv')
    root, cwd = request['root'], request['cwd']
    require(isinstance(root, str) and isinstance(cwd, str), 'invalid_source_paths')
    require(root.startswith('/data/tasks/') and len(PurePosixPath(root).parts) == 4
            and all(part not in ('.', '..') for part in root.split('/')[1:])
            and str(PurePosixPath(root)) == root and len(root) <= 1024, 'invalid_source_root')
    require(cwd == root or cwd.startswith(root + '/'), 'invalid_source_cwd')
    require(str(PurePosixPath(cwd)) == cwd and '..' not in PurePosixPath(cwd).parts
            and '\x00' not in cwd, 'invalid_source_cwd')
    require(type(request['source_bytes']) is int and 0 < request['source_bytes'] <= MAX_SOURCE, 'invalid_source_size')
    require(isinstance(request['source_sha256'], str) and SHA256.fullmatch(request['source_sha256']), 'invalid_source_digest')
    require(type(request['timeout_seconds']) is int and 1 <= request['timeout_seconds'] <= MAX_TIMEOUT, 'invalid_timeout')
    environment = request.get('environment', {})
    require(isinstance(environment, dict) and len(environment) <= 64, 'invalid_environment')
    require(all(isinstance(key, str) and ENV_NAME.fullmatch(key)
                and isinstance(value, str) and '\x00' not in value and len(value.encode()) <= 16384
                for key, value in environment.items()), 'invalid_environment')
    return request


def read_request(stream):
    header = stream.readline(MAX_HEADER + 1)
    require(header.endswith(b'\n') and len(header) <= MAX_HEADER, 'invalid_request_header')
    try:
        request = json.loads(header, object_pairs_hook=strict_object)
    except (ValueError, UnicodeError):
        raise ProtocolError('invalid_request_json') from None
    return validate_request(request)


def write_all(stream, data):
    view = memoryview(data)
    while view:
        written = stream.write(view)
        if written is None or written <= 0:
            raise ProtocolError('incomplete_response_stream')
        view = view[written:]


def receive_archive(stream, request, destination):
    digest = hashlib.sha256()
    remaining = request['source_bytes']
    with destination.open('xb') as output:
        while remaining:
            chunk = stream.read(min(1024 * 1024, remaining))
            require(bool(chunk), 'incomplete_source_stream')
            remaining -= len(chunk)
            digest.update(chunk)
            output.write(chunk)
    require(digest.hexdigest() == request['source_sha256'], 'source_digest_mismatch')


def relative_name(name):
    require(isinstance(name, str) and '\x00' not in name, 'invalid_archive_path')
    path = PurePosixPath(name)
    # A single leading ./ is customary in tar; absolute, parent and duplicate
    # slash spellings are rejected rather than normalized into another path.
    clean = name[2:] if name.startswith('./') else name
    require(clean not in ('', '.') and not path.is_absolute() and '..' not in path.parts
            and str(PurePosixPath(clean)) == clean.rstrip('/'), 'invalid_archive_path')
    return PurePosixPath(clean)


def extract_archive(archive_path, root, uid=1000, gid=1000):
    """Manually extract into an empty guest directory without following links."""
    require(not root.exists(), 'source_root_already_exists')
    root.mkdir(parents=True, mode=0o700)
    seen = set()
    modes = []
    symlinks = []
    total = 0
    with tarfile.open(archive_path, mode='r:') as archive:
        for index, member in enumerate(archive):
            require(index < MAX_MEMBERS, 'archive_member_limit')
            # Permit a conventional archive root marker, with no metadata
            # writes outside the new root.
            if member.name in ('.', './'):
                require(member.isdir(), 'invalid_archive_root_marker')
                continue
            relative = relative_name(member.name)
            require(str(relative) not in seen, 'duplicate_archive_path')
            seen.add(str(relative))
            require(member.isdir() or member.isfile() or member.issym(), 'unsupported_archive_member')
            target = root.joinpath(*relative.parts)
            parent = root
            for component in relative.parts[:-1]:
                parent /= component
                if parent.exists() or parent.is_symlink():
                    require(parent.is_dir() and not parent.is_symlink(), 'archive_link_traversal')
                else:
                    parent.mkdir(mode=0o700)
                    os.chown(parent, uid, gid)
            require(not target.is_symlink(), 'archive_link_traversal')
            mode = member.mode & 0o777  # never preserve SUID/SGID/sticky bits
            if member.isdir():
                require(not target.exists() or target.is_dir(), 'archive_path_collision')
                target.mkdir(mode=0o700, exist_ok=True)
                modes.append((target, mode))
                os.chown(target, uid, gid)
            elif member.issym():
                require(not target.exists() and not target.is_symlink(), 'archive_path_collision')
                link = PurePosixPath(member.linkname)
                require(not link.is_absolute() and '\x00' not in member.linkname, 'archive_external_symlink')
                depth = len(relative.parts) - 1
                for component in link.parts:
                    if component == '..':
                        depth -= 1
                    elif component not in ('', '.'):
                        depth += 1
                    require(depth >= 0, 'archive_external_symlink')
                target.symlink_to(member.linkname)
                os.chown(target, uid, gid, follow_symlinks=False)
                symlinks.append(target)
            else:
                require(not target.exists(), 'archive_path_collision')
                require(0 <= member.size <= MAX_EXPANDED_SOURCE - total, 'archive_expansion_limit')
                total += member.size
                source = archive.extractfile(member)
                require(source is not None, 'invalid_archive_file')
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                with os.fdopen(os.open(target, flags, mode), 'wb') as output:
                    remaining = member.size
                    while remaining:
                        chunk = source.read(min(1024 * 1024, remaining))
                        require(bool(chunk), 'incomplete_archive_file')
                        output.write(chunk)
                        remaining -= len(chunk)
                os.chown(target, uid, gid)
                os.utime(target, (member.mtime, member.mtime), follow_symlinks=False)
        for target, mode in reversed(modes):
            target.chmod(mode)
        for target in symlinks:
            try:
                require(target.resolve().is_relative_to(root.resolve()), 'archive_external_symlink')
            except (OSError, RuntimeError):
                raise ProtocolError('invalid_archive_symlink') from None
        os.chown(root, uid, gid)
        root.chmod(0o755)
    return {'files': len(seen), 'bytes': total}


def command_environment(request):
    environment = {
        'PATH': '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
        'HOME': '/home/worker', 'USER': 'worker', 'LOGNAME': 'worker',
        'LANG': 'C.UTF-8', 'JAVA_HOME': '/usr/lib/jvm/java-21-openjdk',
    }
    environment.update(request.get('environment', {}))
    # The native SDK always sees only this guest's engine. Never inherit a
    # caller-provided host Docker endpoint, context, authentication or socket.
    environment.update(HOME='/home/worker', DOCKER_HOST='unix:///var/run/docker.sock',
                       TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE='/var/run/docker.sock',
                       TESTCONTAINERS_HOST_OVERRIDE='127.0.0.1',
                       TESTCONTAINERS_RYUK_DISABLED='false')
    for key in ('DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
        environment.pop(key, None)
    return environment


def install_task_maven_cache(request, home=Path('/home/worker'), uid=1000, gid=1000):
    root = Path(request['root'])
    metadata = root / '.kandev-test-worker'
    cache = metadata / 'maven-repository'
    if not metadata.exists() and not metadata.is_symlink():
        return False
    require(metadata.is_dir() and not metadata.is_symlink()
            and metadata.resolve().is_relative_to(root.resolve()), 'invalid_task_maven_cache')
    if not cache.exists() and not cache.is_symlink():
        return False
    require(cache.is_dir() and not cache.is_symlink()
            and cache.resolve().is_relative_to(root.resolve()), 'invalid_task_maven_cache')
    parent = home / '.m2'
    destination = parent / 'repository'
    require(not destination.exists() and not destination.is_symlink(), 'ambiguous_maven_cache')
    require(not parent.is_symlink() and (not parent.exists() or parent.is_dir()), 'invalid_maven_home')
    parent.mkdir(mode=0o700, exist_ok=True)
    os.chown(parent, uid, gid)
    destination.symlink_to(cache)
    os.chown(destination, uid, gid, follow_symlinks=False)
    return True


def run_command(request, uid=1000, gid=1000, groups=None):
    argv = request['argv']
    environment = command_environment(request)
    cwd = Path(request['cwd'])
    require(cwd.is_dir() and cwd.resolve().is_relative_to(Path(request['root'])), 'invalid_source_cwd')
    identity = dict(user=uid, group=gid, extra_groups=groups or [])
    if os.geteuid() != 0 and uid == os.geteuid() and gid == os.getegid():
        identity = {}
    process = subprocess.Popen(argv, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True, **identity)
    streams = {'stdout': bytearray(), 'stderr': bytearray()}
    deadline = time.monotonic() + request['timeout_seconds']
    reason = None
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ, 'stdout')
        selector.register(process.stderr, selectors.EVENT_READ, 'stderr')
        while selector.get_map():
            if time.monotonic() >= deadline:
                reason = 'command_timeout'
                break
            for key, _ in selector.select(timeout=min(0.2, max(0.01, deadline - time.monotonic()))):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                output = streams[key.data]
                if len(output) + len(chunk) > MAX_OUTPUT:
                    reason = 'output_limit'
                    break
                output.extend(chunk)
            if reason:
                break
    if reason:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        returncode = process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        returncode = 124
        reason = 'command_timeout'
    process.stdout.close()
    process.stderr.close()
    return (124 if reason == 'command_timeout' else 125 if reason else returncode,
            bytes(streams['stdout']), bytes(streams['stderr']), reason)


def start_docker(registry_mirror=False):
    environment = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin'}
    log = open('/run/kandev-dockerd.log', 'wb')
    command = ['dockerd', '--host=unix:///var/run/docker.sock',
               '--data-root=/var/lib/docker', '--exec-root=/run/docker',
               '--storage-driver=overlay2', '--group=docker', '--log-level=error']
    if registry_mirror:
        command.append('--registry-mirror=http://127.0.0.1:5000')
    process = subprocess.Popen(command, env=environment,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    for _ in range(300):
        if process.poll() is not None:
            raise ProtocolError('docker_start_failed')
        probe = subprocess.run(['docker', '--host=unix:///var/run/docker.sock', 'info',
                                '--format', '{{.ID}}'], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        if probe.returncode == 0:
            return process
        time.sleep(0.1)
    process.kill()
    raise ProtocolError('docker_start_timeout')


def find_port(name, attempts=300):
    for _ in range(attempts):
        for entry in Path('/sys/class/virtio-ports').glob('*'):
            if (entry / 'name').read_text().strip() == name:
                path = Path('/dev') / entry.name
                if path.exists():
                    return path
        time.sleep(0.1)
    raise ProtocolError('control_port_unavailable')


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def mount_assets():
    """Verify the read-only asset disk before any guest service consumes it."""
    values = [word.split('=', 1)[1] for word in Path('/proc/cmdline').read_text().split()
              if word.startswith('kandev.assets_sha256=')]
    if not values:
        require(not Path('/dev/vdb').exists(), 'unbound_asset_disk')
        return None
    require(len(values) == 1 and SHA256.fullmatch(values[0]), 'invalid_asset_binding')
    directory = Path('/opt/kandev-assets')
    directory.mkdir(parents=True, exist_ok=True)
    subprocess.run(['mount', '-t', 'ext4', '-o', 'ro,noload,nodev,nosuid,noexec',
                    '/dev/vdb', str(directory)], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return validate_asset_manifest(directory, values[0])


def validate_asset_manifest(directory, expected_sha256):
    """Bind every service input to the operator-sealed asset root manifest."""
    manifest_path = directory / 'manifest.json'
    require(manifest_path.is_file() and not manifest_path.is_symlink()
            and manifest_path.stat().st_size <= MAX_HEADER
            and sha256_file(manifest_path) == expected_sha256, 'asset_manifest_mismatch')
    try:
        manifest = json.loads(manifest_path.read_bytes(), object_pairs_hook=strict_object)
    except (ValueError, UnicodeError):
        raise ProtocolError('invalid_asset_manifest') from None
    require(isinstance(manifest, dict) and type(manifest.get('version')) is int and manifest.get('version') == 1
            and manifest.keys() <= {'version', 'images', 'maven_repository', 'registry'}, 'invalid_asset_manifest')
    images = manifest.get('images', [])
    require(isinstance(images, list) and len(images) <= 32, 'invalid_asset_images')
    entries = images + [manifest[key] for key in ('maven_repository', 'registry') if key in manifest]
    seen = set()
    for item in entries:
        require(isinstance(item, dict) and set(item) in (
            {'file', 'bytes', 'sha256'}, {'file', 'bytes', 'sha256', 'image_id'}), 'invalid_asset_entry')
        name = item.get('file')
        require(isinstance(name, str) and (name == 'registry.json' or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.tar', name))
                and name not in seen, 'invalid_asset_name')
        seen.add(name)
        path = directory / name
        require(path.is_file() and not path.is_symlink()
                and type(item['bytes']) is int and 0 < item['bytes'] <= 4 * 1024**3
                and path.stat().st_size == item['bytes']
                and isinstance(item['sha256'], str) and SHA256.fullmatch(item['sha256'])
                and sha256_file(path) == item['sha256'], 'asset_content_mismatch')
    if 'registry' in manifest:
        require(set(manifest['registry']) == {'file', 'bytes', 'sha256'}
                and manifest['registry']['file'] == 'registry.json', 'invalid_registry_asset')
    return directory, manifest


def start_asset_registry(assets):
    if assets is None or 'registry' not in assets[1]:
        return None
    directory, manifest = assets
    script = Path('/usr/local/bin/kandev-test-worker-artifacts.py')
    require(script.is_file(), 'registry_helper_missing')
    process = subprocess.Popen(['/usr/bin/python3', str(script), 'serve', '--root', str(directory),
                                '--manifest-sha256', manifest['registry']['sha256']],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import http.client
    for _ in range(100):
        require(process.poll() is None, 'asset_registry_start_failed')
        try:
            connection = http.client.HTTPConnection('127.0.0.1', 5000, timeout=1)
            connection.request('GET', '/v2/')
            response = connection.getresponse()
            ready = response.status == 200
            response.read(1024)
            connection.close()
            if ready:
                return process
        except OSError:
            pass
        time.sleep(0.1)
    process.kill()
    raise ProtocolError('asset_registry_start_timeout')


def preload_assets(assets):
    if assets is None:
        return
    directory, manifest = assets
    images = manifest.get('images', [])
    for item in images:
        require(isinstance(item.get('image_id'), str) and re.fullmatch(r'sha256:[0-9a-f]{64}', item['image_id']), 'invalid_asset_image_identity')
        subprocess.run(['docker', 'load', '--input', str(directory / item['file'])],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        result = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', item['image_id']],
                                check=True, capture_output=True, text=True, timeout=10)
        require(result.stdout.strip() == item['image_id'], 'asset_image_identity_mismatch')
    if 'maven_repository' in manifest:
        item = manifest['maven_repository']
        require('image_id' not in item, 'invalid_maven_asset')
        Path('/home/worker/.m2').mkdir(mode=0o700, exist_ok=True)
        os.chown('/home/worker/.m2', 1000, 1000)
        extract_archive(directory / item['file'], Path('/home/worker/.m2/repository'))


def serve(stream, start_engine=True):
    response = {'version': VERSION, 'returncode': 78, 'stdout_bytes': 0, 'stderr_bytes': 0}
    stdout = stderr = b''
    engine = None
    registry = None
    try:
        if start_engine:
            assets = mount_assets()
            registry = start_asset_registry(assets)
            engine = start_docker(registry_mirror=registry is not None)
            preload_assets(assets)
            print('KANDEV_TEST_WORKER_READY protocol=1', flush=True)
        request = read_request(stream)
        response['source_sha256'] = request['source_sha256']
        # Source/dependency archives can exceed guest RAM. Spool only onto the
        # fixed-capacity disposable root disk, never the /run tmpfs.
        spool = Path('/var/lib/kandev')
        spool.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='source-', dir=spool) as temporary:
            archive = Path(temporary) / 'source.tar'
            receive_archive(stream, request, archive)
            extract_archive(archive, Path(request['root']))
            install_task_maven_cache(request)
            docker_group = grp.getgrnam('docker').gr_gid
            code, stdout, stderr, reason = run_command(request, groups=[docker_group])
            response.update(returncode=code, stdout_bytes=len(stdout), stderr_bytes=len(stderr))
            if reason:
                response['error'] = reason
    except ProtocolError as error:
        response['error'] = str(error)
    except Exception:
        # Never serialize exception text: it can contain input, paths or env.
        response['error'] = 'guest_operation_failed'
        response['returncode'] = 70
    try:
        write_all(stream, (json.dumps(response, sort_keys=True) + '\n').encode())
        write_all(stream, stdout)
        write_all(stream, stderr)
        stream.flush()
    finally:
        if engine is not None:
            engine.terminate()
        if registry is not None:
            registry.terminate()
    return response['returncode']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-init', type=Path)
    args = parser.parse_args()
    if args.write_init:
        args.write_init.write_text(INIT)
        args.write_init.chmod(0o755)
        return 0
    require(os.getpid() != 1, 'pid1_requires_init_wrapper')
    with open(find_port('kandev.control'), 'r+b', buffering=0) as stream:
        return serve(stream)


if __name__ == '__main__':
    raise SystemExit(main())
