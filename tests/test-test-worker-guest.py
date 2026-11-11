#!/usr/bin/env python3
"""Offline protocol/source-custody tests; no guest, engine or network launch."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import socket
import sys
import tarfile
import tempfile
import time
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/kandev-test-worker-guest.py'
SPEC = importlib.util.spec_from_file_location('test_worker_guest', SOURCE)
guest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guest)
ENTRY_SPEC = importlib.util.spec_from_file_location('test_worker_entry', SOURCE.with_name('kandev-test-worker-entry.py'))
entry = importlib.util.module_from_spec(ENTRY_SPEC)
ENTRY_SPEC.loader.exec_module(entry)


def request(**changes):
    value = {'version': 1, 'argv': ['mvn', 'test'], 'root': '/data/tasks/fixture',
             'cwd': '/data/tasks/fixture/project', 'source_bytes': 10240,
             'source_sha256': 'a' * 64, 'timeout_seconds': 60}
    value.update(changes)
    return value


def archive(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as tar:
        for name, kind, value in entries:
            member = tarfile.TarInfo(name)
            member.mode = 0o755 if kind == 'dir' else 0o644
            if kind == 'dir':
                member.type = tarfile.DIRTYPE
            elif kind == 'symlink':
                member.type = tarfile.SYMTYPE
                member.linkname = value
            elif kind == 'hardlink':
                member.type = tarfile.LNKTYPE
                member.linkname = value
            elif kind == 'device':
                member.type = tarfile.CHRTYPE
            else:
                member.size = len(value)
            tar.addfile(member, io.BytesIO(value) if kind == 'file' else None)
    return stream.getvalue()


class GuestTests(unittest.TestCase):
    def setUp(self):
        # Accidental future networking in the controller tests fails closed.
        self.network = mock.patch.object(socket, 'socket', side_effect=AssertionError('network denied'))
        self.network.start()
        self.addCleanup(self.network.stop)

    def test_native_argv_and_exact_paths(self):
        value = request(argv=['mvn', '-B', '--no-transfer-progress', '-Dtest=FixtureTest', 'test'])
        self.assertIs(guest.validate_request(value), value)

    def test_rejected_fields_and_stale_schema(self):
        for replacement in ({'version': 2}, {'version': True}, {'argv': []},
                            {'argv': ['bad\x00value']}, {'root': '/etc'},
                            {'root': '/data/tasks/fixture/../foreign'},
                            {'cwd': '/data/tasks/foreign'}, {'source_bytes': 0},
                            {'source_bytes': True}, {'source_sha256': 'wrong'},
                            {'timeout_seconds': 0}, {'destination': 'foreign'},
                            {'environment': {'bad-key': 'value'}}):
            with self.subTest(replacement=replacement), self.assertRaises(guest.ProtocolError):
                guest.validate_request(request(**replacement))

    def test_duplicate_json_and_oversized_headers(self):
        for payload in (b'{"version":1,"version":1}\n', b'x' * (guest.MAX_HEADER + 1)):
            with self.assertRaises(guest.ProtocolError):
                guest.read_request(io.BytesIO(payload))

    def test_partial_response_writes_are_drained(self):
        class ShortWriter:
            def __init__(self): self.output = bytearray()
            def write(self, data):
                self.output.extend(data[:3])
                return min(3, len(data))
        stream = ShortWriter()
        guest.write_all(stream, b'complete response payload')
        self.assertEqual(stream.output, b'complete response payload')

    def test_bounded_stream_digest_and_unknown_completion(self):
        payload = b'exact source bytes'
        value = request(source_bytes=len(payload), source_sha256=hashlib.sha256(payload).hexdigest())
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'archive'
            guest.receive_archive(io.BytesIO(payload), value, path)
            self.assertEqual(path.read_bytes(), payload)
            for index, data in enumerate((payload[:-1], b'altered source bytes')):
                with self.assertRaises(guest.ProtocolError):
                    guest.receive_archive(io.BytesIO(data), value, Path(temporary) / str(index))

    def unpack(self, entries):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        path = base / 'source.tar'
        path.write_bytes(archive(entries))
        root = base / 'root'
        result = guest.extract_archive(path, root, uid=os.getuid(), gid=os.getgid())
        return root, result

    def test_dirty_and_untracked_bytes_preserved(self):
        root, result = self.unpack([('project', 'dir', None),
                                    ('project/tracked.txt', 'file', b'dirty\x00candidate\xff'),
                                    ('project/untracked.txt', 'file', b'new deliverable'),
                                    ('project/link', 'symlink', 'tracked.txt')])
        self.assertEqual((root / 'project/tracked.txt').read_bytes(), b'dirty\x00candidate\xff')
        self.assertEqual((root / 'project/untracked.txt').read_bytes(), b'new deliverable')
        self.assertEqual((root / 'project/link').read_bytes(), b'dirty\x00candidate\xff')
        self.assertEqual(result['files'], 4)

    def test_parent_absolute_devices_hardlinks_rejected(self):
        for name, kind, value in (('../escape', 'file', b'x'), ('/escape', 'file', b'x'),
                                  ('link', 'hardlink', 'other'), ('device', 'device', None),
                                  ('link', 'symlink', '/etc'), ('link', 'symlink', '../etc')):
            with self.subTest(kind=kind, name=name), self.assertRaises(guest.ProtocolError):
                self.unpack([(name, kind, value)])

    def test_symlink_directory_traversal_and_chain_escape_rejected(self):
        with self.assertRaises(guest.ProtocolError):
            self.unpack([('link', 'symlink', 'dir'), ('link/payload', 'file', b'no')])
        with self.assertRaises(guest.ProtocolError):
            self.unpack([('dir', 'dir', None), ('a', 'symlink', '.'),
                         ('dir/b', 'symlink', '../a/../outside')])

    def test_duplicate_archive_members_rejected(self):
        with self.assertRaises(guest.ProtocolError):
            self.unpack([('same', 'file', b'first'), ('same', 'file', b'second')])

    def test_expansion_and_member_limits(self):
        with mock.patch.object(guest, 'MAX_EXPANDED_SOURCE', 1), self.assertRaises(guest.ProtocolError):
            self.unpack([('large', 'file', b'two')])
        with mock.patch.object(guest, 'MAX_MEMBERS', 1), self.assertRaises(guest.ProtocolError):
            self.unpack([('first', 'file', b'x'), ('second', 'file', b'x')])

    def test_engine_endpoint_forced_and_ryuk_preserved(self):
        value = request(environment={'DOCKER_HOST': 'tcp://foreign:2375',
                                    'DOCKER_CONTEXT': 'foreign', 'DOCKER_TLS_VERIFY': '1',
                                    'TESTCONTAINERS_RYUK_DISABLED': 'true',
                                    'MAVEN_OPTS': '-Xmx1g'})
        environment = guest.command_environment(value)
        self.assertEqual(environment['DOCKER_HOST'], 'unix:///var/run/docker.sock')
        self.assertEqual(environment['TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE'], '/var/run/docker.sock')
        self.assertEqual(environment['TESTCONTAINERS_RYUK_DISABLED'], 'false')
        self.assertNotIn('DOCKER_CONTEXT', environment)
        self.assertNotIn('DOCKER_TLS_VERIFY', environment)
        self.assertNotIn('HTTPS_PROXY', environment)
        self.assertEqual(environment['MAVEN_OPTS'], '-Xmx1g')

    def test_protocol_rejection_does_not_return_secret_input(self):
        class Duplex:
            def __init__(self):
                self.input = io.BytesIO(b'{"secret":"fixture-secret-never-log"}\n')
                self.output = io.BytesIO()
            def readline(self, size): return self.input.readline(size)
            def write(self, data): return self.output.write(data)
            def flush(self): pass
        stream = Duplex()
        self.assertEqual(guest.serve(stream, start_engine=False), 78)
        self.assertNotIn(b'fixture-secret-never-log', stream.output.getvalue())
        response = json.loads(stream.output.getvalue())
        self.assertEqual(response['stdout_bytes'], 0)
        self.assertEqual(response['stderr_bytes'], 0)

    def test_registry_asset_content_is_bound_before_service_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            content = b'{"version":1,"synthetic":true}'
            (directory / 'registry.json').write_bytes(content)
            manifest = {'version': 1, 'registry': {
                'file': 'registry.json', 'bytes': len(content),
                'sha256': hashlib.sha256(content).hexdigest()}}
            raw = json.dumps(manifest).encode()
            (directory / 'manifest.json').write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            self.assertEqual(guest.validate_asset_manifest(directory, digest), (directory, manifest))
            with self.assertRaises(guest.ProtocolError):
                guest.validate_asset_manifest(directory, '0' * 64)
            (directory / 'registry.json').write_bytes(b'altered contents')
            with self.assertRaises(guest.ProtocolError):
                guest.validate_asset_manifest(directory, digest)

    def test_task_owned_maven_cache_preserves_native_argv_and_home(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'task'; home = Path(temporary) / 'home'
            cache = root / '.kandev-test-worker/maven-repository'
            cache.mkdir(parents=True); home.mkdir()
            (cache / 'public-artifact.pom').write_bytes(b'fixture Maven dependency bytes')
            value = request(root=str(root), cwd=str(root), environment={'HOME': '/foreign/home'})
            original = value['argv'].copy()
            self.assertTrue(guest.install_task_maven_cache(value, home=home, uid=os.getuid(), gid=os.getgid()))
            self.assertEqual((home / '.m2/repository/public-artifact.pom').read_bytes(), b'fixture Maven dependency bytes')
            self.assertEqual((home / '.m2/repository').resolve(), cache)
            self.assertEqual(value['argv'], original)
            self.assertEqual(guest.command_environment(value)['HOME'], '/home/worker')

    def test_task_maven_cache_rejects_links_special_paths_and_existing_cache(self):
        for scenario in ('metadata-link', 'cache-link', 'cache-file', 'existing-repository'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / 'task'; home = Path(temporary) / 'home'
                root.mkdir(); home.mkdir()
                metadata = root / '.kandev-test-worker'; cache = metadata / 'maven-repository'
                if scenario == 'metadata-link':
                    metadata.symlink_to(home, target_is_directory=True)
                else:
                    metadata.mkdir()
                    if scenario == 'cache-link': cache.symlink_to(home, target_is_directory=True)
                    elif scenario == 'cache-file': cache.write_bytes(b'not a directory')
                    else:
                        cache.mkdir(); (home / '.m2/repository').mkdir(parents=True)
                with self.assertRaises(guest.ProtocolError):
                    guest.install_task_maven_cache(request(root=str(root)), home=home, uid=os.getuid(), gid=os.getgid())

    def test_registry_asset_cannot_refer_to_symlink_or_foreign_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            content = b'synthetic'
            (directory / 'target').write_bytes(content)
            (directory / 'registry.json').symlink_to('target')
            for filename in ('registry.json', '../registry.json', '/etc/hosts'):
                manifest = {'version': 1, 'registry': {
                    'file': filename, 'bytes': len(content),
                    'sha256': hashlib.sha256(content).hexdigest()}}
                raw = json.dumps(manifest).encode()
                (directory / 'manifest.json').write_bytes(raw)
                with self.subTest(filename=filename), self.assertRaises(guest.ProtocolError):
                    guest.validate_asset_manifest(directory, hashlib.sha256(raw).hexdigest())

    def test_caller_exit_and_streams_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = request(root=temporary, cwd=temporary,
                            argv=[sys.executable, '-c', 'import sys;print("fixture-out");print("fixture-err",file=sys.stderr);sys.exit(7)'])
            code, stdout, stderr, reason = guest.run_command(value, uid=os.getuid(), gid=os.getgid())
        self.assertEqual(code, 7)
        self.assertEqual(stdout, b'fixture-out\n')
        self.assertEqual(stderr, b'fixture-err\n')
        self.assertIsNone(reason)

    def test_timeout_and_output_limits_are_not_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = request(root=temporary, cwd=temporary, timeout_seconds=1,
                            argv=[sys.executable, '-c', 'import time;time.sleep(10)'])
            code, _, _, reason = guest.run_command(value, uid=os.getuid(), gid=os.getgid())
            self.assertEqual((code, reason), (124, 'command_timeout'))
            value['argv'] = [sys.executable, '-c', 'print("x"*64)']
            with mock.patch.object(guest, 'MAX_OUTPUT', 8):
                code, stdout, stderr, reason = guest.run_command(value, uid=os.getuid(), gid=os.getgid())
            self.assertEqual((code, reason), (125, 'output_limit'))
            self.assertLessEqual(len(stdout), 8)
            self.assertLessEqual(len(stderr), 8)

    def test_runner_rejects_missing_or_unbounded_effective_cgroups(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            values = {'cgroup.controllers': 'cpu memory pids', 'memory.max': str(4 * 1024**3),
                      'memory.swap.max': '0', 'cpu.max': '200000 100000', 'pids.max': '128'}
            for key, value in values.items():
                (directory / key).write_text(value)
            with mock.patch.object(entry, 'Path', return_value=directory):
                entry.verify_cgroups()
                for key, invalid in (('memory.max', 'max'), ('memory.swap.max', '1'),
                                     ('cpu.max', 'max 100000'), ('cpu.max', '300000 100000'),
                                     ('pids.max', 'max'), ('pids.max', '129')):
                    (directory / key).write_text(invalid)
                    with self.subTest(key=key, invalid=invalid), self.assertRaises(RuntimeError):
                        entry.verify_cgroups()
                    (directory / key).write_text(values[key])
                (directory / 'memory.max').unlink()
                with self.assertRaises(FileNotFoundError):
                    entry.verify_cgroups()

    def test_untrusted_console_is_drained_but_retention_is_bounded(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'console.log'
            source = io.BytesIO(b'first' + b'untrusted excess' * 10000)
            entry.bounded_drain(source, output, 5)
            self.assertEqual(output.read_bytes(), b'first')
            self.assertEqual(source.read(), b'')
            with self.assertRaises(FileExistsError):
                entry.bounded_drain(io.BytesIO(b'replaced'), output, 5)

    def test_runner_requires_effective_confinement_before_qemu(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            status = {'NoNewPrivs': '1', 'Seccomp': '2',
                      **{name: '0000000000000000' for name in
                         ('CapEff', 'CapPrm', 'CapInh', 'CapBnd', 'CapAmb')}}
            def write_status(values):
                (directory / 'status').write_text(''.join(key + ':\t' + value + '\n' for key, value in values.items()))
            def proc_path(path):
                return directory / ('status' if path == '/proc/self/status' else 'profile')
            write_status(status)
            (directory / 'profile').write_text('docker-default (enforce)\n')
            with mock.patch.object(entry, 'Path', side_effect=proc_path):
                entry.verify_process_security()
                for key, value in (('NoNewPrivs', '0'), ('Seccomp', '0'), ('Seccomp', '1'),
                                   ('CapEff', '0000000000000001'), ('CapBnd', '0000000000000001')):
                    write_status({**status, key: value})
                    with self.subTest(key=key, value=value), self.assertRaises(RuntimeError):
                        entry.verify_process_security()
                write_status(status)
                for profile in ('unconfined', 'docker-default (complain)', 'foreign (enforce)'):
                    (directory / 'profile').write_text(profile)
                    with self.subTest(profile=profile), self.assertRaises(RuntimeError):
                        entry.verify_process_security()


if __name__ == '__main__':
    unittest.main()
