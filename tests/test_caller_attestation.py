"""Synthetic registered-boundary attestation tests; no live processes or SQL."""
import copy
from contextlib import ExitStack
import importlib.util
import io
import json
from pathlib import Path
import threading
import socket
import struct
import types
import unittest
from unittest import mock
import test_test_worker as base

spec = importlib.util.spec_from_file_location('caller_attestation',
    base.ROOT / 'scripts/kandev-caller-attestation.py')
attestation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(attestation)


class Kernel:
    def __init__(self):
        self.epoch = 1
        self.dead = set()
        self.calls = []
        self.chain = {
            20: {'pid': 20, 'ppid': 10, 'start': 7, 'mnt': 'mnt:[1]',
                 'pidns': 'pid:[1]', 'userns': 'user:[100]'},
            30: {'pid': 30, 'ppid': 20, 'start': 8, 'mnt': 'mnt:[2]',
                 'pidns': 'pid:[2]', 'userns': 'user:[200]'},
        }
        self.namespaces = [
            {'namespace': 200, 'parent': 100, 'coordinates': 'immediate-parent',
             'uid_map': [[1000, 1000, 1]], 'gid_map': [[999, 999, 1]]},
            {'namespace': 100, 'parent': None, 'coordinates': 'host-anchor',
             'uid_map': [[0, 0, 4294967295]], 'gid_map': [[0, 0, 4294967295]]},
        ]

    def peer_alive(self, fd):
        return fd not in self.dead

    def ancestry(self, pid):
        self.calls.append(('ancestry', pid))
        return copy.deepcopy(self.chain)

    def namespace_chain(self, chain, guard_pid, peer_pid, host_anchor):
        self.calls.append(('namespace_chain', guard_pid, peer_pid))
        if host_anchor is None:
            raise attestation.Incomplete('HOST_ANCHOR_UNAVAILABLE')
        return copy.deepcopy(self.namespaces)

    def observed_at(self):
        return '2026-11-12T00:00:00Z'


class AttestationTests(base.OfflineCase):
    def setUp(self):
        super().setUp()
        self.kernel = Kernel()
        self.lease = {'root': str(base.TASK_ROOT), 'guard_pid': 20, 'guard_start': 7,
                      'owner': dict(base.OWNER), 'epoch': 'original', 'pidfd': 111,
                      'root_identity': [1, 2], 'workspace_identity': [1, 2]}
        self.registry = types.SimpleNamespace(entries={base.OTHER: self.lease},
            lock=threading.RLock(), verify=mock.Mock(return_value=self.lease))
        self.original = types.SimpleNamespace(launches=self.registry)
        self.anchor = {'namespace': 100, 'sha256': 'b' * 64}
        scope = mock.patch.object(attestation, 'APPROVED_CONSUMER',
            {**base.HINTS, 'root': str(base.TASK_ROOT)})
        scope.start(); self.addCleanup(scope.stop)

    def call(self, root=base.TASK_ROOT):
        with mock.patch.object(base.worker, 'ancestry', side_effect=self.kernel.ancestry), \
             mock.patch.object(base.worker.select, 'select',
                 side_effect=lambda f, *_: ([x for x in f if x in self.kernel.dead], [], [])), \
             mock.patch.object(base.worker, 'native_file_hash', return_value=attestation.WORKER_SHA):
            return attestation.inspect_registered(vars(base.worker), self.original, root,
                30, 222, self.kernel, self.anchor)

    def test_complete_current_observation_is_closed_and_does_not_mutate_registration(self):
        before = copy.deepcopy(self.registry.entries)
        self.lease['owner']['opaque_secret'] = 'NEVER_PROJECT_THIS'
        # Unknown owner fields must not be projected, even if a trusted producer adds one.
        before = copy.deepcopy(self.registry.entries)
        result = self.call()
        self.assertEqual(result['status'], 'OK')
        self.assertEqual(result['owner'], base.OWNER)
        self.assertEqual(result['namespace_chain'], self.kernel.namespaces)
        self.assertFalse(result['historical_attestation'])
        self.assertFalse(result['execution_authorized'])
        self.assertNotIn('NEVER_PROJECT_THIS', json.dumps(result))
        self.assertEqual(before, self.registry.entries)
        self.assertGreaterEqual(self.registry.verify.call_count, 2)

    def test_foreign_root_missing_ambiguous_and_reused_guard_deny(self):
        for case in ('root', 'missing', 'ambiguous', 'reuse'):
            with self.subTest(case=case):
                entries = copy.deepcopy(self.registry.entries)
                if case == 'root': self.lease['root'] = '/foreign'
                if case == 'missing': self.registry.entries.clear()
                if case == 'ambiguous': self.registry.entries[base.TASK] = copy.deepcopy(self.lease)
                if case == 'reuse': self.kernel.chain[20]['start'] = 999
                result = self.call()
                self.assertEqual(result['status'], 'DENIED')
                self.assertNotIn('owner', result)
                self.registry.entries = entries
                self.lease = entries[base.OTHER]
                self.kernel.chain[20]['start'] = 7

    def test_dead_peer_never_falls_back_to_numeric_pid(self):
        self.kernel.dead.add(222)
        self.assertEqual(self.call()['status'], 'DENIED')
        self.assertFalse(self.kernel.calls)

    def test_mapping_gap_unknown_coordinates_and_missing_host_anchor_are_unknown(self):
        original = copy.deepcopy(self.kernel.namespaces)
        for case in ('gap', 'coordinates', 'anchor', 'overlap'):
            with self.subTest(case=case):
                if case == 'gap': self.kernel.namespaces[0]['parent'] = 999
                if case == 'coordinates': self.kernel.namespaces[0]['coordinates'] = 'observer-composed'
                if case == 'anchor': self.anchor = None
                if case == 'overlap': self.kernel.namespaces[0]['uid_map'].append([1000, 8, 1])
                result = self.call()
                self.assertEqual(result['status'], 'UNKNOWN')
                self.assertNotIn('namespace_chain', result)
                self.kernel.namespaces = copy.deepcopy(original)
                self.anchor = {'namespace': 100, 'sha256': 'b' * 64}

    def test_generation_drift_during_capture_denies_without_disposition(self):
        original_capture = self.kernel.namespace_chain
        def drift(*args):
            value = original_capture(*args)
            self.lease['owner']['ownership_generation'] = 2
            return value
        with mock.patch.object(self.kernel, 'namespace_chain', side_effect=drift):
            result = self.call()
        self.assertEqual(result['status'], 'DENIED')
        self.assertIn(base.OTHER, self.registry.entries)
        self.assertNotIn('namespace_chain', result)

    def test_original_verifier_denial_for_wrong_task_session_or_revocation_is_retained(self):
        for denial in ('task', 'session', 'revoked', 'epoch'):
            self.registry.verify.side_effect = base.worker.WorkerError(denial)
            self.assertEqual(self.call()['status'], 'DENIED')
        self.assertEqual(len(self.registry.entries), 1)

    def test_mapping_io_unavailable_is_unknown_without_private_error_text(self):
        with mock.patch.object(self.kernel, 'namespace_chain',
                side_effect=PermissionError('opaque private process detail')):
            receipt = self.call()
        self.assertEqual(receipt['status'], 'UNKNOWN')
        self.assertEqual(receipt['reason'], 'NAMESPACE_OBSERVATION_UNAVAILABLE')
        self.assertNotIn('opaque', json.dumps(receipt))

    def test_other_authenticated_task_session_workspace_or_root_cannot_use_this_scope(self):
        for key in ('task_id', 'session_id', 'workspace_id', 'root'):
            before = copy.deepcopy(self.lease)
            with self.subTest(key=key):
                if key == 'root':
                    self.lease['root'] = '/other-authenticated-root'
                    receipt = self.call(Path(self.lease['root']))
                else:
                    self.lease['owner'][key] = base.OTHER
                    receipt = self.call()
                self.assertEqual(receipt['status'], 'DENIED')
                self.assertEqual(receipt['reason'], 'CONSUMER_OUTSIDE_APPROVED_SCOPE')
                self.assertNotIn('owner', receipt)
                self.assertNotIn(('namespace_chain', 20, 30), self.kernel.calls)
            self.lease.clear(); self.lease.update(before)

    def test_concurrent_ambiguity_is_denied_without_revoking_any_registration(self):
        capture = self.kernel.namespace_chain
        def ambiguous(*args):
            value = capture(*args)
            self.registry.entries[base.TASK] = copy.deepcopy(self.lease)
            return value
        with mock.patch.object(self.kernel, 'namespace_chain', side_effect=ambiguous):
            receipt = self.call()
        self.assertEqual(receipt['status'], 'DENIED')
        self.assertEqual(len(self.registry.entries), 2)

    def test_composes_with_actual_original_registrar_not_only_a_fake_verifier(self):
        with base.LaunchTests.launch_fixture(self) as (launches, fixture):
            base.LaunchTests.register(self, launches, fixture)
            for record in fixture.records.values():
                record.update(userns='user:[100]', mnt='mnt:[1]', pidns='pid:[1]')
            fixture.records[30] = {'pid': 30, 'ppid': 10, 'start': 300,
                'mnt': 'mnt:[2]', 'pidns': 'pid:[2]', 'userns': 'user:[200]'}
            fixture.chain.side_effect = lambda pid: {k: dict(fixture.records[k]) for k in (10, 30, 99)}
            kernel = Kernel(); kernel.ancestry = fixture.chain
            original = types.SimpleNamespace(launches=launches)
            before = copy.deepcopy(launches.entries)
            with mock.patch.object(base.worker, 'native_file_hash', return_value=attestation.WORKER_SHA), \
                 mock.patch.object(attestation, 'APPROVED_CONSUMER',
                    {**base.HINTS, 'root': str(fixture.root)}):
                receipt = attestation.inspect_registered(vars(base.worker), original,
                    fixture.root, 30, 222, kernel, self.anchor)
                self.assertEqual(receipt['status'], 'OK')
                fixture.metadata.return_value = {**base.OWNER, 'session_id': base.OTHER}
                receipt = attestation.inspect_registered(vars(base.worker), original,
                    fixture.root, 30, 222, kernel, self.anchor)
                self.assertEqual(receipt['status'], 'DENIED')
            self.assertEqual(launches.entries, before)


class LinuxReaderTests(base.OfflineCase):
    def tearDown(self):
        if hasattr(self, 'kernel_stack'):
            self.kernel_stack.close()
        super().tearDown()

    def fixture(self, parent=100, process_changed=False):
        worker = {'process': lambda pid: {'start': 999} if process_changed else self.chain[pid],
                  'native_boot_id': lambda: 'synthetic-boot'}
        reader = attestation.LinuxKernel(worker)
        self.chain = {20: {'start': 7, 'userns': 'user:[100]'},
                      30: {'start': 8, 'userns': 'user:[200]'}}
        full = [[0, 0, 4294967295]]
        anchor = {'namespace': 100, 'boot_id': 'synthetic-boot',
                  'uid_map': full, 'gid_map': full}
        stack = ExitStack(); self.kernel_stack = stack
        original_stat = attestation.os.stat
        stack.enter_context(mock.patch.object(attestation.os, 'getpid', return_value=99))
        stack.enter_context(mock.patch.object(attestation.os, 'stat',
            side_effect=lambda path, *args, **kwargs: types.SimpleNamespace(st_ino=100)
            if path == '/proc/self/ns/user' else original_stat(path, *args, **kwargs)))
        stack.enter_context(mock.patch.object(attestation.os, 'pidfd_open', return_value=301))
        stack.enter_context(mock.patch.object(reader, 'peer_alive', return_value=True))
        stack.enter_context(mock.patch.object(attestation.os, 'open',
            side_effect=lambda path, flags: 302 if path == '/proc/30/ns/user'
            else (_ for _ in ()).throw(AssertionError('unexpected namespace path'))))
        stack.enter_context(mock.patch.object(attestation.os, 'fstat',
            side_effect=lambda fd: types.SimpleNamespace(st_ino=200 if fd == 302 else parent)))
        ioctl = stack.enter_context(mock.patch.object(attestation.fcntl, 'ioctl', return_value=303))
        stack.enter_context(mock.patch.object(attestation, 'read_map',
            side_effect=lambda pid, name: full if pid == 99 else [[1000, 1000, 1]]))
        closed = stack.enter_context(mock.patch.object(attestation.os, 'close'))
        for name in ('listdir', 'scandir'):
            stack.enter_context(mock.patch.object(attestation.os, name,
                side_effect=AssertionError('process discovery forbidden')))
        for name in ('iterdir', 'glob', 'rglob'):
            stack.enter_context(mock.patch.object(Path, name,
                side_effect=AssertionError('path/process discovery forbidden')))
        return reader, anchor, ioctl, closed

    def test_direct_parent_maps_are_kernel_linked_and_all_owned_fds_close(self):
        reader, anchor, ioctl, closed = self.fixture()
        rows = reader.namespace_chain(self.chain, 20, 30, anchor)
        self.assertEqual([x['namespace'] for x in rows], [200, 100])
        self.assertEqual(rows[0]['coordinates'], 'immediate-parent')
        ioctl.assert_called_once_with(302, attestation.NS_GET_PARENT)
        self.assertEqual(closed.call_args_list, [mock.call(303), mock.call(302), mock.call(301)])

    def test_intermediate_observer_relative_map_is_not_mislabeled(self):
        reader, anchor, _, closed = self.fixture(parent=300)
        with self.assertRaisesRegex(attestation.Incomplete, 'INTERMEDIATE_MAP_COORDINATES_UNAVAILABLE'):
            reader.namespace_chain(self.chain, 20, 30, anchor)
        self.assertEqual(closed.call_count, 3)

    def test_inaccessible_parent_is_unknown_and_fds_close(self):
        reader, anchor, ioctl, closed = self.fixture()
        ioctl.side_effect = PermissionError('private syscall detail')
        with self.assertRaisesRegex(attestation.Incomplete, '^NAMESPACE_PARENT_UNAVAILABLE$'):
            reader.namespace_chain(self.chain, 20, 30, anchor)
        self.assertEqual(closed.call_count, 2)

    def test_reused_process_is_rejected_before_namespace_open(self):
        reader, anchor, ioctl, closed = self.fixture(process_changed=True)
        with self.assertRaisesRegex(attestation.Incomplete, 'NAMESPACE_PROCESS_CHANGED'):
            reader.namespace_chain(self.chain, 20, 30, anchor)
        ioctl.assert_not_called(); closed.assert_called_once_with(301)

    def test_foreign_host_anchor_does_not_trigger_proc_discovery(self):
        reader, anchor, ioctl, _ = self.fixture()
        anchor['namespace'] = 999
        with self.assertRaisesRegex(attestation.Incomplete, 'HOST_BOUNDARY_NOT_ATTESTED'):
            reader.namespace_chain(self.chain, 20, 30, anchor)
        ioctl.assert_not_called()

    def test_proc_map_parser_bounds_and_rejects_malformed_rows(self):
        for raw in (b'1 2 0\n', b'-1 2 1\n', b'1 2 3\n2 8 1\n', b'x y z\n', b'0'*65537):
            with self.subTest(raw_length=len(raw)), \
                 mock.patch.object(attestation.os, 'open', return_value=900), \
                 mock.patch.object(attestation.os, 'fdopen', return_value=io.BytesIO(raw)), \
                 self.assertRaises(attestation.Incomplete):
                attestation.read_map(30, 'gid_map')

    def test_closed_json_rejects_duplicate_operator_fields(self):
        with self.assertRaisesRegex(attestation.Incomplete, 'DUPLICATE_FIELD'):
            attestation.closed_json(b'{"namespace":100,"namespace":999}')


class EntryTests(base.OfflineCase):
    def invoke(self, args, *, uid=None, missing_pidfd=False, domain=socket.AF_UNIX):
        class Peer:
            def __enter__(inner): return inner
            def __exit__(inner, *unused): pass
            def getsockopt(inner, level, name, *unused):
                if name == socket.SO_DOMAIN: return domain
                if name == socket.SO_TYPE: return socket.SOCK_STREAM
                if name == socket.SO_PEERCRED:
                    return struct.pack('3i', 30, attestation.os.getuid() if uid is None else uid, 0)
                if name == 77:
                    if missing_pidfd: raise OSError('opaque peer failure')
                    return 222
                raise AssertionError('unsupported socket option')
        worker = {'native_file_hash': lambda path: attestation.WORKER_SHA, '__file__': 'fixture'}
        stdin = types.SimpleNamespace(stream=types.SimpleNamespace(fileno=lambda: 66))
        with mock.patch.object(attestation.socket, 'fromfd', return_value=Peer()) as socket_copy, \
             mock.patch.object(attestation, 'load_host_anchor', return_value={'namespace': 100}), \
             mock.patch.object(attestation, 'inspect_registered',
                return_value=attestation.result('OK', 'SYNTHETIC')) as inspect, \
             mock.patch.object(attestation.os, 'pidfd_open') as numeric_fallback, \
             mock.patch.object(attestation.os, 'close') as close:
            response = attestation.handle(types.SimpleNamespace(TEST_WORKERS=object()),
                worker, base.TASK_ROOT, base.TASK_ROOT, args, stdin)
            numeric_fallback.assert_not_called()
            return response, socket_copy.call_count, inspect.call_count, close.call_count

    def test_exact_entry_uses_original_peer_pidfd_and_no_numeric_fallback(self):
        response, sockets, captures, closed = self.invoke(['inspect'])
        self.assertEqual(response['returncode'], 0)
        self.assertEqual((sockets, captures, closed), (1, 1, 1))

    def test_absent_pidfd_foreign_uid_or_wrong_domain_deny_before_capture(self):
        for options in ({'missing_pidfd': True}, {'uid': attestation.os.getuid()+1},
                        {'domain': socket.AF_INET}):
            with self.subTest(options=options):
                response, _, captures, _ = self.invoke(['inspect'], **options)
                self.assertEqual(response['returncode'], 78)
                self.assertEqual(captures, 0)
                self.assertNotIn('opaque', json.dumps(response))

    def test_target_ids_flags_and_extra_argv_are_not_an_interface(self):
        for args in ([], ['inspect', '--task-id', base.OTHER], ['run'], ['inspect', '30']):
            with self.subTest(args=args):
                response, sockets, captures, _ = self.invoke(args)
                self.assertEqual(response['returncode'], 64)
                self.assertEqual((sockets, captures), (0, 0))


if __name__ == '__main__':
    unittest.main()
