#!/usr/bin/env python3
"""Offline custody/registry fixtures; live networking and dispatch are denied."""
import gzip
import hashlib
import importlib.util
import io
import json
from email.message import Message
from pathlib import Path
import sys
import tarfile
import tempfile
import threading
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('worker_artifacts', ROOT / 'scripts/kandev-test-worker-artifacts.py')
art = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = art
SPEC.loader.exec_module(art)
ATTEMPTS = []


def offline(event, args):
    if event in ('socket.connect', 'socket.bind', 'socket.getaddrinfo', 'subprocess.Popen', 'os.system'):
        ATTEMPTS.append(event)
        raise AssertionError('offline artifact fixture denied networking/dispatch')


sys.addaudithook(offline)


def raw_json(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':')).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class PublicImage:
    def __init__(self):
        self.layer = b'approved fixture layer\x00\xff' * 128
        self.compressed = gzip.compress(self.layer, mtime=0)
        self.config = raw_json({'architecture': 'amd64', 'os': 'linux',
                               'rootfs': {'type': 'layers', 'diff_ids': [art.digest(self.layer)]}})
        self.image_id = art.digest(self.config)
        self.manifest = raw_json({'schemaVersion': 2, 'mediaType': sorted(art.IMAGE_TYPES)[0],
                                 'config': {'digest': self.image_id, 'size': len(self.config)},
                                 'layers': [{'digest': art.digest(self.compressed), 'size': len(self.compressed)}]})
        self.selected_digest = art.digest(self.manifest)
        self.index = raw_json({'schemaVersion': 2, 'mediaType': sorted(art.INDEX_TYPES)[0],
                              'manifests': [{'digest': self.selected_digest, 'size': len(self.manifest),
                                             'platform': {'architecture': 'amd64', 'os': 'linux'}},
                                            {'digest': 'sha256:' + 'b' * 64, 'size': 100,
                                             'platform': {'architecture': 'arm64', 'os': 'linux'}}]})
        self.index_digest = art.digest(self.index)
        self.blobs = {self.image_id: self.config, art.digest(self.compressed): self.compressed}
        self.inspections, self.copies = [], []

    def factory(self, scratch, references, architecture):
        image = self
        class FakeSkopeo:
            def inspect(self, source):
                image.inspections.append(source)
                return image.manifest if source.endswith('@' + image.selected_digest) else image.index

            def directory(self, source, destination):
                image.copies.append(source)
                if not source.endswith('@' + image.selected_digest):
                    raise AssertionError('copy did not use captured immutable platform manifest')
                Path(destination).mkdir()
                (Path(destination) / 'manifest.json').write_bytes(image.manifest)
                for checksum, content in image.blobs.items():
                    (Path(destination) / checksum[7:]).write_bytes(content)

            def archive(self, source, destination, reference):
                with tarfile.open(destination, 'w') as output:
                    values = {image.image_id[7:] + '.json': image.config,
                              'layer/layer.tar': image.layer,
                              'manifest.json': raw_json([{'Config': image.image_id[7:] + '.json',
                                  'RepoTags': ['docker.io/' + reference.repository + ':' + reference.tag],
                                  'Layers': ['layer/layer.tar']}])}
                    for name, payload in values.items():
                        item = tarfile.TarInfo(name)
                        item.size = len(payload)
                        output.addfile(item, io.BytesIO(payload))
        return FakeSkopeo()


class Handler(art.RegistryHandler):
    def __init__(self, store, path, headers=None):
        self.path, self.raw_requestline = path, b'GET /v2/ HTTP/1.1\r\n'
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value
        self.server = types.SimpleNamespace(store=store, reserve=mock.Mock())
        self.wfile = io.BytesIO()
        self.response = None

    def reply(self, status_code, size=0, content_type='application/octet-stream', checksum=None, range_header=None):
        self.response = status_code, size, content_type, checksum, range_header


class WireSocket:
    """Exercise the real HTTP parser/writer without opening a network socket."""
    def __init__(self, request):
        self.request, self.response = io.BytesIO(request), bytearray()

    def makefile(self, mode, *args):
        return self.request

    def sendall(self, payload):
        self.response.extend(payload)


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='kandev-artifact-test-')
        self.base = Path(self.temporary.name)
        self.scratch = self.base / 'scratch'
        self.scratch.mkdir()
        self.assets = self.scratch / 'assets'
        self.image = PublicImage()
        self.recipe = raw_json({'version': 1, 'architecture': 'amd64',
                                'images': ['docker.io/library/mysql:8.0.41']})

    def tearDown(self):
        self.temporary.cleanup()

    def stage(self):
        manifest, provenance = art.fetch_assets(self.recipe, sha(self.recipe), self.assets,
                                                self.scratch, self.image.factory)
        store = art.RegistryStore(self.assets, manifest['registry']['sha256'], require_readonly=False)
        return manifest, provenance, store

    def test_reference_allowlist_and_immutable_versions(self):
        for value in ('mysql:8.0.41', 'docker.io/library/mysql:8.0.41',
                      'testcontainers/ryuk:0.11.0', 'docker.io/library/alpine:3.22',
                      'docker.io/library/mysql@sha256:' + 'a' * 64,
                      'docker.io/library/mysql:8.0.41@sha256:' + 'a' * 64):
            self.assertIn(art.parse_reference(value).repository.split('/')[0], ('library', 'testcontainers'))
        for value in ('mysql', 'mysql:latest', 'mysql:LATEST', 'mysql:stable', '--creds=secret',
                      'docker://mysql:8.0.41', 'ghcr.io/library/mysql:8.0.41',
                      'docker.io/other/mysql:8.0.41', 'user:secret@docker.io/library/mysql:8.0.41',
                      'docker.io/library/mysql:8.0.41 --src-creds=secret',
                      'docker.io/library/mysql@sha256:abc', 'docker.io/library/../mysql:8.0.41'):
            with self.subTest(value=value), self.assertRaises(art.ArtifactError):
                art.parse_reference(value)

    def test_recipe_content_hash_count_and_unknown_fields(self):
        with self.assertRaises(art.ArtifactError):
            art.parse_recipe(self.recipe, 'a' * 64)
        for data in ({'version': 1, 'images': []}, {'version': True, 'images': ['mysql:8.0.41']},
                     {'version': 1, 'images': ['mysql:8.0.41'] * 5},
                     {'version': 1, 'images': ['mysql:8.0.41'], 'credentials': 'sensitive-fixture'},
                     {'version': 1, 'architecture': 'host', 'images': ['mysql:8.0.41']}):
            raw = raw_json(data)
            with self.subTest(data=data), self.assertRaises(art.ArtifactError):
                art.parse_recipe(raw, sha(raw))

    def test_custody_retains_index_selected_digest_tags_and_exact_layers(self):
        manifest, provenance, store = self.stage()
        self.assertEqual(manifest['images'][0]['image_id'], self.image.image_id)
        self.assertEqual(provenance[0]['source_digest'], self.image.index_digest)
        self.assertEqual(provenance[0]['selected_manifest_digest'], self.image.selected_digest)
        self.assertTrue(self.image.copies[0].endswith('@' + self.image.selected_digest))
        self.assertEqual(art.hash_file(self.assets / 'image-0.tar')['sha256'], manifest['images'][0]['sha256'])
        for ref, expected in (('8.0.41', self.image.index), (self.image.index_digest, self.image.index),
                              (self.image.selected_digest, self.image.manifest)):
            handler = Handler(store, '/v2/library/mysql/manifests/' + ref)
            handler.do_GET()
            self.assertEqual(handler.response[0], 200)
            self.assertEqual(handler.response[3], art.digest(expected))
            self.assertEqual(handler.wfile.getvalue(), expected)

    def test_digest_only_reference_resolves_without_invented_tag(self):
        self.recipe = raw_json({'version': 1, 'images': ['docker.io/library/mysql@' + self.image.index_digest]})
        manifest, provenance, store = self.stage()
        self.assertEqual(manifest['images'], [])  # No fabricated Docker archive tag.
        self.assertEqual(store.resolve('/v2/library/mysql/manifests/' + self.image.index_digest)[1], self.image.index_digest)

    def test_tag_plus_digest_uses_immutable_transport_and_preserves_original_guest_tag(self):
        reference = 'docker.io/library/mysql:8.0.41@' + self.image.index_digest
        self.recipe = raw_json({'version': 1, 'images': [reference]})
        manifest, provenance, store = self.stage()
        self.assertEqual(self.image.inspections[0], 'docker.io/library/mysql@' + self.image.index_digest)
        self.assertEqual(provenance[0]['canonical_reference'], reference)
        self.assertEqual(manifest['images'][0]['image_id'], self.image.image_id)
        self.assertEqual(store.resolve('/v2/library/mysql/manifests/8.0.41')[1], self.image.index_digest)
        self.assertEqual(store.resolve('/v2/library/mysql/manifests/' + self.image.index_digest)[1], self.image.index_digest)
        changed = PublicImage()
        index = json.loads(changed.index)
        index['annotations'] = {'fixture': 'mutable-tag-race'}
        changed.index = raw_json(index)
        parsed = art.parse_reference(reference)
        with self.assertRaises(art.ArtifactError):
            art.selected_manifest(parsed, 'amd64', changed.factory(self.scratch, [parsed], 'amd64'))
        self.assertEqual(changed.inspections, ['docker.io/library/mysql@' + self.image.index_digest])
        self.assertEqual(changed.copies, [])

    def test_unknown_platform_blob_reference_path_and_query_fail_closed(self):
        _, _, store = self.stage()
        for path in ('/etc/passwd', '/v2/../../etc/passwd', '/v2/library/mysql/manifests/latest',
                     '/v2/library/other/manifests/8.0.41', '/v2/library/mysql/manifests/sha256:' + 'b' * 64,
                     '/v2/library/mysql/blobs/sha256:' + 'c' * 64,
                     '/v2/library/mysql/manifests/8.0.41?source=http://secret',
                     '/v2/library/mysql/manifests/%2e%2e', '/v2//library/mysql/manifests/8.0.41'):
            handler = Handler(store, path)
            handler.do_GET()
            self.assertEqual(handler.response[0], 404, path)
            self.assertEqual(handler.wfile.getvalue(), b'')
        handler = Handler(store, '/v2/library/mysql/manifests/8.0.41?ns=docker.io')
        handler.do_GET()
        self.assertEqual(handler.response[0], 200)

    def test_blob_head_range_and_repeated_pull_leave_custody_unchanged(self):
        _, _, store = self.stage()
        checksum = art.digest(self.image.compressed)
        path = '/v2/library/mysql/blobs/' + checksum
        for _ in range(2):
            handler = Handler(store, path)
            handler.do_GET()
            self.assertEqual(handler.wfile.getvalue(), self.image.compressed)
            self.assertEqual(handler.response[3], checksum)
        head = Handler(store, path)
        head.do_HEAD()
        self.assertEqual(head.response[:2], (200, len(self.image.compressed)))
        self.assertEqual(head.wfile.getvalue(), b'')
        partial = Handler(store, path, {'Range': 'bytes=2-7'})
        partial.do_GET()
        self.assertEqual(partial.response[:2], (206, 6))
        self.assertEqual(partial.wfile.getvalue(), self.image.compressed[2:8])
        self.assertEqual(partial.response[3], checksum)
        self.assertEqual(art.hash_file(self.assets / 'blobs' / checksum[7:])['sha256'], checksum[7:])

    def test_mutation_methods_headers_and_ranges_are_rejected(self):
        _, _, store = self.stage()
        for method in ('do_POST', 'do_PUT', 'do_PATCH', 'do_DELETE'):
            handler = Handler(store, '/v2/library/mysql/manifests/8.0.41')
            getattr(handler, method)()
            self.assertEqual(handler.response[0], 405)
        for headers in ({'Transfer-Encoding': 'chunked'}, {'Content-Length': '1'},
                        {'Long': 'x' * 8193}):
            handler = Handler(store, '/v2/', headers)
            handler.do_GET()
            self.assertEqual(handler.response[0], 404)
        handler = Handler(store, '/v2/library/mysql/blobs/' + self.image.image_id, {'Range': 'bytes=99999-'})
        handler.do_GET()
        self.assertEqual(handler.response[0], 416)

    def test_registry_manifest_blob_hash_symlink_and_readonly_checks(self):
        manifest, _, store = self.stage()
        with self.assertRaises(art.ArtifactError):
            art.RegistryStore(self.assets, '0' * 64, require_readonly=False)
        with self.assertRaises(art.ArtifactError):
            art.RegistryStore(self.assets, manifest['registry']['sha256'])
        item = store.data['blobs'][self.image.image_id]
        path = self.assets / item['file']
        path.write_bytes(b'tampered')
        with self.assertRaises(art.ArtifactError):
            store.open(item)
        path.unlink()
        path.symlink_to(self.assets / 'manifest.json')
        with self.assertRaises((OSError, art.ArtifactError)):
            art.RegistryStore(self.assets, manifest['registry']['sha256'], require_readonly=False)

    def test_foreign_layer_urls_oversized_descriptors_and_digest_mismatch_rejected_before_copy(self):
        for change in ('foreign', 'size', 'digest'):
            image = PublicImage()
            if change in ('foreign', 'size'):
                selected = json.loads(image.manifest)
                selected['layers'][0].update({'urls': ['http://169.254.169.254/secret']} if change == 'foreign'
                                             else {'size': art.MAX_DECLARED + 1})
                image.manifest = raw_json(selected)
                image.selected_digest = art.digest(image.manifest)
                index = json.loads(image.index)
                index['manifests'][0]['digest'] = image.selected_digest
                image.index = raw_json(index)
                image.index_digest = art.digest(image.index)
            reference = art.parse_reference('mysql:8.0.41' if change != 'digest' else 'mysql@sha256:' + 'a' * 64)
            skopeo = image.factory(self.scratch, [reference], 'amd64')
            with self.subTest(change=change), self.assertRaises(art.ArtifactError):
                art.selected_manifest(reference, 'amd64', skopeo)
            self.assertFalse(image.copies)

    def test_archive_content_identity_and_host_auth_isolation(self):
        manifest, _, _ = self.stage()
        path = self.assets / manifest['images'][0]['file']
        with self.assertRaises(art.ArtifactError):
            art.verify_archive(path, 'sha256:' + 'a' * 64, [art.digest(self.image.layer)], art.parse_reference('mysql:8.0.41'))
        directory = self.base / 'isolated-config'
        directory.mkdir()
        with mock.patch.dict('os.environ', {'HTTP_PROXY': 'http://sensitive-fixture', 'REGISTRY_AUTH_FILE': '/host/secret'}):
            client = art.Skopeo(directory, [art.parse_reference('mysql:8.0.41')], 'amd64')
            self.assertNotIn('HTTP_PROXY', client.environment)
            self.assertNotIn('/host/secret', json.dumps(client.environment))
            calls = []
            client.run = lambda args, **kwargs: calls.append(args) or b'{}'
            client.inspect('docker.io/library/mysql:8.0.41')
            client.directory('docker.io/library/mysql@' + self.image.selected_digest, directory / 'stage')
            self.assertIn('--no-creds', calls[0])
            self.assertIn('--tls-verify=true', calls[0])
            self.assertIn('--preserve-digests', calls[1])
            self.assertIn('--src-no-creds', calls[1])

    def test_skopeo_legacy_links_require_exact_prehashed_layer_and_never_manifest_links(self):
        expected = art.digest(self.image.layer)
        physical = expected[7:] + '.tar'
        legacy = 'c' * 64 + '/layer.tar'
        def archive(link_target, link_name=legacy, manifest_layer=physical, kind=tarfile.SYMTYPE):
            path = self.base / 'legacy.tar'
            with tarfile.open(path, 'w') as output:
                for name, payload in ((physical, self.image.layer),
                                      (self.image.image_id[7:] + '.json', self.image.config)):
                    item = tarfile.TarInfo(name)
                    item.size = len(payload)
                    output.addfile(item, io.BytesIO(payload))
                link = tarfile.TarInfo(link_name)
                link.type, link.linkname = kind, link_target
                output.addfile(link)
                manifest = raw_json([{'Config': self.image.image_id[7:] + '.json',
                                      'RepoTags': ['mysql:8.0.41'], 'Layers': [manifest_layer]}])
                item = tarfile.TarInfo('manifest.json')
                item.size = len(manifest)
                output.addfile(item, io.BytesIO(manifest))
            return path
        reference = art.parse_reference('mysql:8.0.41')
        art.verify_archive(archive('../' + physical), self.image.image_id, [expected], reference)
        for target, name, layer, kind in (
                ('../../' + physical, legacy, physical, tarfile.SYMTYPE),
                ('/' + physical, legacy, physical, tarfile.SYMTYPE),
                ('../' + 'd' * 64 + '.tar', legacy, physical, tarfile.SYMTYPE),
                ('../' + physical, 'arbitrary/link', physical, tarfile.SYMTYPE),
                ('../' + physical, legacy, legacy, tarfile.SYMTYPE),
                ('../' + physical, legacy, physical, tarfile.LNKTYPE)):
            with self.subTest(target=target, name=name, layer=layer, kind=kind), self.assertRaises(art.ArtifactError):
                art.verify_archive(archive(target, name, layer, kind), self.image.image_id, [expected], reference)

    def test_header_and_tree_bounds_and_byte_ranges(self):
        reader = art.HeaderReader(io.BytesIO(b'x' * 4097))
        with self.assertRaises(Exception):
            reader.readline()
        self.assertEqual(art.byte_range('bytes=-3', 10), (7, 9, 206))
        self.assertEqual(art.byte_range('bytes=4-', 10), (4, 9, 206))
        for value in ('bytes=1-2,4-5', 'bytes=-0', 'bytes=100-', 'garbage'):
            with self.subTest(value=value), self.assertRaises(art.ArtifactError):
                art.byte_range(value, 10)
        server = types.SimpleNamespace(lock=threading.Lock(), requests=8192, served=0)
        with self.assertRaises(art.ArtifactError):
            art.OfflineRegistry.reserve(server, 1)
        path = self.scratch / 'oversized'
        path.write_bytes(b'x' * 1025)
        with mock.patch.object(art, 'MAX_SCRATCH', 1024), self.assertRaises(art.ArtifactError):
            art.tree_bytes(self.scratch)

    def test_real_http_wire_parser_headers_digest_head_and_secret_rejection(self):
        _, _, store = self.stage()
        def wire(request):
            connection = WireSocket(request)
            server = types.SimpleNamespace(store=store, reserve=mock.Mock())
            art.RegistryHandler(connection, ('127.0.0.1', 1), server)
            return bytes(connection.response)
        target = '/v2/library/mysql/manifests/' + self.image.index_digest
        for method in ('GET', 'HEAD'):
            response = wire((method + ' ' + target + ' HTTP/1.1\r\nHost: localhost\r\n\r\n').encode())
            headers, payload = response.split(b'\r\n\r\n', 1)
            self.assertIn(b' 200 ', headers)
            self.assertIn(('Docker-Content-Digest: ' + self.image.index_digest).encode(), headers)
            self.assertIn(('Content-Length: ' + str(len(self.image.index))).encode(), headers)
            self.assertIn(b'Docker-Distribution-Api-Version: registry/2.0', headers)
            self.assertEqual(payload, self.image.index if method == 'GET' else b'')
        for request in (b'GET /v2/ HTTP/1.1\r\nHost: localhost\r\nLong: ' + b'x' * 8193 + b'\r\n\r\n',
                        b'GET /v2/?secret=unlogged-fixture HTTP/1.1\r\nHost: localhost\r\nAuthorization: unlogged-fixture\r\n\r\n',
                        b'PUT /v2/ HTTP/1.1\r\nHost: localhost\r\nAuthorization: unlogged-fixture\r\n\r\n'):
            response = wire(request)
            self.assertNotIn(b' 200 ', response)
            self.assertNotIn(b'unlogged-fixture', response)
            self.assertTrue(response.endswith(b'\r\n\r\n'))

    def test_build_disk_receipt_is_bound_and_existing_output_untouched(self):
        output = self.base / 'output'
        output.mkdir()
        target = output / 'assets.ext4'
        calls = []
        def mkfs(command):
            calls.append(command)
            with target.open('r+b') as stream:
                stream.write(b'ext4-fixture')
        receipt = art.build_disk(self.recipe, sha(self.recipe), target, self.scratch, self.image.factory, mkfs)
        self.assertEqual(receipt['disk_sha256'], art.hash_file(target)['sha256'])
        self.assertLessEqual(receipt['disk_bytes'], art.MAX_DISK)
        self.assertEqual(receipt['manifest_sha256'], art.hash_file(self.assets / 'manifest.json')['sha256'])
        self.assertEqual(json.loads((output / 'receipt.json').read_bytes()), receipt)
        self.assertEqual(calls[0][0], '/sbin/mke2fs')
        with self.assertRaises(art.ArtifactError):
            art.build_disk(self.recipe, sha(self.recipe), target, self.scratch, self.image.factory, mkfs)
        with target.open('rb') as stream:
            self.assertEqual(stream.read(13), b'ext4-fixture\x00')


if __name__ == '__main__':
    result = unittest.main(exit=False)
    print(json.dumps({'tests': result.result.testsRun, 'failures': len(result.result.failures),
                      'errors': len(result.result.errors), 'skips': len(result.result.skipped),
                      'network_or_dispatch_attempts': len(ATTEMPTS)}, sort_keys=True))
    raise SystemExit(not result.result.wasSuccessful() or bool(ATTEMPTS))
