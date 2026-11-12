#!/usr/bin/env python3
"""Discoverable independent offline regressions for worker identity and custody.

These synthetic checks are not native caller qualification or activation proof.
No live task, process, socket, worker, source checkout or credential is inspected.
"""
from contextlib import ExitStack, contextmanager, redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sqlite3
import runpy
import socket
import stat
import sys
import tarfile
import tempfile
import threading
import types
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'independent_test_worker', ROOT / 'scripts/kandev-test-worker.py')
worker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = worker
SPEC.loader.exec_module(worker)

TASK = '11111111-1111-4111-8111-111111111111'
WORKSPACE = '22222222-2222-4222-8222-222222222222'
SESSION = '33333333-3333-4333-8333-333333333333'
INCARNATION = '44444444-4444-4444-8444-444444444444'
OTHER = '55555555-5555-4555-8555-555555555555'
ENVIRONMENT = '66666666-6666-4666-8666-666666666666'
EXECUTION = '77777777-7777-4777-8777-777777777777'
TASK_ROOT = Path('/data/tasks/task_a')
HINTS = {'task_id': TASK, 'workspace_id': WORKSPACE, 'session_id': SESSION}
OWNER = {**HINTS, 'incarnation': INCARNATION, 'environment_id': ENVIRONMENT,
         'ownership_generation': 1, 'execution_id': EXECUTION}
OFFLINE_ACTIVE = False
FORBIDDEN_ATTEMPTS = []


def offline(event, args):
    if not OFFLINE_ACTIVE:
        return
    if event in ('socket.connect', 'socket.bind', 'socket.getaddrinfo',
                 'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn'):
        FORBIDDEN_ATTEMPTS.append(event)
        raise AssertionError('independent offline fixture denied live dispatch')
    if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = os.fsdecode(args[0])
        if path == '/proc' or path.startswith('/proc/'):
            FORBIDDEN_ATTEMPTS.append('live process read')
            raise AssertionError('independent fixture denied live process inspection')


sys.addaudithook(offline)


class OfflineCase(unittest.TestCase):
    def setUp(self):
        global OFFLINE_ACTIVE
        OFFLINE_ACTIVE = True
        self.temporary = tempfile.TemporaryDirectory(prefix='independent-worker-test-')
        self.base = Path(self.temporary.name)

    def tearDown(self):
        global OFFLINE_ACTIVE
        try:
            self.temporary.cleanup()
        finally:
            OFFLINE_ACTIVE = False


class MetadataTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.database = self.base / 'metadata.db'
        with sqlite3.connect(self.database) as connection:
            connection.executescript('''
                CREATE TABLE tasks(id TEXT,workspace_id TEXT,archived_at TEXT);
                CREATE TABLE task_environments(
                    id TEXT,task_id TEXT,task_dir_name TEXT,status TEXT,
                    ownership_generation INTEGER,workspace_path TEXT);
                CREATE TABLE task_sessions(
                    id TEXT,task_id TEXT,task_environment_id TEXT,
                    queue_incarnation_id TEXT,state TEXT,workspace_path TEXT);
                CREATE TABLE executors_running(
                    id TEXT,task_id TEXT,session_id TEXT,pid INTEGER,
                    local_pid INTEGER,status TEXT,worktree_path TEXT,
                    agent_execution_id TEXT,runtime TEXT,metadata TEXT);
            ''')
            connection.execute('INSERT INTO tasks VALUES(?,?,NULL)', (TASK, WORKSPACE))
            connection.execute('INSERT INTO task_environments VALUES(?,?,?,?,?,?)',
                               (ENVIRONMENT, TASK, TASK_ROOT.name, 'ready', 1, str(TASK_ROOT)))
            connection.execute('INSERT INTO task_sessions VALUES(?,?,?,?,?,?)',
                               (SESSION, TASK, ENVIRONMENT, INCARNATION, 'RUNNING', str(TASK_ROOT)))
            connection.execute('INSERT INTO executors_running VALUES(?,?,?,?,?,?,?,?,?,?)',
                               (SESSION, TASK, SESSION, 100, 0, 'running',
                                str(TASK_ROOT / 'repo'), EXECUTION, 'standalone', '{}'))

    def update(self, sql, values=()):
        with sqlite3.connect(self.database) as connection:
            connection.execute(sql, values)

    def resolve(self, hints=None, ancestors=None, registering=False):
        return worker.metadata(self.database, TASK_ROOT,
                               HINTS if hints is None else hints,
                               {100: {}} if ancestors is None else ancestors,
                               registering=registering)

    def test_exact_principal_and_nested_own_checkout_are_resolved_read_only(self):
        with sqlite3.connect(self.database) as connection:
            before = tuple(connection.iterdump())
        self.assertEqual(self.resolve(), OWNER)
        self.update('UPDATE executors_running SET worktree_path=?', (str(TASK_ROOT),))
        self.assertEqual(self.resolve(), OWNER)
        self.update('UPDATE executors_running SET worktree_path=?', (str(TASK_ROOT / 'repo'),))
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(tuple(connection.iterdump()), before)

    def test_sibling_prefix_wildcards_and_parent_traversal_are_not_own_roots(self):
        for path in ('/data/tasks/taskXa/repo', '/data/tasks/task_ab/repo',
                     '/data/tasks/task_a/../foreign', '/data/tasks/foreign/repo'):
            with self.subTest(path=path):
                self.update('UPDATE executors_running SET worktree_path=?', (path,))
                with self.assertRaises(worker.WorkerError):
                    self.resolve()

    def test_root_only_backend_execution_path_does_not_require_git_metadata(self):
        self.update("UPDATE executors_running SET worktree_path='', metadata=?",
                    (json.dumps({'original_workspace_path': str(TASK_ROOT)}),))
        self.assertEqual(self.resolve(), {**OWNER, 'execution_workspace_path': str(TASK_ROOT)})

    def test_existing_upstream_workspace_records_must_agree(self):
        self.update("UPDATE executors_running SET worktree_path='', metadata=?",
                    (json.dumps({'original_workspace_path': str(TASK_ROOT)}),))
        for table in ('task_sessions', 'task_environments'):
            for value in ('', None, '/data/tasks/foreign', str(TASK_ROOT / 'other')):
                self.update('UPDATE ' + table + ' SET workspace_path=?', (value,))
                with self.subTest(table=table, value=value), self.assertRaises(worker.WorkerError):
                    self.resolve()
            self.update('UPDATE ' + table + ' SET workspace_path=?', (str(TASK_ROOT),))
        self.assertEqual(self.resolve(), {**OWNER, 'execution_workspace_path': str(TASK_ROOT)})

    def test_uninstalled_core_metadata_is_not_an_admission_source(self):
        self.update("UPDATE executors_running SET worktree_path='', metadata=?",
                    (json.dumps({'execution_workspace_path': str(TASK_ROOT)}),))
        with self.assertRaises(worker.WorkerError):
            self.resolve()

    def test_invalid_execution_workspace_proof_never_falls_back_to_git(self):
        for path in ('', None, 3, '/data/tasks/foreign',
                     '/data/tasks/task_a/../foreign', 'relative/path'):
            self.update('UPDATE executors_running SET metadata=?',
                        (json.dumps({'original_workspace_path': path}),))
            with self.subTest(path=path), self.assertRaises(worker.WorkerError):
                self.resolve()
        self.update("UPDATE executors_running SET metadata='not-json'")
        with self.assertRaises(worker.WorkerError):
            self.resolve()

    def test_oversized_or_duplicate_workspace_metadata_fails_closed(self):
        values = (
            json.dumps({'padding': 'x' * (256 * 1024)}),
            '{"original_workspace_path":"/data/tasks/task_a","original_workspace_path":"/data/tasks/task_a"}',
        )
        for value in values:
            self.update('UPDATE executors_running SET metadata=?', (value,))
            with self.subTest(bytes=len(value)), self.assertRaises(worker.WorkerError):
                self.resolve()

    def test_malformed_runtime_identity_and_zero_generation_fail_closed(self):
        for column in ('agent_execution_id',):
            for value in (' ', 'not-an-execution', '-' * 36):
                self.update('UPDATE executors_running SET ' + column + '=?', (value,))
                with self.subTest(value=value), self.assertRaises(worker.WorkerError):
                    self.resolve()
        self.update('UPDATE executors_running SET agent_execution_id=?', (EXECUTION,))
        self.update('UPDATE task_environments SET ownership_generation=0')
        with self.assertRaises(worker.WorkerError):
            self.resolve()

    def test_missing_root_only_workspace_proof_remains_denied(self):
        self.update("UPDATE executors_running SET worktree_path='',metadata='{}'")
        with self.assertRaises(worker.WorkerError):
            self.resolve()

    def test_native_witness_requires_actual_execution_controller_and_running_state(self):
        self.update("UPDATE executors_running SET pid=0,local_pid=100")
        good = {'execution_id': EXECUTION, 'controller_pid': 100}
        self.assertEqual(worker.metadata(self.database, TASK_ROOT, HINTS, {100: {}}, native=good), OWNER)
        for witness in ({**good, 'execution_id': OTHER}, {**good, 'controller_pid': 101}):
            with self.subTest(witness=witness), self.assertRaises(worker.WorkerError):
                worker.metadata(self.database, TASK_ROOT, HINTS, {100: {}}, native=witness)
        self.update("UPDATE executors_running SET status='starting'")
        with self.assertRaises(worker.WorkerError):
            worker.metadata(self.database, TASK_ROOT, HINTS, {100: {}}, native=good)

    def test_runtime_execution_replacement_is_not_the_unchanged_session_row(self):
        self.assertEqual(self.resolve()['execution_id'], EXECUTION)
        self.update('UPDATE executors_running SET agent_execution_id=?', (OTHER,))
        self.assertEqual(self.resolve()['execution_id'], OTHER)

    def test_empty_runtime_identity_and_non_native_runtimes_fail_closed(self):
        for value in ('', None):
            self.update('UPDATE executors_running SET agent_execution_id=?', (value,))
            with self.assertRaises(worker.WorkerError):
                self.resolve()
        self.update('UPDATE executors_running SET agent_execution_id=?', (EXECUTION,))
        for runtime in ('docker', 'remote_ssh', 'sprites', '', None):
            self.update('UPDATE executors_running SET runtime=?', (runtime,))
            with self.assertRaises(worker.WorkerError):
                self.resolve()

    def test_spoofed_partial_and_foreign_principals_are_rejected(self):
        for hints in ({'task_id': TASK}, {'session_id': SESSION},
                      {**HINTS, 'task_id': OTHER}, {**HINTS, 'session_id': OTHER},
                      {**HINTS, 'workspace_id': OTHER}, {'task_id': 'not-an-id'}):
            with self.subTest(hints=hints), self.assertRaises(worker.WorkerError):
                self.resolve(hints=hints)

    def test_unrelated_executor_ancestry_is_rejected(self):
        with self.assertRaises(worker.WorkerError):
            self.resolve(ancestors={200: {}})

    def test_missing_pid_exception_is_registration_only(self):
        self.update("UPDATE executors_running SET pid=0,local_pid=0,status='starting'")
        self.assertEqual(self.resolve(ancestors={}, registering=True), OWNER)
        with self.assertRaises(worker.WorkerError):
            self.resolve(ancestors={})
        with self.assertRaises(worker.WorkerError):
            self.resolve(hints={}, ancestors={}, registering=True)
        self.update("UPDATE executors_running SET status='running'")
        with self.assertRaises(worker.WorkerError):
            self.resolve(registering=True)

    def test_ambiguous_active_execution_is_not_selected_arbitrarily(self):
        self.update('INSERT INTO executors_running VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (OTHER, TASK, SESSION, 100, 0, 'running', str(TASK_ROOT / 'repo'), OTHER, 'standalone', '{}'))
        with self.assertRaises(worker.WorkerError):
            self.resolve()

    def test_terminal_archived_or_missing_incarnation_launches_fail_closed(self):
        changes = (
            ("UPDATE tasks SET archived_at='archived'", 'UPDATE tasks SET archived_at=NULL'),
            ("UPDATE task_environments SET status='deleted'", "UPDATE task_environments SET status='ready'"),
            ("UPDATE task_sessions SET state='COMPLETED'", "UPDATE task_sessions SET state='RUNNING'"),
            ("UPDATE executors_running SET status='stopped'", "UPDATE executors_running SET status='running'"),
            ("UPDATE task_sessions SET queue_incarnation_id=''", None),
        )
        for change, restore in changes:
            with self.subTest(change=change):
                self.update(change)
                with self.assertRaises(worker.WorkerError):
                    self.resolve()
                if restore:
                    self.update(restore)


class NativeAcceptanceTests(OfflineCase):
    def test_native_launch_environment_is_closed_bounded_and_nonsecret(self):
        raw = (b'KANDEV_TASK_ID=' + TASK.encode() + b'\0KANDEV_SESSION_ID=' + SESSION.encode()
               + b'\0KANDEV_INSTANCE_ID=' + EXECUTION.encode() + b'\0SECRET=synthetic-secret\0')
        self.assertEqual(worker.native_launch_ids(raw),
                         {'task_id': TASK, 'session_id': SESSION, 'execution_id': EXECUTION})
        for data in (b'', raw + b'KANDEV_TASK_ID=' + TASK.encode() + b'\0',
                     raw.replace(EXECUTION.encode(), b'synthetic-secret'), b'x' * (1024 * 1024 + 1)):
            with self.subTest(size=len(data)), self.assertRaises(worker.WorkerError) as caught:
                worker.native_launch_ids(data)
            self.assertNotIn('synthetic-secret', str(caught.exception))


class NativeSnapshotTests(OfflineCase):
    @contextmanager
    def fixture(self):
        root = Path(tempfile.mkdtemp(prefix='source-', dir=self.base))
        def exe(inode):
            return types.SimpleNamespace(st_uid=0, st_mode=0o100755, st_dev=9, st_ino=inode)
        outer = {'mnt': 'outer-mnt', 'userns': 'outer-user', 'pidns': 'outer-pid'}
        broker = {**outer, 'pid': 99, 'start': 990, 'exe': exe(99)}
        backend = {**outer, 'pid': 67, 'ppid': 1, 'start': 670, 'exe': exe(67), 'argv': [b'kandev', b'__backend']}
        controller = {**outer, 'pid': 267, 'ppid': 67, 'start': 2670, 'exe': exe(267)}
        anchor = {**outer, 'pid': 10, 'ppid': 267, 'start': 100, 'exe': exe(10), 'cwd': str(root)}
        chain = {10: anchor, 267: controller, 67: backend}
        owner = {**OWNER, 'execution_workspace_path': str(root)}
        raw = (b'KANDEV_TASK_ID=' + TASK.encode() + b'\0KANDEV_SESSION_ID=' + SESSION.encode()
               + b'\0KANDEV_INSTANCE_ID=' + EXECUTION.encode() + b'\0')
        original_open, original_stat = open, os.stat
        files = {'/usr/bin/bwrap': exe(10), '/usr/local/bin/agentctl': exe(267),
                 '/app/apps/backend/bin/kandev': exe(67), '/proc/10/cwd': root.stat()}
        def fixture_stat(path, *args, **kwargs):
            if os.fsdecode(path) in files:
                return files[os.fsdecode(path)]
            return original_stat(path, *args, **kwargs)
        def fixture_open(path, *args, **kwargs):
            if os.fsdecode(path) == '/proc/10/environ':
                return io.BytesIO(raw)
            return original_open(path, *args, **kwargs)
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(worker, 'process', return_value=broker))
            stack.enter_context(mock.patch.object(worker, 'ancestry', return_value=chain))
            metadata = stack.enter_context(mock.patch.object(worker, 'metadata', return_value=owner))
            stack.enter_context(mock.patch.object(worker, 'native_boot_id', return_value=OTHER))
            stack.enter_context(mock.patch.object(worker, 'native_file_hash', return_value='a' * 64))
            stack.enter_context(mock.patch.object(worker, 'native_backend_custody', return_value={'sha256': 'b' * 64, 'fingerprint': [1, 2]}))
            stack.enter_context(mock.patch.object(worker.os, 'stat', side_effect=fixture_stat))
            stack.enter_context(mock.patch('builtins.open', side_effect=fixture_open))
            yield root, chain, files, metadata

    def test_exact_native_process_and_existing_upstream_path_produce_structural_evidence_only(self):
        with self.fixture() as (root, chain, files, metadata):
            result = worker.native_binding_snapshot('fixture.db', root, 10)
            self.assertEqual(result['owner']['execution_id'], EXECUTION)
            self.assertEqual(result['anchor']['pid'], 10)
            self.assertEqual(result['controller']['pid'], 267)
            self.assertNotIn('argv', str(result))

    def test_official_service_owned_backend_is_allowed_without_chown_or_binary_changes(self):
        with self.fixture() as (root, chain, files, metadata):
            files['/app/apps/backend/bin/kandev'].st_uid = os.getuid()
            snapshot = worker.native_binding_snapshot('fixture.db', root, 10)
            self.assertIn('custody', snapshot['backend'])

    def test_wrong_outer_namespace_parent_executable_backend_or_workspace_is_denied(self):
        cases = ('namespace', 'parent', 'executable', 'backend', 'workspace', 'execution')
        for case in cases:
            with self.subTest(case=case), self.fixture() as (root, chain, files, metadata):
                if case == 'namespace': chain[10]['mnt'] = 'inner'
                if case == 'parent': chain[10]['ppid'] = 123
                if case == 'executable': chain[10]['exe'] = types.SimpleNamespace(st_dev=9, st_ino=123)
                if case == 'backend': chain[67]['argv'] = [b'fake']
                if case == 'workspace': chain[10]['cwd'] = str(root / 'foreign')
                if case == 'execution': metadata.return_value = {**metadata.return_value, 'execution_id': OTHER}
                with self.assertRaises(worker.WorkerError):
                    worker.native_binding_snapshot('fixture.db', root, 10)


class NativeBackendCustodyTests(OfflineCase):
    def test_shipped_service_owned_backend_is_hashed_and_fingerprint_changes_are_visible(self):
        path = self.base / 'synthetic-backend'
        path.write_bytes(b'official synthetic binary')
        path.chmod(0o644)
        record = {'exe': path.stat()}
        original = worker.native_backend_custody(record, path)
        self.assertEqual(original['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(worker.native_backend_custody(record, path), original)
        path.write_bytes(b'changed synthetic binary!')
        changed = worker.native_backend_custody(record, path)
        self.assertNotEqual(changed['sha256'], original['sha256'])
        self.assertNotEqual(changed['fingerprint'], original['fingerprint'])
        path.write_bytes(b'official synthetic binary')
        restored = worker.native_backend_custody(record, path)
        self.assertEqual(restored['sha256'], original['sha256'])
        self.assertNotEqual(restored['fingerprint'], original['fingerprint'])

    def test_wrong_running_inode_group_writes_and_symlink_are_not_backend_custody(self):
        path = self.base / 'synthetic-backend'
        path.write_bytes(b'official fixture')
        path.chmod(0o644)
        info = path.stat()
        with self.assertRaises(worker.WorkerError):
            worker.native_backend_custody({'exe': types.SimpleNamespace(st_dev=info.st_dev, st_ino=info.st_ino+1)}, path)
        path.chmod(0o664)
        with self.assertRaises(worker.WorkerError):
            worker.native_backend_custody({'exe': info}, path)
        path.chmod(0o644)
        alias = self.base / 'alias'
        alias.symlink_to(path)
        with self.assertRaises(OSError):
            worker.native_backend_custody({'exe': info}, alias)

    def test_actual_peer_backend_view_must_be_read_only(self):
        with mock.patch.object(worker.os, 'statvfs', return_value=types.SimpleNamespace(f_flag=os.ST_RDONLY)):
            worker.native_backend_readonly(30)
        with mock.patch.object(worker.os, 'statvfs', return_value=types.SimpleNamespace(f_flag=0)):
            with self.assertRaises(worker.WorkerError):
                worker.native_backend_readonly(30)


class NativePluginTransportTests(OfflineCase):
    def test_registered_and_finite_caches_are_separate_without_lease_in_argv(self):
        module=runpy.run_path(str(ROOT/'scripts/kandev-agent-docker-operations.py'))
        source=b'root-owned synthetic module';digest=hashlib.sha256(source).hexdigest()
        registered=types.SimpleNamespace(control_hash=digest,handle=mock.Mock(return_value={'returncode':0}),reject=mock.Mock())
        finite=types.SimpleNamespace(control_hash=digest,handle=mock.Mock(),reject=mock.Mock())
        original=types.SimpleNamespace(lock=threading.RLock(),_registered_admission_v6=registered,_native_admission_v6=finite)
        broker=types.SimpleNamespace(TEST_WORKERS=original,KANDEV_DB='fixture',BrokerError=worker.WorkerError)
        left,right=socket.socketpair()
        try:
            with left.makefile('rb') as stream,mock.patch.dict(module['native_worker'].__globals__,{'native_module_bytes':lambda path:source}):
                request=types.SimpleNamespace(stream=stream)
                result=module['handle'](broker,TASK_ROOT,TASK_ROOT,['kandev-worker-v6-registered','probe'],request)
                self.assertEqual(result,{'returncode':0});finite.handle.assert_not_called()
                self.assertEqual(registered.handle.call_args.args[2],['probe'])
                registered.handle.side_effect=worker.WorkerError('original registrar denied')
                with self.assertRaises(worker.WorkerError):module['handle'](broker,TASK_ROOT,TASK_ROOT,['kandev-worker-v6-registered','probe'],request)
                finite.handle.assert_not_called()
        finally:left.close();right.close()

    def test_only_closed_input_errors_are_exposed_without_rejected_content(self):
        module = runpy.run_path(str(ROOT / 'scripts/kandev-agent-docker-operations.py'))
        for message, code in [('selection manifest binding differs', 'TC_INPUTS_STALE'),
                              ('selected source exceeds copy limit', 'TC_INPUTS_QUOTA'),
                              ('image pin is absent from operator-reviewed policy', 'TC_IMAGE_UNAPPROVED'),
                              ('approved image artifact preparation failed', 'TC_IMAGE_ACQUISITION_FAILED')]:
            self.assertTrue(module['native_worker_error'](worker.WorkerError(message)).startswith(code + ':'))
        secret = 'synthetic-rejected-secret /foreign/private/path'
        self.assertEqual(module['native_worker_error'](ValueError(secret)),
                         'native test worker admission failed; no automatic retry')

    def test_actual_unix_socket_peer_is_forwarded_and_duplicate_fd_closed(self):
        module = runpy.run_path(str(ROOT / 'scripts/kandev-agent-docker-operations.py'))
        original = types.SimpleNamespace(lock=threading.RLock(), policy_path='synthetic-policy')
        adapter = types.SimpleNamespace(control_hash='', handle=mock.Mock(return_value={'returncode': 0}))
        factory = mock.Mock(return_value=adapter)
        broker = types.SimpleNamespace(TEST_WORKERS=original, KANDEV_DB='fixture.db', BrokerError=worker.WorkerError)
        worker_path = ROOT / 'scripts/kandev-test-worker.py'
        digest = hashlib.sha256(worker_path.read_bytes()).hexdigest()
        adapter.control_hash = digest
        original_fstat = os.fstat
        def root_owned(fd):
            info = original_fstat(fd)
            values = list(info)
            values[4] = 0
            values[0] &= ~0o022
            return os.stat_result(values)
        left, right = socket.socketpair()
        duplicated = []
        original_fromfd = socket.fromfd
        original_exec = exec
        def execute(code, namespace):
            original_exec(code, namespace)
            namespace['ExistingNativeService'] = factory
            namespace['load_selected_policy'] = mock.Mock(return_value='a' * 64)
        def duplicate(*args):
            peer = original_fromfd(*args)
            duplicated.append(peer)
            return peer
        try:
            with left.makefile('rb') as stream, mock.patch.object(os, 'fstat', root_owned), \
                 mock.patch('builtins.exec', side_effect=execute), \
                 mock.patch.object(module['socket'], 'fromfd', side_effect=duplicate):
                stdin = types.SimpleNamespace(stream=stream)
                for _ in range(2):
                    self.assertEqual(module['handle'](broker, TASK_ROOT, TASK_ROOT, ['kandev-worker-v6', 'probe'], stdin),
                                     {'returncode': 0})
                factory.assert_called_once_with(original, 'fixture.db', digest, protocol_generation=6)
                self.assertEqual(adapter.handle.call_args.args[:4], (TASK_ROOT, TASK_ROOT, ['probe'], os.getpid()))
                self.assertIsInstance(adapter.handle.call_args.args[4], int)
                self.assertTrue(all(peer.fileno() == -1 for peer in duplicated))
                with mock.patch.object(module['select'], 'select', return_value=([123], [], [])):
                    with self.assertRaises(worker.WorkerError):
                        module['handle'](broker, TASK_ROOT, TASK_ROOT, ['kandev-worker-v6', 'probe'], stdin)
                self.assertEqual(adapter.handle.call_count, 2)
                adapter.reject = mock.Mock()
                adapter.control_hash = 'b' * 64
                with self.assertRaises(worker.WorkerError):
                    module['handle'](broker, TASK_ROOT, TASK_ROOT, ['kandev-worker-v6', 'probe'], stdin)
                # Reject mismatched cached code without revoking the caller's
                # otherwise independent launch grant during a revision change.
                adapter.reject.assert_not_called()
                self.assertEqual(adapter.handle.call_count, 2)
                adapter.control_hash = digest
                adapter.reject.reset_mock()
                with mock.patch.dict(module['native_worker'].__globals__, {
                        'native_module_bytes': mock.Mock(side_effect=OSError('synthetic-secret'))}):
                    with self.assertRaises(worker.WorkerError):
                        module['handle'](broker, TASK_ROOT, TASK_ROOT, ['kandev-worker-v6', 'probe'], stdin)
                self.assertEqual(adapter.reject.call_args.args[:2], (TASK_ROOT, os.getpid()))
                self.assertEqual(adapter.handle.call_count, 2)
        finally:
            left.close()
            right.close()

    def test_tcp_socket_is_not_a_native_broker_transport(self):
        module = runpy.run_path(str(ROOT / 'scripts/kandev-agent-docker-operations.py'))
        broker = types.SimpleNamespace(BrokerError=worker.WorkerError)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
            stdin = types.SimpleNamespace(stream=connection)
            with self.assertRaises(worker.WorkerError):
                module['handle'](broker, TASK_ROOT, TASK_ROOT, ['kandev-worker-v6', 'probe'], stdin)

    def test_non_socket_missing_stream_and_partial_module_upgrade_fail_with_fixed_error(self):
        module = runpy.run_path(str(ROOT / 'scripts/kandev-agent-docker-operations.py'))
        broker = types.SimpleNamespace(BrokerError=worker.WorkerError)
        with tempfile.TemporaryFile() as regular:
            for stdin in (None, types.SimpleNamespace(stream=io.BytesIO()), types.SimpleNamespace(stream=regular)):
                with self.subTest(stdin=type(stdin)), self.assertRaises(worker.WorkerError) as caught:
                    module['handle'](broker, TASK_ROOT, TASK_ROOT, ['kandev-worker-v6', 'probe'], stdin)
                self.assertEqual(str(caught.exception), 'native test worker admission failed; no automatic retry')


class AcceptedNativeBindingTests(OfflineCase):
    @contextmanager
    def fixture(self):
        directory = Path(tempfile.mkdtemp(prefix='worker-state-', dir=self.base))
        protected = directory / 'native-bindings'
        protected.mkdir(mode=0o700)
        anchor = {'pid': 10, 'start': 100, 'mnt': 'outer', 'pidns': 'pid', 'userns': 'outer-user',
                  'exe': types.SimpleNamespace(st_dev=9, st_ino=10)}
        peer = {**anchor, 'pid': 30, 'start': 300, 'mnt': 'inner', 'userns': 'inner-user'}
        binding = {'version': 2, 'owner': dict(OWNER), 'root': str(TASK_ROOT),
                   'anchor': worker.native_process_identity(anchor), 'control_sha256': 'a' * 64,
                   'incarnation_fixture': INCARNATION, 'generation_fixture': 1,
                   'policy_fixture': 'b' * 64, 'workspace_fixture': [1, 2]}
        record = {'version': 6, 'acceptance_id': EXECUTION, 'accepted': True,
                  'accepted_at': 1000, 'expires_at': 2000, 'binding': copy.deepcopy(binding)}
        path = protected / (hashlib.sha256(os.fsencode(str(TASK_ROOT))).hexdigest() + '.v6.json')
        def save(value):
            temporary = protected / 'staged'
            temporary.write_text(json.dumps(value))
            temporary.chmod(0o444)
            temporary.replace(path)
        save(record)
        owner_uid = [0]
        original_fstat = os.fstat
        def root_owned(fd):
            values = list(original_fstat(fd))
            values[4] = owner_uid[0]
            return os.stat_result(values)
        original_close = os.close
        def close(fd):
            if fd < 10000:
                return original_close(fd)
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(worker.os, 'fstat', side_effect=root_owned))
            stack.enter_context(mock.patch.object(worker.os, 'pidfd_open', return_value=10000))
            stack.enter_context(mock.patch.object(worker.os, 'close', side_effect=close))
            stack.enter_context(mock.patch.object(worker.time, 'time', return_value=1500))
            stack.enter_context(mock.patch.object(worker.select, 'select', return_value=([], [], [])))
            chain = stack.enter_context(mock.patch.object(worker, 'ancestry', return_value={10: anchor, 30: peer}))
            process = stack.enter_context(mock.patch.object(worker, 'process', return_value=anchor))
            snapshot = stack.enter_context(mock.patch.object(worker, 'native_binding_snapshot', return_value=binding))
            hidden = stack.enter_context(mock.patch.object(worker, 'native_state_hidden'))
            fixture = types.SimpleNamespace(record=record, binding=binding, save=save, path=path,
                owner_uid=owner_uid, chain=chain, process=process, snapshot=snapshot, hidden=hidden,
                directory=directory, peer=peer, anchor=anchor)
            yield worker.AcceptedNativeLaunches('fixture.db', directory, 'a' * 64), fixture

    def test_exact_acceptance_reuses_one_binding_and_checks_native_peer_each_use(self):
        with self.fixture() as (registry, fixture):
            first = registry.bind(TASK_ROOT, 30)
            self.assertEqual(first, EXECUTION)
            self.assertEqual(registry.bind(TASK_ROOT, 30), first)
            self.assertEqual(len(registry.entries), 1)
            self.assertEqual(registry.verify(first, TASK_ROOT, 30)['owner'], OWNER)
            self.assertEqual(fixture.hidden.call_count, 3)

    def test_foreign_peer_spoofed_identity_or_outer_namespace_is_denied_without_revoking_owner(self):
        with self.fixture() as (registry, fixture):
            for chain in ({30: fixture.peer}, {10: {**fixture.anchor, 'start': 101}, 30: fixture.peer},
                          {10: fixture.anchor, 30: fixture.anchor}):
                fixture.chain.return_value = chain
                with self.subTest(chain=chain), self.assertRaises(worker.WorkerError):
                    registry.bind(TASK_ROOT, 30)
                self.assertFalse(registry.revoked(fixture.record).exists())

    def test_incarnation_generation_policy_control_and_workspace_changes_before_first_bind_revoke(self):
        for field, value in [('incarnation_fixture', OTHER), ('generation_fixture', 2),
                             ('control_sha256', 'c' * 64), ('policy_fixture', 'c' * 64),
                             ('workspace_fixture', [1, 3])]:
            with self.subTest(field=field), self.fixture() as (registry, fixture):
                fixture.snapshot.return_value = {**fixture.binding, field: value}
                with self.assertRaises(worker.WorkerError):
                    registry.bind(TASK_ROOT, 30)
                self.assertTrue(registry.revoked(fixture.record).is_file())
                fixture.snapshot.return_value = fixture.binding
                fresh_cache = worker.AcceptedNativeLaunches('fixture.db', fixture.directory, 'a' * 64)
                with self.assertRaises(worker.WorkerError):
                    fresh_cache.bind(TASK_ROOT, 30)

    def test_missing_expired_changed_unknown_fields_and_unsafe_receipts_deny(self):
        with self.fixture() as (registry, fixture):
            for change in ({'accepted': False}, {'expires_at': 1499}, {'expires_at': 100000},
                           {'accepted_at': 1501}, {'extra': 'synthetic-secret'},
                           {'acceptance_id': '../synthetic-secret'}):
                fixture.save({**fixture.record, **change})
                with self.subTest(change=change), self.assertRaises(worker.WorkerError) as caught:
                    registry.bind(TASK_ROOT, 30)
                self.assertNotIn('synthetic-secret', str(caught.exception))
            fixture.save(fixture.record)
            fixture.owner_uid[0] = 1000
            with self.assertRaises(worker.WorkerError):
                registry.bind(TASK_ROOT, 30)
            fixture.owner_uid[0] = 0
            os.link(fixture.path, fixture.path.with_suffix('.hardlink'))
            with self.assertRaises(worker.WorkerError):
                registry.bind(TASK_ROOT, 30)
            fixture.path.unlink()
            fixture.path.symlink_to('missing')
            with self.assertRaises(worker.WorkerError):
                registry.bind(TASK_ROOT, 30)

    def test_observed_expiry_or_receipt_removal_cannot_be_undone_by_restore_or_cache_reload(self):
        for fault in ('expired', 'removed', 'malformed'):
            with self.subTest(fault=fault), self.fixture() as (registry, fixture):
                registry.bind(TASK_ROOT, 30)
                if fault == 'expired':
                    fixture.save({**fixture.record, 'expires_at': 1499})
                elif fault == 'removed':
                    fixture.path.unlink()
                else:
                    fixture.save({'invalid': 'synthetic-secret'})
                with self.assertRaises(worker.WorkerError):
                    registry.bind(TASK_ROOT, 30)
                fixture.save(fixture.record)
                fresh = worker.AcceptedNativeLaunches('fixture.db', fixture.directory, 'a' * 64)
                with self.assertRaises(worker.WorkerError):
                    fresh.bind(TASK_ROOT, 30)

    def test_exited_or_reused_socket_peer_cannot_write_a_revocation(self):
        with self.fixture() as (registry, fixture):
            registry.bind(TASK_ROOT, 30)
            with mock.patch.object(worker.select, 'select', return_value=([123], [], [])):
                with self.assertRaises(worker.WorkerError):
                    registry.revoke_owned(TASK_ROOT, 30, original_peer_fd=123)
            self.assertFalse(registry.revoked(fixture.record).exists())
        with self.fixture() as (registry, fixture):
            registry.bind(TASK_ROOT, 30)
            with mock.patch.object(worker.select, 'select', side_effect=[([], [], []), ([123], [], [])]):
                with self.assertRaises(worker.WorkerError):
                    registry.revoke_owned(TASK_ROOT, 30, original_peer_fd=123)
            self.assertFalse(registry.revoked(fixture.record).exists())

    def test_original_socket_peer_exit_rejects_before_any_binding(self):
        with self.fixture() as (registry, fixture), mock.patch.object(worker.select, 'select', return_value=([123], [], [])):
            with self.assertRaises(worker.WorkerError):
                registry.bind(TASK_ROOT, 30, original_peer_fd=123)
            self.assertFalse(registry.entries)

    def test_concurrent_first_use_installs_one_binding(self):
        with self.fixture() as (registry, fixture):
            results = []
            threads = [threading.Thread(target=lambda: results.append(registry.bind(TASK_ROOT, 30))) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(results, [EXECUTION] * 8)
            self.assertEqual(len(registry.entries), 1)

    def test_adapter_shares_original_runner_and_live_recovery_flag(self):
        original = types.SimpleNamespace(directory=self.base, policy_path='policy', recovered=False,
                                         runner=mock.Mock(return_value='original-runner'))
        with self.assertRaises(TypeError):
            worker.ExistingNativeService(original, 'fixture.db', 'a' * 64)
        with self.assertRaises(worker.WorkerError):
            worker.ExistingNativeService(original, 'fixture.db', 'a' * 64, protocol_generation=2)
        adapter = worker.ExistingNativeService(original, 'fixture.db', 'a' * 64, protocol_generation=6)
        self.assertEqual(adapter.runner(), 'original-runner')
        self.assertFalse(adapter.recovered)
        original.recovered = True
        self.assertTrue(adapter.recovered)
        original.runner.assert_called_once_with()


class RegisteredCompatibilityTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.lease={'root':str(TASK_ROOT),'guard_pid':20,'guard_start':7,'owner':dict(OWNER),'epoch':'original','pidfd':111}
        self.registry=types.SimpleNamespace(entries={OTHER:self.lease},lock=threading.RLock(),verify=mock.Mock(return_value=self.lease))
        self.chain={20:{'start':7,'mnt':'outer','userns':'outer'},30:{'start':8,'mnt':'task','userns':'task'}}
        self.adapter=worker.RegisteredLaunches(self.registry,'a'*64)

    @contextmanager
    def kernel(self):
        with mock.patch.object(worker,'ancestry',return_value=self.chain), \
             mock.patch.object(worker.select,'select',return_value=([],[],[])), \
             mock.patch.object(worker,'native_file_hash',return_value='a'*64),mock.patch.object(worker.os,'close') as close:
            yield close

    def test_existing_registration_is_delegated_without_minting_or_changing_it(self):
        before=copy.deepcopy(self.registry.entries)
        with self.kernel() as close:
            self.assertEqual(self.adapter.bind(TASK_ROOT,30,222),OTHER)
            self.assertIs(self.adapter.verify(OTHER,TASK_ROOT,30,222),self.lease)
            close.assert_not_called()
        self.assertEqual(self.registry.entries,before)
        self.assertEqual(self.registry.verify.call_args.args,(OTHER,TASK_ROOT,30))

    def test_missing_foreign_root_lineage_and_pid_reuse_deny(self):
        for change in ('missing','root','lineage','reuse','namespace'):
            with self.subTest(change=change):
                entries=copy.deepcopy(self.registry.entries);chain=copy.deepcopy(self.chain)
                if change=='missing':self.registry.entries={}
                elif change=='root':self.lease['root']='/foreign'
                elif change=='lineage':self.chain.pop(20)
                elif change=='reuse':self.chain[20]['start']=999
                else:self.chain[30]['mnt']='outer'
                with self.kernel(),self.assertRaises(worker.WorkerError):self.adapter.bind(TASK_ROOT,30,222)
                self.registry.entries=entries;self.lease=self.registry.entries[OTHER];self.chain=chain
        self.registry.verify.assert_not_called()

    def test_new_ambiguity_mid_operation_is_denied_before_original_verification(self):
        with self.kernel():
            self.assertEqual(self.adapter.bind(TASK_ROOT,30,222),OTHER)
            self.registry.entries[EXECUTION]=copy.deepcopy(self.lease)
            self.registry.verify.reset_mock()
            with self.assertRaises(worker.WorkerError):self.adapter.verify(OTHER,TASK_ROOT,30,222)
            self.registry.verify.assert_not_called()

    def test_original_epoch_revocation_or_metadata_denial_has_no_fallback(self):
        for message in ('epoch','revoked','incarnation','root inode'):
            self.registry.verify.side_effect=worker.WorkerError('original denial '+message)
            with self.kernel(),self.assertRaisesRegex(worker.WorkerError,'original denial'):
                self.adapter.bind(TASK_ROOT,30,222)

    def test_explicit_old_protocol_cannot_construct_registered_adapter(self):
        original=types.SimpleNamespace(directory=self.base,policy_path=self.base/'policy',launches=self.registry)
        for protocol in (4,5,True):
            with self.assertRaises(worker.WorkerError):worker.ExistingRegisteredService(original,'fixture','a'*64,protocol_generation=protocol)

    def test_expired_kernel_peer_and_changed_control_fail_closed(self):
        with self.kernel(),mock.patch.object(worker.select,'select',return_value=([222],[],[])),self.assertRaises(worker.WorkerError):
            self.adapter.bind(TASK_ROOT,30,222)
        with self.kernel(),mock.patch.object(worker,'native_file_hash',return_value='b'*64),self.assertRaises(worker.WorkerError):
            self.adapter.bind(TASK_ROOT,30,222)
        self.registry.verify.assert_not_called()


class LaunchTests(OfflineCase):
    @contextmanager
    def launch_fixture(self):
        root = self.base / 'source'
        root.mkdir(exist_ok=True)
        script = types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o755,
                                       st_dev=9, st_ino=10)
        shell = types.SimpleNamespace(st_dev=9, st_ino=11)
        python = types.SimpleNamespace(st_dev=9, st_ino=12)
        helper = types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o755,
                                       st_dev=9, st_ino=13)
        script_descriptor = types.SimpleNamespace(st_dev=9, st_ino=10)
        common = {'mnt': 'mnt:[fixture]', 'pidns': 'pid:[fixture]',
                  'userns': 'user:[fixture]'}
        records = {
            99: {**common, 'pid': 99, 'ppid': 0, 'start': 99,
                 'cwd': str(root), 'argv': [], 'exe': shell},
            20: {**common, 'pid': 20, 'ppid': 10, 'start': 200,
                 'cwd': str(root), 'argv': [b'/usr/bin/python3', os.fsencode(worker.__file__)],
                 'exe': python},
            10: {**common, 'pid': 10, 'ppid': 99, 'start': 100,
                 'cwd': str(root), 'argv': [b'/usr/bin/bash', os.fsencode(worker.GUARD)],
                 'exe': shell},
        }
        dead = set()
        original_stat = os.stat
        cwd_identity = [root.stat()]

        def fixture_stat(path, *args, **kwargs):
            spelling = os.fsdecode(path) if isinstance(path, (str, bytes, os.PathLike)) else ''
            if spelling == worker.GUARD:
                return script
            if spelling == '/proc/10/fd/255':
                return script_descriptor
            if spelling == '/proc/10/cwd':
                return cwd_identity[0]
            if spelling == '/usr/bin/bash':
                return shell
            if spelling == '/usr/bin/python3':
                return python
            if spelling == worker.__file__:
                return helper
            return original_stat(path, *args, **kwargs)

        with ExitStack() as stack:
            processes = stack.enter_context(mock.patch.object(
                worker, 'process', side_effect=lambda pid: dict(records[pid])))
            chain = stack.enter_context(mock.patch.object(
                worker, 'ancestry', side_effect=lambda pid: {10: dict(records[10]), 99: dict(records[99])}))
            metadata = stack.enter_context(mock.patch.object(worker, 'metadata', return_value=dict(OWNER)))
            stack.enter_context(mock.patch.object(worker.os, 'getuid', return_value=1000))
            stack.enter_context(mock.patch.object(worker.os, 'getpid', return_value=99))
            descriptors = stack.enter_context(mock.patch.object(
                worker.os, 'pidfd_open', side_effect=iter(range(101, 121))))
            closed = stack.enter_context(mock.patch.object(worker.os, 'close'))
            stack.enter_context(mock.patch.object(worker.os, 'stat', side_effect=fixture_stat))
            stack.enter_context(mock.patch.object(worker.select, 'select',
                side_effect=lambda reads, _writes, _errors, _timeout:
                ([fd for fd in reads if fd in dead], [], [])))
            fixture = types.SimpleNamespace(root=root, records=records, dead=dead,
                                            process=processes, chain=chain, metadata=metadata,
                                            descriptors=descriptors, closed=closed,
                                            script=script, script_descriptor=script_descriptor,
                                            helper=helper, cwd_identity=cwd_identity)
            yield worker.Launches(self.base / 'unused.db'), fixture

    def register(self, launches, fixture):
        return launches.register({'root': str(fixture.root), **HINTS}, (20, 1000, 1000))

    def test_registered_service_composes_real_registrar_probe_and_selected_manifest(self):
        with self.launch_fixture() as (launches, fixture):
            identifier = self.register(launches, fixture)
            before = copy.deepcopy(launches.entries)
            fixture.records[30] = {'start': 300, 'mnt': 'task-mnt', 'userns': 'task-user'}
            fixture.chain.side_effect = lambda pid: {key: dict(fixture.records[key]) for key in (10, 30, 99)}
            (fixture.root / 'selected.txt').write_text('fictitious selected input')
            docker = mock.Mock()
            original = types.SimpleNamespace(directory=self.base / 'state', policy_path=self.base / 'policy',
                                             launches=launches, recovered=True, docker=docker)
            service = worker.ExistingRegisteredService(original, 'unused.db', 'a' * 64, protocol_generation=6)
            with mock.patch.object(worker, 'native_file_hash', return_value='a' * 64), \
                 mock.patch.object(worker, 'load_policy', return_value={'runner_image': 'sha256:' + 'a' * 64}), \
                 mock.patch.object(worker, 'load_selected_policy', return_value='a' * 64), \
                 mock.patch.object(worker, 'runner_preflight', return_value={'runner_available': True}), \
                 mock.patch.object(worker, 'AcceptedNativeLaunches', side_effect=AssertionError('no finite fallback')):
                probe = json.loads(service.handle(fixture.root, fixture.root, ['probe'], 30, 222)['stdout'])
                self.assertTrue(probe['caller_authenticated']); self.assertTrue(probe['launch_bound'])
                self.assertTrue(probe['ready']); self.assertTrue(probe['selected_source_activated'])
                self.assertEqual(probe['protocol_generation'], 6)
                result = service.handle(fixture.root, fixture.root,
                    ['manifest', '--include', 'selected.txt', '--', 'mvn', 'test'], 30, 222)
                document = json.loads(result['stdout'])
                self.assertEqual(document['version'], 2)
                self.assertEqual(document['metadata_scope'], 'selected-closure-v2')
                self.assertEqual(document['owner'], OWNER)
                self.assertEqual({entry['path'] for entry in document['files']}, {'selected.txt'})
                self.assertEqual(launches.entries, before)
                self.assertEqual(set(launches.entries), {identifier})
                fixture.metadata.return_value = {**OWNER, 'incarnation': OTHER}
                with self.assertRaises(worker.WorkerError):
                    service.handle(fixture.root, fixture.root, ['probe'], 30, 222)
                self.assertEqual(launches.entries, before)
            docker.assert_not_called(); docker.command.assert_not_called()
            self.assertFalse(original.directory.exists())
            self.assertNotIn(mock.call(before[identifier]['pidfd']), fixture.closed.call_args_list)

    def test_backend_workspace_matches_real_guard_cwd_and_rejects_aliases(self):
        with self.launch_fixture() as (launches, fixture):
            fixture.metadata.return_value = {**OWNER, 'execution_workspace_path': str(fixture.root)}
            lease_id = self.register(launches, fixture)
            self.assertEqual(launches.verify(lease_id, fixture.root, 30)['owner'], fixture.metadata.return_value)
        with self.launch_fixture() as (launches, fixture):
            alias = fixture.root / 'alias'
            alias.symlink_to('.')
            fixture.metadata.return_value = {**OWNER, 'execution_workspace_path': str(alias)}
            with self.assertRaises(worker.WorkerError):
                self.register(launches, fixture)
            self.assertFalse(launches.entries)

    def test_backend_workspace_symlink_loop_has_only_a_fixed_public_error(self):
        with self.launch_fixture() as (launches, fixture):
            alias = fixture.root / 'synthetic-private-path'
            alias.symlink_to('synthetic-private-path')
            fixture.metadata.return_value = {**OWNER, 'execution_workspace_path': str(alias)}
            with self.assertRaises(worker.WorkerError) as caught:
                self.register(launches, fixture)
            self.assertNotIn('synthetic-private-path', str(caught.exception))
            self.assertFalse(launches.entries)

    def test_backend_workspace_replacement_during_registration_is_rejected(self):
        with self.launch_fixture() as (launches, fixture):
            child = fixture.root / 'checkout'
            child.mkdir()
            fixture.records[10]['cwd'] = str(child)
            fixture.cwd_identity[0] = child.stat()
            def replace(*_args, **_kwargs):
                child.rename(fixture.root / 'retired-checkout')
                child.mkdir()
                return {**OWNER, 'execution_workspace_path': str(child)}
            fixture.metadata.side_effect = replace
            with self.assertRaises(worker.WorkerError):
                self.register(launches, fixture)
            self.assertFalse(launches.entries)

    def test_backend_workspace_replacement_revokes_the_pinned_launch(self):
        with self.launch_fixture() as (launches, fixture):
            child = fixture.root / 'checkout'
            child.mkdir()
            fixture.records[10]['cwd'] = str(child)
            fixture.cwd_identity[0] = child.stat()
            fixture.metadata.return_value = {**OWNER, 'execution_workspace_path': str(child)}
            lease_id = self.register(launches, fixture)
            launches.verify(lease_id, fixture.root, 30)
            child.rename(fixture.root / 'retired-checkout')
            child.mkdir()
            with self.assertRaises(worker.WorkerError):
                launches.verify(lease_id, fixture.root, 30)

    def test_task_root_replacement_during_registration_is_rejected(self):
        with self.launch_fixture() as (launches, fixture):
            def replace(*_args, **_kwargs):
                fixture.root.rename(self.base / 'retired-root')
                fixture.root.mkdir()
                return dict(OWNER)
            fixture.metadata.side_effect = replace
            with self.assertRaises(worker.WorkerError):
                self.register(launches, fixture)
            self.assertFalse(launches.entries)

    def test_trusted_registration_pins_guard_and_checks_actual_process_evidence(self):
        with self.launch_fixture() as (launches, fixture):
            lease_id = self.register(launches, fixture)
            lease = launches.verify(lease_id, fixture.root, 30)
            self.assertEqual(lease['owner'], OWNER)
            self.assertEqual(lease['guard_start'], 100)
            self.assertEqual(lease['pidfd'], 102)
            fixture.closed.assert_called_once_with(101)
            self.assertTrue(fixture.metadata.call_args_list[0].kwargs['registering'])

    def test_nested_or_foreign_namespace_cannot_register_even_with_same_uid(self):
        for namespace in ('mnt', 'pidns', 'userns'):
            with self.subTest(namespace=namespace), self.launch_fixture() as (launches, fixture):
                fixture.records[20][namespace] = 'foreign'
                with self.assertRaises(worker.WorkerError):
                    self.register(launches, fixture)
                self.assertFalse(launches.entries)
                fixture.closed.assert_called_once_with(101)

    def test_wrong_uid_and_unknown_registration_fields_are_rejected(self):
        with self.launch_fixture() as (launches, fixture):
            for request, peer in (({'root': str(fixture.root), **HINTS}, (20, 2000, 2000)),
                                  ({'root': str(fixture.root), 'secret-sentinel': 'not-logged'}, (20, 1000, 1000))):
                with self.subTest(peer=peer), self.assertRaises(worker.WorkerError) as caught:
                    launches.register(request, peer)
                self.assertNotIn('secret-sentinel', str(caught.exception))
            fixture.descriptors.assert_not_called()

    def test_spoofed_guard_argv_or_executable_is_rejected(self):
        with self.launch_fixture() as (launches, fixture):
            fixture.records[10]['argv'] = [b'/usr/bin/bash', b'fake-guard']
            with self.assertRaises(worker.WorkerError):
                self.register(launches, fixture)
            self.assertFalse(launches.entries)

    def test_untrusted_helper_or_guard_file_and_wrong_open_script_are_rejected(self):
        for invalid in ('helper-owner', 'guard-writable', 'script-inode', 'helper-executable'):
            with self.subTest(invalid=invalid), self.launch_fixture() as (launches, fixture):
                if invalid == 'helper-owner':
                    fixture.helper.st_uid = 1000
                elif invalid == 'guard-writable':
                    fixture.script.st_mode |= 0o020
                elif invalid == 'script-inode':
                    fixture.script_descriptor.st_ino += 1
                else:
                    fixture.records[20]['exe'] = types.SimpleNamespace(st_dev=9, st_ino=999)
                with self.assertRaises(worker.WorkerError):
                    self.register(launches, fixture)
                self.assertFalse(launches.entries)
        with self.launch_fixture() as (launches, fixture):
            fixture.records[10]['exe'] = types.SimpleNamespace(st_dev=9, st_ino=999)
            with self.assertRaises(worker.WorkerError):
                self.register(launches, fixture)
            self.assertFalse(launches.entries)

    def test_pid_reuse_or_exit_during_registration_closes_both_descriptors(self):
        for changed_pid in (10, 20):
            with self.subTest(changed_pid=changed_pid), self.launch_fixture() as (launches, fixture):
                calls = {}

                def reused(pid):
                    calls[pid] = calls.get(pid, 0) + 1
                    result = dict(fixture.records[pid])
                    if pid == changed_pid and calls[pid] > 1:
                        result['start'] += 1
                    return result

                fixture.process.side_effect = reused
                with self.assertRaises(worker.WorkerError):
                    self.register(launches, fixture)
                self.assertFalse(launches.entries)
                self.assertEqual({call.args[0] for call in fixture.closed.call_args_list}, {101, 102})

    def test_foreign_lease_root_process_and_new_broker_epoch_are_rejected(self):
        with self.launch_fixture() as (launches, fixture):
            lease_id = self.register(launches, fixture)
            for lease, root in ((OTHER, fixture.root), (lease_id, fixture.root / 'foreign')):
                with self.subTest(lease=lease), self.assertRaises(worker.WorkerError):
                    launches.verify(lease, root, 30)
            fixture.chain.return_value = {}
            fixture.chain.side_effect = None
            with self.assertRaises(worker.WorkerError):
                launches.verify(lease_id, fixture.root, 30)
            launches.epoch = 'new-broker'
            with self.assertRaises(worker.WorkerError):
                launches.verify(lease_id, fixture.root, 30)

    def test_revocation_pid_reuse_incarnation_and_root_replacement_are_rejected(self):
        with self.launch_fixture() as (launches, fixture):
            lease_id = self.register(launches, fixture)
            fixture.dead.add(102)
            with self.assertRaises(worker.WorkerError):
                launches.verify(lease_id, fixture.root, 30)
            fixture.dead.clear()
            fixture.records[10]['start'] += 1
            with self.assertRaises(worker.WorkerError):
                launches.verify(lease_id, fixture.root, 30)
            fixture.records[10]['start'] -= 1
            for field in ('task_id', 'workspace_id', 'session_id', 'incarnation',
                          'environment_id', 'execution_id', 'ownership_generation'):
                fixture.metadata.return_value = {**OWNER, field: 2 if field == 'ownership_generation' else OTHER}
                with self.subTest(field=field), self.assertRaises(worker.WorkerError):
                    launches.verify(lease_id, fixture.root, 30)
            fixture.metadata.return_value = dict(OWNER)
            fixture.root.rename(self.base / 'old-source')
            fixture.root.mkdir()
            with self.assertRaises(worker.WorkerError):
                launches.verify(lease_id, fixture.root, 30)

    def test_dead_leases_are_collected_and_full_registry_rejects_without_fd_leak(self):
        with self.launch_fixture() as (launches, fixture), mock.patch.object(worker, 'MAX_LEASES', 1):
            lease_id = self.register(launches, fixture)
            with self.assertRaises(worker.WorkerError):
                self.register(launches, fixture)
            self.assertEqual(set(launches.entries), {lease_id})
            self.assertIn(mock.call(104), fixture.closed.call_args_list)
            fixture.dead.add(102)
            launches.collect()
            self.assertFalse(launches.entries)
            self.assertIn(mock.call(102), fixture.closed.call_args_list)

    def test_ancestry_cycles_are_rejected_without_live_proc_reads(self):
        process = {'pid': 1, 'ppid': 1}
        with mock.patch.object(worker, 'process', return_value=process):
            self.assertEqual(worker.ancestry(1), {1: process})
        with mock.patch.object(worker, 'process', side_effect=lambda pid: {'pid': pid, 'ppid': 3 - pid}):
            with self.assertRaises(worker.WorkerError):
                worker.ancestry(1)

    def test_ancestry_stops_at_the_verified_backend_without_inspecting_foreign_init(self):
        binary = types.SimpleNamespace(st_uid=0, st_mode=0o100755, st_dev=9, st_ino=67)
        records = {10: {'pid': 10, 'ppid': 267, 'argv': []},
                   267: {'pid': 267, 'ppid': 67, 'argv': []},
                   67: {'pid': 67, 'ppid': 1, 'argv': [b'kandev', b'__backend'], 'exe': binary}}
        with mock.patch.object(worker, 'process', side_effect=lambda pid: records[pid]) as read, \
             mock.patch.object(Path, 'stat', return_value=binary):
            self.assertEqual(set(worker.ancestry(10)), {10, 267, 67})
            self.assertNotIn(mock.call(1), read.call_args_list)

    def test_backend_marker_wrong_inode_or_untrusted_file_cannot_truncate_ancestry(self):
        for fault in ('inode', 'uid', 'writable', 'marker'):
            with self.subTest(fault=fault):
                trusted = types.SimpleNamespace(st_uid=999 if fault == 'uid' else 0,
                    st_mode=0o100775 if fault == 'writable' else 0o100755, st_dev=9, st_ino=67)
                executable = types.SimpleNamespace(st_dev=9, st_ino=68 if fault == 'inode' else 67)
                backend = {'pid': 67, 'ppid': 1, 'exe': executable,
                           'argv': [b'kandev', b'wrong'] if fault == 'marker' else [b'kandev', b'__backend']}
                def read(pid):
                    if pid == 67:
                        return backend
                    raise worker.WorkerError('unreadable foreign init fixture')
                with mock.patch.object(worker, 'process', side_effect=read) as reader, \
                     mock.patch.object(Path, 'stat', return_value=trusted):
                    with self.assertRaises(worker.WorkerError):
                        worker.ancestry(67)
                    self.assertIn(mock.call(1), reader.call_args_list)


class SourceSealTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.source = self.base / 'source'
        self.source.mkdir()
        self.archive = self.base / 'sealed.tar'

    def test_dirty_and_untracked_bytes_internal_links_and_modes_are_sealed(self):
        (self.source / '.git').write_text('gitdir: /foreign-unopened/metadata\n')
        (self.source / 'untracked.java').write_bytes(b'untracked deliverable\x00binary')
        (self.source / 'nested').mkdir()
        (self.source / 'nested/link').symlink_to('../untracked.java')
        os.chmod(self.source / 'untracked.java', 0o4755)
        receipt = worker.seal_source(self.source, self.archive)
        self.assertEqual(receipt['sha256'], hashlib.sha256(self.archive.read_bytes()).hexdigest())
        self.assertEqual(receipt['bytes'], self.archive.stat().st_size)
        self.assertEqual(receipt['files'], 4)
        with tarfile.open(self.archive) as archive:
            self.assertEqual(archive.extractfile('untracked.java').read(), b'untracked deliverable\x00binary')
            self.assertEqual(archive.getmember('untracked.java').mode, 0o755)
            self.assertEqual(archive.getmember('nested/link').linkname, '../untracked.java')

    def test_source_hash_is_stable_across_directory_creation_order(self):
        other = self.base / 'same-source'
        other.mkdir()
        for root, order in ((self.source, ('z', 'a')), (other, ('a', 'z'))):
            for name in order:
                (root / name).mkdir()
                (root / name / 'file').write_bytes(name.encode())
        first = worker.seal_source(self.source, self.archive)
        second = worker.seal_source(other, self.base / 'same.tar')
        self.assertEqual(first['sha256'], second['sha256'])

    def test_foreign_and_absolute_symlinks_are_rejected_without_following_them(self):
        for target in ('../foreign', '/foreign-private-fixture'):
            with self.subTest(target=target):
                link = self.source / 'link'
                link.symlink_to(target)
                try:
                    with self.assertRaises(worker.WorkerError):
                        worker.seal_source(self.source, self.archive)
                    self.assertFalse(self.archive.exists())
                finally:
                    link.unlink()

    def test_hard_links_and_special_files_are_rejected(self):
        outside = self.base / 'own-fixture-file'
        outside.write_bytes(b'not imported through hardlink')
        os.link(outside, self.source / 'link')
        with self.assertRaises(worker.WorkerError):
            worker.seal_source(self.source, self.archive)
        self.assertFalse(self.archive.exists())
        (self.source / 'link').unlink()
        os.mkfifo(self.source / 'fifo')
        with self.assertRaises(worker.WorkerError):
            worker.seal_source(self.source, self.archive)
        self.assertFalse(self.archive.exists())

    def test_existing_or_symlink_destination_is_never_overwritten(self):
        self.archive.write_bytes(b'preserve existing')
        with self.assertRaises(OSError):
            worker.seal_source(self.source, self.archive)
        self.assertEqual(self.archive.read_bytes(), b'preserve existing')
        self.archive.unlink()
        target = self.base / 'preserved'
        target.write_bytes(b'preserve target')
        self.archive.symlink_to(target)
        with self.assertRaises(OSError):
            worker.seal_source(self.source, self.archive)
        self.assertTrue(self.archive.is_symlink())
        self.assertEqual(target.read_bytes(), b'preserve target')

    def test_content_count_and_tar_wire_limits_remove_partial_files(self):
        (self.source / 'a').write_bytes(b'four')
        for name, limit in (('MAX_SOURCE', 3), ('MAX_FILES', 0), ('MAX_ARCHIVE', 1024)):
            with self.subTest(limit=name), mock.patch.object(worker, name, limit):
                with self.assertRaises(worker.WorkerError):
                    worker.seal_source(self.source, self.archive)
                self.assertFalse(self.archive.exists())

    def test_oversized_path_and_deep_tree_are_rejected_and_cleaned(self):
        descriptor = os.open(self.source, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for _ in range(65):
                os.mkdir('d', dir_fd=descriptor)
                child = os.open('d', os.O_RDONLY | os.O_DIRECTORY, dir_fd=descriptor)
                os.close(descriptor)
                descriptor = child
        finally:
            os.close(descriptor)
        with self.assertRaises(worker.WorkerError):
            worker.seal_source(self.source, self.archive)
        self.assertFalse(self.archive.exists())

    def test_file_changed_during_copy_is_rejected(self):
        path = self.source / 'file'
        path.write_bytes(b'original')
        addfile = worker.tarfile.TarFile.addfile

        def raced(archive, record, stream=None):
            result = addfile(archive, record, stream)
            if record.name == 'file':
                path.write_bytes(b'changed candidate with a different length')
            return result

        with mock.patch.object(worker.tarfile.TarFile, 'addfile', new=raced):
            with self.assertRaises(worker.WorkerError):
                worker.seal_source(self.source, self.archive)
        self.assertFalse(self.archive.exists())

    def test_added_file_after_copy_and_root_inode_replacement_are_rejected(self):
        (self.source / 'file').write_bytes(b'original')
        fwalk = worker.os.fwalk
        calls = 0

        def added(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                (self.source / 'late').write_bytes(b'changed candidate')
            yield from fwalk(*args, **kwargs)

        with mock.patch.object(worker.os, 'fwalk', side_effect=added):
            with self.assertRaises(worker.WorkerError):
                worker.seal_source(self.source, self.archive)
        self.assertFalse(self.archive.exists())

        calls = 0

        def replaced(*args, **kwargs):
            nonlocal calls
            calls += 1
            yield from fwalk(*args, **kwargs)
            if calls == 1:
                self.source.rename(self.base / 'old-source')
                self.source.mkdir()

        with mock.patch.object(worker.os, 'fwalk', side_effect=replaced):
            with self.assertRaises(worker.WorkerError):
                worker.seal_source(self.source, self.archive)
        self.assertFalse(self.archive.exists())


class LedgerTests(OfflineCase):
    def test_private_record_reads_are_bounded_and_never_follow_links(self):
        path = self.base / 'record.json'
        path.write_text('{"state":"synthetic"}')
        self.assertEqual(worker.read_record(path, 64), {'state': 'synthetic'})
        with self.assertRaises(worker.WorkerError):
            worker.read_record(path, 4)
        link = self.base / 'link.json'
        link.symlink_to(path)
        with self.assertRaises(OSError):
            worker.read_record(link)
        info = types.SimpleNamespace(st_mode=stat.S_IFIFO | 0o600, st_size=0)
        with mock.patch.object(worker.os, 'fstat', return_value=info), \
             self.assertRaises(worker.WorkerError):
            worker.read_record(path)

    def test_private_record_growth_after_stat_is_still_bounded(self):
        path = self.base / 'record.json'
        path.write_text('{"sensitive-fixture":"' + 'x' * 128 + '"}')
        info = types.SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_size=1)
        with mock.patch.object(worker.os, 'fstat', return_value=info), \
             self.assertRaises(worker.WorkerError) as caught:
            worker.read_record(path, 32)
        self.assertNotIn('sensitive-fixture', str(caught.exception))

    def test_nonregular_record_cannot_block_the_supervisor_open(self):
        path = self.base / 'record-fifo'
        os.mkfifo(path)
        original = os.open
        def nonblocking_open(target, flags, *args, **kwargs):
            self.assertTrue(flags & os.O_NONBLOCK,
                            'private record open must reject blocking FIFO custody')
            return original(target, flags, *args, **kwargs)
        with mock.patch.object(worker.os, 'open', side_effect=nonblocking_open), \
             self.assertRaises(worker.WorkerError):
            worker.read_record(path)

    def test_atomic_ledger_round_trip_and_stable_instance(self):
        ledger = worker.Ledger(self.base / 'ledger')
        job = {'id': TASK, 'instance': ledger.instance, 'owner': OWNER, 'state': 'PREPARED'}
        ledger.save(job)
        self.assertEqual(list(ledger.jobs()), [job])
        reopened = worker.Ledger(self.base / 'ledger')
        self.assertEqual(reopened.instance, ledger.instance)
        self.assertEqual(list(reopened.jobs()), [job])
        self.assertEqual((self.base / 'ledger' / (TASK + '.json')).stat().st_mode & 0o777, 0o600)

    def test_foreign_or_mismatched_ledger_records_fail_closed(self):
        for kind in ('foreign-instance', 'mismatched-filename', 'symlink'):
            with self.subTest(kind=kind):
                directory = self.base / kind
                ledger = worker.Ledger(directory)
                record = {'id': TASK, 'instance': ledger.instance}
                path = directory / (TASK + '.json')
                if kind == 'foreign-instance':
                    record['instance'] = 'foreign-instance'
                    path.write_text(json.dumps(record))
                elif kind == 'mismatched-filename':
                    record['id'] = OTHER
                    path.write_text(json.dumps(record))
                else:
                    target = self.base / 'own-fixture.json'
                    target.write_text(json.dumps(record))
                    path.symlink_to(target)
                with self.assertRaises(worker.WorkerError):
                    list(ledger.jobs())

    def test_invalid_job_path_and_failed_atomic_write_preserve_existing_state(self):
        ledger = worker.Ledger(self.base / 'ledger')
        with self.assertRaises(worker.WorkerError):
            ledger.save({'id': '../foreign', 'instance': ledger.instance})
        with self.assertRaises(worker.WorkerError):
            ledger.save({'id': TASK, 'instance': 'foreign-supervisor'})
        path = self.base / 'record.json'
        worker.atomic_json(path, {'state': 'before'})
        with self.assertRaises(TypeError):
            worker.atomic_json(path, {'not-json': object()})
        self.assertEqual(json.loads(path.read_text()), {'state': 'before'})
        self.assertFalse(list(self.base.glob('.*')))

    def test_json_duplicate_fields_are_rejected_without_secret_echo(self):
        with self.assertRaises(worker.WorkerError) as caught:
            worker.decode('{"id":"sensitive-fixture","id":"other"}')
        self.assertNotIn('sensitive-fixture', str(caught.exception))


class PolicyTests(OfflineCase):
    def load(self, changes=None, mode=stat.S_IFREG | 0o444, uid=0):
        policy = {'version': 1, 'enabled': True,
                  'runner_image': 'sha256:' + 'a' * 64, 'network': 'none'}
        policy.update(changes or {})
        path = self.base / 'policy.json'
        path.write_text(json.dumps(policy))
        info = types.SimpleNamespace(st_mode=mode, st_uid=uid, st_size=path.stat().st_size)
        with mock.patch.object(worker.os, 'fstat', return_value=info):
            return worker.load_policy(path)

    def test_reviewed_offline_policy_uses_bounded_defaults(self):
        policy = self.load()
        self.assertEqual(policy['network'], 'none')
        self.assertLessEqual(policy['max_workers'], 2)
        self.assertLessEqual(policy['timeout_seconds'], 3600)
        self.assertLessEqual(policy['retention_seconds'], 7 * 86400)

    def test_disabled_networked_unpinned_or_unknown_policy_fails_closed(self):
        for changes in ({'enabled': False}, {'enabled': 1}, {'version': True},
                        {'network': 'bridge'}, {'runner_image': 'image:latest'},
                        {'runner_image': None}, {'unexpected': 'sensitive-fixture'}):
            with self.subTest(changes=changes):
                with self.assertRaises(worker.WorkerError) as caught:
                    self.load(changes)
                self.assertNotIn('sensitive-fixture', str(caught.exception))

    def test_root_custody_and_limits_are_enforced(self):
        for mode, uid in ((stat.S_IFREG | 0o666, 0), (stat.S_IFREG | 0o444, 1000),
                          (stat.S_IFIFO | 0o444, 0)):
            with self.subTest(mode=mode, uid=uid), self.assertRaises(worker.WorkerError):
                self.load(mode=mode, uid=uid)
        for changes in ({'max_workers': 3}, {'max_workers': True}, {'timeout_seconds': 0},
                        {'timeout_seconds': 3601}, {'retention_seconds': 1},
                        {'artifact_fetch_enabled': 'true'}):
            with self.subTest(changes=changes), self.assertRaises(worker.WorkerError):
                self.load(changes)

    def test_acquisition_requires_exact_canonical_operator_reviewed_image_pins(self):
        approved = {'docker.io/library/mysql:8.0.41': 'sha256:' + 'b' * 64}
        policy = self.load({'artifact_fetch_enabled': True, 'approved_images': approved})
        self.assertEqual(policy['approved_images'], approved)
        for changes in ({'artifact_fetch_enabled': True},
                        {'artifact_fetch_enabled': True, 'approved_images': {}},
                        {'approved_images': []}, {'approved_images': None},
                        {'approved_images': {'mysql:8.0.41': 'sha256:' + 'b' * 64}},
                        {'approved_images': {'docker.io/library/mysql:latest': 'sha256:' + 'b' * 64}},
                        {'approved_images': {'docker.io/library/mysql:stable': 'sha256:' + 'b' * 64}},
                        {'approved_images': {'docker.io/private/source:1': 'sha256:' + 'b' * 64}},
                        {'approved_images': {'docker.io/library/mysql:8.0.41': None}},
                        {'approved_images': {'docker.io/library/mysql:8.0.41': 'mutable-tag'}},
                        {'approved_images': {'docker.io/library/mysql@sha256:' + 'b' * 64:
                                             'sha256:' + 'c' * 64}}):
            with self.subTest(changes=changes), self.assertRaises(worker.WorkerError):
                self.load(changes)

    def test_policy_symlink_or_duplicate_fields_are_rejected(self):
        target = self.base / 'policy.json'
        target.write_text('{"version":1,"version":1}')
        info = types.SimpleNamespace(st_mode=stat.S_IFREG | 0o444,
                                     st_uid=0, st_size=target.stat().st_size)
        with mock.patch.object(worker.os, 'fstat', return_value=info), self.assertRaises(worker.WorkerError):
            worker.load_policy(target)
        link = self.base / 'policy-link'
        link.symlink_to(target)
        with self.assertRaises(OSError):
            worker.load_policy(link)


class RunnerProofTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.docker = mock.Mock()
        policy = {'runner_image': 'sha256:' + 'a' * 64, 'network': 'none',
                  'max_workers': 2, 'timeout_seconds': 60, 'retention_seconds': 60,
                  'approved_images': {'docker.io/library/mysql:8.0.41': 'sha256:' + 'b' * 64}}
        self.runner = worker.Runner(self.base / 'ledger', policy, self.docker)
        self.job = self.runner.reserve(OWNER)
        self.identifier = 'b' * 64
        self.job['containers']['vm'] = {'name': 'private-worker', 'id': self.identifier}
        self.job['volumes']['work'] = {'name': 'private-work', 'created_at': 'fixture-created'}
        self.info = {
            'Id': self.identifier, 'Image': self.job['image'], 'AppArmorProfile': 'docker-default',
            'Config': {'User': '1000:1000', 'Labels': worker.resource_labels(self.job, 'vm')},
            'HostConfig': {
                'NetworkMode': 'none', 'ReadonlyRootfs': True, 'Privileged': False,
                'CapDrop': ['ALL'], 'CapAdd': None, 'SecurityOpt': ['no-new-privileges'],
                'Memory': 4 * 1024**3, 'MemorySwap': 4 * 1024**3,
                'NanoCpus': 2 * 10**9, 'PidsLimit': 128, 'LogConfig': {'Type': 'none'},
                'Binds': None, 'PortBindings': None, 'PublishAllPorts': False,
                'PidMode': '', 'IpcMode': 'private', 'CgroupnsMode': 'private',
                'Devices': [{'PathOnHost': '/dev/kvm', 'PathInContainer': '/dev/kvm',
                             'CgroupPermissions': 'rw'}],
                'DeviceRequests': None, 'DeviceCgroupRules': None,
            },
            'Mounts': [{'Type': 'volume', 'Name': 'private-work', 'Destination': '/work', 'RW': True}],
        }
        self.docker.inspect.side_effect = lambda _kind, _name: self.info
        self.docker.command.return_value = self.identifier + '\n'

    def test_missing_or_wrong_runner_fails_before_reservation_source_or_resources(self):
        for code,output in ((1,b''),(0,b'sha256:'+b'b'*64)):
            self.docker.exchange.return_value=(code,output,b'not reflected')
            with mock.patch.object(self.runner,'reserve') as reserve,mock.patch.object(worker,'seal_source') as seal, \
                 self.assertRaisesRegex(worker.WorkerError,'runner image is unavailable'):
                self.runner.run(OWNER,self.base/'unopened',self.base,['true'],mock.Mock())
            reserve.assert_not_called();seal.assert_not_called()
            self.assertEqual(self.docker.exchange.call_args.args[0][:2],['image','inspect'])

    def test_exact_runner_preflight_is_read_only(self):
        self.docker.exchange.return_value=(0,self.runner.policy['runner_image'].encode()+b'\n',b'')
        self.assertEqual(worker.Runner.preflight(self.runner),{'runner_available':True,'runner_image':self.runner.policy['runner_image']})
        self.docker.command.assert_not_called()

    def test_confined_own_worker_configuration_is_accepted(self):
        receipt = self.runner.prove(self.job, self.identifier)
        self.assertEqual(receipt['network'], 'none')
        self.assertEqual(receipt['published_ports'], 0)
        self.assertFalse(receipt['host_socket'])
        self.assertEqual(receipt['devices'], ['/dev/kvm'])

    def artifact_info(self):
        self.job['containers']['artifacts'] = {'name': 'private-artifacts', 'id': self.identifier}
        self.info['Config']['Labels'] = worker.resource_labels(self.job, 'artifacts')
        host = self.info['HostConfig']
        host.update(NetworkMode='bridge', Memory=3 * 1024**3, MemorySwap=3 * 1024**3,
                    NanoCpus=10**9, PidsLimit=64, Devices=[],
                    SecurityOpt=['no-new-privileges', 'apparmor=docker-default'],
                    Ulimits=[{'Name': 'fsize', 'Hard': 4294967296, 'Soft': 4294967296}],
                    Tmpfs={'/scratch': 'rw,nosuid,nodev,size=2147483648',
                           '/tmp': 'rw,nosuid,nodev,size=33554432'},
                    Mounts=[{'Type': 'volume', 'Source': 'private-assets', 'Target': '/out',
                             'VolumeOptions': {'NoCopy': True}}])
        self.info['Mounts'] = [{'Type': 'volume', 'Name': 'private-assets',
                                'Destination': '/out', 'RW': True}]

    def test_trusted_artifact_helper_configuration_is_proven_before_start(self):
        self.artifact_info()
        self.runner.prove_artifacts(self.job, self.identifier, 'private-assets')
        self.assertEqual(self.job['artifact_containment']['task_source_mounts'], 0)
        self.docker.exchange.assert_not_called()
        self.docker.command.assert_not_called()

    def test_artifact_helper_namespace_mount_device_and_quota_drift_fails_closed(self):
        self.artifact_info()
        for key, value in (('NetworkMode', 'host'), ('Privileged', True),
                           ('ReadonlyRootfs', False), ('CapAdd', ['SYS_ADMIN']),
                           ('SecurityOpt', ['no-new-privileges', 'seccomp=unconfined']),
                           ('Memory', 0), ('MemorySwap', -1), ('NanoCpus', 0),
                           ('PidsLimit', -1), ('PidMode', 'host'), ('UsernsMode', 'host'),
                           ('UTSMode', 'host'), ('IpcMode', 'host'), ('CgroupnsMode', 'host'),
                           ('Devices', [{'PathOnHost': '/dev/kvm'}]),
                           ('DeviceCgroupRules', ['c *:* rwm']),
                           ('VolumesFrom', ['foreign']), ('Binds', ['/source:/out']),
                           ('PortBindings', {'80/tcp': [{'HostPort': '80'}]}),
                           ('Tmpfs', {'/scratch': 'size=999999999999'}),
                           ('Ulimits', []), ('Mounts', [])):
            with self.subTest(field=key):
                original = copy.deepcopy(self.info['HostConfig'])
                self.info['HostConfig'][key] = value
                with self.assertRaises(worker.WorkerError):
                    self.runner.prove_artifacts(self.job, self.identifier, 'private-assets')
                self.info['HostConfig'] = original
        self.info['Mounts'][0]['Destination'] = '/foreign'
        with self.assertRaises(worker.WorkerError):
            self.runner.prove_artifacts(self.job, self.identifier, 'private-assets')
        self.docker.exchange.assert_not_called()

    def test_artifact_configuration_failure_prevents_all_public_dispatch(self):
        with mock.patch.object(self.runner, 'create', return_value=self.identifier), \
             mock.patch.object(self.runner, 'prove_artifacts',
                               side_effect=worker.WorkerError('synthetic configuration drift')) as proof:
            with self.assertRaises(worker.WorkerError):
                self.runner.prepare(self.job, 'private-assets', ['mysql:8.0.41'], mock.Mock())
        proof.assert_called_once()
        self.docker.exchange.assert_not_called()

    def test_unknown_or_mismatched_image_pins_never_create_or_dispatch_helpers(self):
        for requested in ('mysql:8.0.36', 'mysql:8.0.41@sha256:' + 'c' * 64,
                          'testcontainers/unapproved-secret-fixture:1',
                          'other.invalid/library/mysql:8.0.41', 'mysql:latest'):
            with self.subTest(reference=requested), \
                 mock.patch.object(self.runner, 'create') as create, \
                 self.assertRaises(worker.WorkerError) as caught:
                self.runner.prepare(self.job, 'private-assets', [requested], mock.Mock())
            create.assert_not_called()
            self.assertNotIn(requested, str(caught.exception))
        self.docker.exchange.assert_not_called()
        self.docker.command.assert_not_called()

    def test_approved_aliases_generate_content_pinned_recipe_and_preserve_native_tag(self):
        exact = 'mysql:8.0.41@sha256:' + 'b' * 64
        self.runner.policy['approved_images'][worker.canonical_image(exact)] = 'sha256:' + 'b' * 64
        for requests in (['mysql:8.0.41'], ['library/mysql:8.0.41'],
                         ['docker.io/library/mysql:8.0.41'], ['mysql:8.0.41', exact]):
            arguments, recipes = [], []
            def create(job, role, values):
                arguments.extend(values)
                return self.identifier
            def exchange(_command, **kwargs):
                class Input:
                    def __init__(self):
                        self.data, self.closed = bytearray(), False
                    def write(self, data):
                        self.data.extend(data)
                        return len(data)
                    def close(self):
                        self.closed = True
                stream = Input()
                kwargs['writer'](stream)
                self.assertTrue(stream.closed)
                recipes.append(bytes(stream.data))
                expected = arguments[arguments.index('--recipe-sha256') + 1]
                self.assertEqual(hashlib.sha256(stream.data).hexdigest(), expected)
                return 0, json.dumps({'version': 1, 'recipe_sha256': expected,
                                      'disk_bytes': 4096, 'disk_sha256': 'd' * 64,
                                      'manifest_sha256': 'e' * 64}).encode(), b''
            with self.subTest(references=requests), \
                 mock.patch.object(self.runner, 'create', side_effect=create), \
                 mock.patch.object(self.runner, 'prove_artifacts') as proof:
                self.docker.exchange.side_effect = exchange
                result = self.runner.prepare(self.job, 'private-assets', requests, mock.Mock())
            self.assertEqual(json.loads(recipes[0])['images'],
                             ['docker.io/library/mysql:8.0.41@sha256:' + 'b' * 64])
            self.assertEqual(self.job['requested_images'], requests)
            self.assertEqual([r['requested'] for r in self.job['requested_image_resolutions']], requests)
            self.assertEqual({r['resolved_immutable_reference'] for r in self.job['requested_image_resolutions']},
                             {'docker.io/library/mysql:8.0.41@sha256:' + 'b' * 64})
            self.assertEqual(result['disk_bytes'], 4096)
            proof.assert_called_once()

    def initialize_synthetic_manifest(self, manifest, policy_hash):
        self.runner.policy['runner_manifest_sha256'] = policy_hash
        arguments = []
        def create(job, role, values):
            arguments.extend(values)
            return self.identifier
        def completion(_command):
            code = arguments[arguments.index('-c') + 1]
            output = io.StringIO()
            with mock.patch('builtins.open', return_value=io.BytesIO(manifest)) as opened, \
                 mock.patch.object(worker.os, 'listdir', return_value=[]), \
                 mock.patch.object(worker.os, 'chown'), \
                 mock.patch.object(worker.os, 'statvfs', return_value=types.SimpleNamespace(
                     f_bavail=64 * 1024**3, f_frsize=1)), redirect_stdout(output):
                exec(code, {'__name__': 'independent_fixed_helper_fixture'})
            opened.assert_called_once_with('/opt/kandev/appliance/manifest.json', 'rb')
            return output.getvalue()
        with mock.patch.object(self.runner, 'create', side_effect=create):
            self.docker.command.side_effect = completion
            self.runner.initialize(self.job, 'work', 'private-work')
        self.assertIn('-I', arguments)
        self.docker.exchange.assert_not_called()

    def test_reviewed_manifest_pin_matches_actual_fixed_helper_bytes(self):
        manifest = b'{"synthetic":"reviewed appliance manifest"}'
        self.initialize_synthetic_manifest(manifest, hashlib.sha256(manifest).hexdigest())

    def test_mismatched_manifest_pin_stops_worker_initialization(self):
        with self.assertRaises(worker.WorkerError) as caught:
            self.initialize_synthetic_manifest(b'{"synthetic":"changed"}', 'f' * 64)
        self.assertIn('manifest differs', str(caught.exception))
        self.docker.exchange.assert_not_called()

    def run_synthetic_candidate(self, change=False):
        source = self.base / 'candidate'
        source.mkdir()
        (source / 'untracked.txt').write_text('untracked exact dirty candidate')
        custody = {}
        original_seal, original_stat = worker.seal_source, os.stat
        def seal(root, destination):
            custody.update(original_seal(root, destination))
            return dict(custody)
        def fake_stat(path, *args, **kwargs):
            if not isinstance(path, int) and os.fspath(path) == '/dev/kvm':
                return types.SimpleNamespace(st_gid=123)
            return original_stat(path, *args, **kwargs)
        def completion(*args, **kwargs):
            if change:
                (source / 'untracked.txt').write_text('changed during synthetic worker')
            response = {'returncode': 0, 'stdout_bytes': 2, 'stderr_bytes': 0,
                        'source_sha256': custody['sha256']}
            return 0, json.dumps(response).encode() + b'\nok', b''
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(worker, 'seal_source', side_effect=seal))
            stack.enter_context(mock.patch.object(worker.Runner, 'preflight', return_value={'runner_available':True}))
            stack.enter_context(mock.patch.object(worker.os, 'stat', side_effect=fake_stat))
            stack.enter_context(mock.patch.object(self.runner, 'new_volume', return_value='private-work'))
            stack.enter_context(mock.patch.object(self.runner, 'initialize'))
            stack.enter_context(mock.patch.object(self.runner, 'create', return_value=self.identifier))
            stack.enter_context(mock.patch.object(self.runner, 'prove', return_value={'network': 'none'}))
            stack.enter_context(mock.patch.object(self.runner, 'cleanup', return_value=True))
            self.docker.exchange.side_effect = completion
            return self.runner.run({**OWNER, 'task_id': OTHER}, source, source,
                                   ['mvn', '-B', '-Dtest=UnchangedNativeTest', 'test'], mock.Mock())

    def test_exact_dirty_candidate_completion_retains_source_custody_and_command_exit(self):
        result = self.run_synthetic_candidate()
        self.assertEqual(result['returncode'], 0)
        self.assertEqual(result['stdout'], 'ok')
        self.assertTrue(result['worker_receipt']['candidate_unchanged'])
        self.assertEqual(result['worker_receipt']['command_returncode'], 0)
        self.assertTrue(result['worker_receipt']['cleanup_verified'])

    def test_changed_candidate_never_inherits_another_candidates_test_pass(self):
        result = self.run_synthetic_candidate(change=True)
        self.assertEqual(result['returncode'], 78)
        self.assertFalse(result['worker_receipt']['candidate_unchanged'])
        self.assertEqual(result['worker_receipt']['command_returncode'], 0)
        self.assertIn('does not qualify the current candidate', result['stderr'])

    def test_foreign_identity_or_image_is_not_adopted_or_deleted(self):
        for change in ('id', 'image', 'owner'):
            with self.subTest(change=change):
                original = copy.deepcopy(self.info)
                if change == 'id':
                    self.info['Id'] = 'c' * 64
                elif change == 'image':
                    self.info['Image'] = 'sha256:' + 'd' * 64
                else:
                    self.info['Config']['Labels']['com.kandev.test-worker.task_id'] = OTHER
                with self.assertRaises(worker.WorkerError):
                    self.runner.prove(self.job, self.identifier)
                self.assertFalse(self.runner.cleanup(self.job))
                self.assertFalse(any(call.args[0][:2] in (
                    ['container', 'rm'], ['container', 'stop'], ['container', 'kill'],
                    ['volume', 'rm'], ['system', 'prune'])
                    for call in self.docker.command.call_args_list))
                self.info = original

    def test_network_namespace_privilege_or_quota_drift_is_rejected(self):
        for key, value in (('NetworkMode', 'host'), ('Privileged', True),
                           ('ReadonlyRootfs', False), ('CapDrop', []), ('CapAdd', ['SYS_ADMIN']),
                           ('SecurityOpt', []), ('Memory', 0), ('MemorySwap', -1),
                           ('NanoCpus', 0), ('PidsLimit', -1), ('PidMode', 'host'),
                           ('IpcMode', 'host'), ('CgroupnsMode', 'host'), ('UsernsMode', 'host'),
                           ('PortBindings', {'1234/tcp': [{'HostPort': '1234'}]}),
                           ('Binds', ['/var/run/docker.sock:/socket']),
                           ('LogConfig', {'Type': 'json-file'})):
            with self.subTest(field=key):
                original = copy.deepcopy(self.info['HostConfig'])
                self.info['HostConfig'][key] = value
                with self.assertRaises(worker.WorkerError):
                    self.runner.prove(self.job, self.identifier)
                self.info['HostConfig'] = original

    def test_unconfined_security_profiles_and_broad_device_rules_are_rejected(self):
        for option in ('seccomp=unconfined', 'apparmor=unconfined'):
            with self.subTest(option=option):
                self.info['HostConfig']['SecurityOpt'] = ['no-new-privileges', option]
                with self.assertRaises(worker.WorkerError):
                    self.runner.prove(self.job, self.identifier)
        self.info['HostConfig']['SecurityOpt'] = ['no-new-privileges']
        self.info['HostConfig']['DeviceCgroupRules'] = ['c *:* rwm']
        with self.assertRaises(worker.WorkerError):
            self.runner.prove(self.job, self.identifier)

    def test_mount_destination_and_asset_readonly_contract_are_enforced(self):
        self.info['Mounts'][0]['Destination'] = '/unreviewed-destination'
        with self.assertRaises(worker.WorkerError):
            self.runner.prove(self.job, self.identifier)
        self.info['Mounts'][0]['Destination'] = '/work'
        self.job['volumes']['assets'] = {'name': 'private-assets'}
        self.info['Mounts'].append({'Type': 'volume', 'Name': 'private-assets',
                                    'Destination': '/assets', 'RW': False})
        self.runner.prove(self.job, self.identifier, assets=True)
        self.info['Mounts'][1]['RW'] = True
        with self.assertRaises(worker.WorkerError):
            self.runner.prove(self.job, self.identifier, assets=True)

    def test_concurrent_capacity_and_same_task_fences_are_atomic(self):
        with self.assertRaises(worker.WorkerError):
            self.runner.reserve(OWNER)
        results = []

        def reserve(task):
            try:
                results.append(self.runner.reserve({**OWNER, 'task_id': task}))
            except worker.WorkerError:
                results.append(None)

        threads = [threading.Thread(target=reserve, args=(task,))
                   for task in (OTHER, '88888888-8888-4888-8888-888888888888')]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(sum(not job.get('cleaned') for job in self.runner.ledger.jobs()), 2)

    def test_recovery_marks_unknown_without_replaying_the_command(self):
        self.runner.save(self.job, 'RUNNING')
        observations = []
        with mock.patch.object(self.runner, 'cleanup', side_effect=lambda job: observations.append(job['state'])), \
             mock.patch.object(self.runner, 'run') as run:
            self.runner.recover()
        self.assertEqual(observations, ['UNKNOWN'])
        run.assert_not_called()
        self.assertEqual(list(self.runner.ledger.jobs())[0]['state'], 'UNKNOWN')

    def test_capacity_is_atomic_across_distinct_service_runner_instances(self):
        other_runner = worker.Runner(self.runner.ledger.directory,
                                     self.runner.policy, self.docker)
        first_entered = threading.Event()
        second_entered = threading.Event()
        release = threading.Event()
        results = []
        original = worker.atomic_json

        def delayed_save(path, value):
            if value.get('state') == 'RESERVED':
                if not first_entered.is_set():
                    first_entered.set()
                    if not release.wait(5):
                        raise AssertionError('fixture writer was not released')
                else:
                    second_entered.set()
            return original(path, value)

        def reserve(runner, task):
            try:
                results.append(runner.reserve({**OWNER, 'task_id': task}))
            except worker.WorkerError:
                results.append(None)

        threads = [threading.Thread(target=reserve, args=(runner, task))
                   for runner, task in ((self.runner, OTHER),
                                        (other_runner, '88888888-8888-4888-8888-888888888888'))]
        with mock.patch.object(worker, 'atomic_json', side_effect=delayed_save):
            try:
                threads[0].start()
                self.assertTrue(first_entered.wait(5))
                threads[1].start()
                second_entered.wait(0.1)
            finally:
                release.set()
                for thread in threads:
                    if thread.ident is not None:
                        thread.join(timeout=5)
                        self.assertFalse(thread.is_alive())
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(sum(not job.get('cleaned') for job in self.runner.ledger.jobs()), 2)

    def test_retention_removes_only_completed_exact_custody_results(self):
        self.job['created_at'] = 1
        self.job['completed_at'] = 1
        self.job['in_progress'] = False
        self.job['cleaned'] = True
        self.runner.save(self.job, 'COMPLETE')
        directory = self.runner.ledger.directory / self.job['id']
        directory.mkdir()
        (directory / 'result.json').write_text('{"synthetic":true}')
        (directory / 'source.tar').write_bytes(b'synthetic-source')
        active = self.runner.reserve({**OWNER, 'task_id': OTHER})
        self.assertFalse(directory.exists())
        self.assertEqual([job['id'] for job in self.runner.ledger.jobs()], [active['id']])
        self.docker.command.assert_not_called()

    def test_retention_rejects_unknown_or_symlinked_result_files(self):
        self.job['created_at'] = 1
        self.job['completed_at'] = 1
        self.job['in_progress'] = False
        self.job['cleaned'] = True
        self.runner.save(self.job, 'COMPLETE')
        directory = self.runner.ledger.directory / self.job['id']
        directory.mkdir()
        foreign = self.base / 'unrelated-fixture'
        foreign.write_text('keep')
        target = directory / 'source.tar'
        target.symlink_to(foreign)
        with self.assertRaises(worker.WorkerError):
            self.runner.prune()
        self.assertEqual(foreign.read_text(), 'keep')
        self.assertTrue(target.is_symlink())
        target.unlink()
        unknown = directory / 'unrelated.json'
        unknown.write_text('keep')
        with self.assertRaises(worker.WorkerError):
            self.runner.prune()
        self.assertEqual(unknown.read_text(), 'keep')
        self.assertEqual(len(list(self.runner.ledger.jobs())), 1)
        self.docker.command.assert_not_called()

    def test_retention_never_prunes_in_progress_or_unreconciled_jobs(self):
        self.job.update(created_at=1, completed_at=1, in_progress=True, cleaned=True)
        self.runner.save(self.job)
        self.runner.prune()
        self.assertEqual(len(list(self.runner.ledger.jobs())), 1)
        self.job.update(in_progress=False, cleaned=False)
        self.runner.save(self.job)
        self.runner.prune()
        self.assertEqual(len(list(self.runner.ledger.jobs())), 1)
        self.docker.command.assert_not_called()

    def test_cleanup_uses_verified_immutable_id_and_checks_removal(self):
        self.job['volumes'] = {}
        self.docker.command.return_value = ''
        self.assertTrue(self.runner.cleanup(self.job))
        calls = [call.args[0] for call in self.docker.command.call_args_list]
        self.assertEqual(calls[0], ['container', 'rm', '--force', self.identifier])
        self.assertIn(['container', 'ls', '-aq', '--filter', 'id=' + self.identifier], calls)
        self.assertTrue(self.job['containers']['vm']['removed'])

    def test_crash_after_removal_reconciles_only_proven_absence(self):
        self.job['volumes'] = {}
        self.docker.inspect.side_effect = worker.WorkerError('inspection unavailable')
        self.docker.command.return_value = ''
        self.assertTrue(self.runner.cleanup(self.job))
        self.assertTrue(self.job['containers']['vm']['removed'])
        self.assertEqual([call.args[0] for call in self.docker.command.call_args_list],
                         [['container', 'ls', '-aq', '--filter', 'id=' + self.identifier]])

    def test_engine_failure_and_unknown_create_do_not_become_cleanup_success(self):
        self.job['volumes'] = {}
        self.docker.inspect.side_effect = worker.WorkerError('inspection unavailable')
        self.docker.command.side_effect = worker.WorkerError('engine unavailable')
        self.assertFalse(self.runner.cleanup(self.job))
        self.assertFalse(self.job.get('cleaned'))
        self.assertFalse(self.job['containers']['vm'].get('removed', False))
        self.docker.command.reset_mock()
        self.docker.command.side_effect = None
        self.docker.command.return_value = ''
        del self.job['containers']['vm']['id']
        self.assertFalse(self.runner.cleanup(self.job))
        self.docker.command.assert_not_called()

    def test_volume_name_reuse_is_not_deleted_without_exact_owner_proof(self):
        self.job['containers'] = {}
        self.docker.inspect.side_effect = None
        self.docker.inspect.return_value = {
            'Name': 'private-work', 'Driver': 'local', 'Options': {},
            'CreatedAt': 'recreated-volume',
            'Labels': worker.resource_labels(self.job, 'work'),
        }
        self.docker.command.return_value = 'private-work\n'
        self.assertFalse(self.runner.cleanup(self.job))
        self.assertFalse(any(call.args[0][:2] == ['volume', 'rm']
                             for call in self.docker.command.call_args_list))


class SelectedActivationTests(OfflineCase):
    def selected_policy(self):
        base=self.base/'base.json';base.write_text('{"enabled":true}');base.chmod(0o444)
        policy=self.base/'selected.json'
        document={'version':1,'enabled':True,'metadata_scope':worker.SELECTED_SCOPE,
                  'base_policy_sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'control_sha256':'a'*64,
                  'input_accounting':worker.SELECTED_ACCOUNTING}
        policy.write_text(json.dumps(document));policy.chmod(0o444)
        return base,policy,document

    @contextmanager
    def root_custody(self):
        original=os.fstat
        def root(fd):
            info=list(original(fd));info[4]=0;return os.stat_result(info)
        with mock.patch.object(worker.os,'fstat',side_effect=root):yield

    def test_only_exact_enabled_scope_and_base_control_pins_activate(self):
        base,policy,document=self.selected_policy()
        with self.root_custody():
            digest=worker.load_selected_policy(policy,base,'a'*64)
            self.assertEqual(digest,hashlib.sha256(policy.read_bytes()).hexdigest())
            for change in ({'enabled':False},{'version':True},{'metadata_scope':'whole-task-v1'},{'input_accounting':'separate-caps'},
                           {'base_policy_sha256':'f'*64},{'control_sha256':'f'*64},{'unknown':True}):
                policy.chmod(0o600);policy.write_text(json.dumps({**document,**change}));policy.chmod(0o444)
                with self.assertRaises(worker.WorkerError):worker.load_selected_policy(policy,base,'a'*64)

    def test_policy_raw_byte_drift_missing_and_symlink_fail_closed(self):
        base,policy,document=self.selected_policy();read=worker.read_record
        def changed(path,*args):
            result=read(path,*args);policy.chmod(0o600);policy.write_text(json.dumps(document)+' ');policy.chmod(0o444)
            return result
        with self.root_custody(),mock.patch.object(worker,'read_record',side_effect=changed):
            with self.assertRaises(worker.WorkerError):worker.load_selected_policy(policy,base,'a'*64)
        policy.unlink()
        with self.assertRaises(OSError):worker.load_selected_policy(policy,base,'a'*64)
        policy.symlink_to(base)
        with self.assertRaises(OSError):worker.load_selected_policy(policy,base,'a'*64)

    def test_untrusted_policy_owner_or_group_write_never_activates(self):
        base,policy,_document=self.selected_policy()
        with self.assertRaises(worker.WorkerError):worker.load_selected_policy(policy,base,'a'*64)
        policy.chmod(0o666)
        with self.root_custody(),self.assertRaises(worker.WorkerError):worker.load_selected_policy(policy,base,'a'*64)


class ServiceTests(OfflineCase):
    @contextmanager
    def service(self):
        docker = mock.Mock()
        service = worker.Service(self.base / 'unused.db', self.base / 'state',
                                 self.base / 'policy.json', docker)
        service.recovered = True
        try:
            with ExitStack() as stack:
                stack.enter_context(mock.patch.object(worker, 'runner_preflight', return_value={'runner_available':True}))
                stack.enter_context(mock.patch.object(worker, 'load_policy', return_value={
                    'runner_image': 'sha256:' + 'a' * 64, 'network': 'none'}))
                stack.enter_context(mock.patch.object(worker.os, 'pidfd_open', return_value=101))
                closed = stack.enter_context(mock.patch.object(worker.os, 'close'))
                stack.enter_context(mock.patch.object(worker, 'process', return_value={'start': 5}))
                stack.enter_context(mock.patch.object(worker.select, 'select', return_value=([], [], [])))
                verify = stack.enter_context(mock.patch.object(service.launches, 'verify', return_value={
                    'owner': dict(OWNER)}))
                yield service, docker, verify, closed
        finally:
            os.close(service.lock_fd)

    def test_authenticated_probe_is_not_native_caller_qualification(self):
        with self.service() as (service, docker, _verify, closed):
            result = service.handle({'test_worker_lease': OTHER}, TASK_ROOT,
                                    TASK_ROOT / 'repo', ['probe'], 30)
            state = json.loads(result['stdout'])
            self.assertTrue(state['activated'])
            self.assertTrue(state['caller_authenticated'])
            self.assertTrue(state['launch_bound'])
            self.assertFalse(state['caller_qualified'])
            docker.command.assert_not_called()
            closed.assert_called_once_with(101)

    def test_probe_reports_missing_runner_without_creating_ledger_or_resources(self):
        with self.service() as (service,docker,_verify,_closed), \
             mock.patch.object(worker,'runner_preflight',side_effect=worker.WorkerError('worker runner image is unavailable')):
            result=service.handle({'test_worker_lease':OTHER},TASK_ROOT,TASK_ROOT,['probe'],30)
            state=json.loads(result['stdout'])
            self.assertFalse(state['ready']);self.assertFalse(state['runner_available'])
            self.assertEqual(state['capability_errors'],['TC_RUNNER_UNAVAILABLE'])
            self.assertFalse((service.directory/'instance.json').exists());docker.command.assert_not_called()

    def test_invalid_caller_cannot_dispatch_a_worker(self):
        with self.service() as (service, docker, verify, closed):
            verify.side_effect = worker.WorkerError('launch rejected')
            with self.assertRaises(worker.WorkerError):
                service.handle({'test_worker_lease': OTHER}, TASK_ROOT,
                               TASK_ROOT / 'repo', ['run', '--', 'mvn', 'test'], 30)
            docker.command.assert_not_called()
            closed.assert_called_once_with(101)

    def test_native_argv_and_cwd_preserved_while_source_is_entire_verified_root(self):
        with self.service() as (service, _docker, _verify, _closed):
            runner = mock.Mock()
            runner.run.return_value = {'returncode': 0, 'stdout': '', 'stderr': ''}
            command = ['mvn', '-B', '--no-transfer-progress', '-Dtest=SyntheticLifecycleTest', 'test']
            cwd = TASK_ROOT / 'repo/submodule'
            with mock.patch.object(service, 'runner', return_value=runner):
                service.handle({'test_worker_lease': OTHER}, TASK_ROOT, cwd,
                               ['run', '--', *command], 30)
            arguments = runner.run.call_args.args
            self.assertEqual(arguments[:4], (OWNER, TASK_ROOT, cwd, command))

    def test_selected_manifest_and_run_preserve_exact_owner_command_and_images(self):
        with self.service() as (service, docker, _verify, _closed):
            runner = mock.Mock()
            runner.run.return_value = {'returncode': 0, 'stdout': '', 'stderr': ''}
            command = ['mvn', '-B', '--no-transfer-progress', '-Dtest=SyntheticLifecycleTest', 'test']
            provenance = {'control_sha256': 'a' * 64, 'policy_sha256': 'a' * 64, 'selected_policy_sha256': 'a' * 64}
            document, selected = {'files': [{'path': '.kandev-test-worker/maven-repository/synthetic.jar', 'bytes': 1}], 'directories': []}, {'document': {'version': 2, 'metadata_scope': worker.SELECTED_SCOPE, 'files': [{'path': '.kandev-test-worker/maven-repository/synthetic.jar', 'bytes': 1}]}}
            with mock.patch.object(worker, 'native_file_hash', return_value='a' * 64), \
                 mock.patch.object(worker, 'load_selected_policy', return_value='a' * 64), \
                 mock.patch.object(worker, 'build_source_manifest', return_value=document) as build, \
                 mock.patch.object(worker, 'load_source_manifest', return_value=selected) as load, \
                 mock.patch.object(service, 'runner', return_value=runner):
                result = service.handle({'test_worker_lease': OTHER}, TASK_ROOT, TASK_ROOT / 'backend',
                    ['manifest', '--include', 'backend/src', '--', *command], 30)
                self.assertEqual(json.loads(result['stdout']), document)
                build.assert_called_once_with(TASK_ROOT, TASK_ROOT / 'backend', OWNER, command,
                                              ['backend/src'], provenance)
                service.handle({'test_worker_lease': OTHER}, TASK_ROOT, TASK_ROOT / 'backend',
                    ['run', '--source-manifest', 'selection.json', '--image', 'mysql:8.4.11', '--', *command], 30)
                load.assert_called_once_with(TASK_ROOT, 'selection.json', TASK_ROOT / 'backend', OWNER,
                                             command, provenance)
                self.assertEqual(runner.run.call_args.args[:4], (OWNER, TASK_ROOT, TASK_ROOT / 'backend', command))
                self.assertEqual(runner.run.call_args.args[5], ['mysql:8.4.11'])
                self.assertEqual(runner.run.call_args.kwargs, {'selection': selected})
                runner.run.reset_mock(); load.side_effect = worker.WorkerError('selection manifest binding differs')
                with self.assertRaises(worker.WorkerError):
                    service.handle({'test_worker_lease': OTHER}, TASK_ROOT, TASK_ROOT / 'backend',
                        ['run', '--source-manifest', 'selection.json', '--', *command], 30)
                runner.run.assert_not_called()
                docker.command.assert_not_called()

    def test_native_selected_extension_uses_original_runner_object(self):
        runner = object()
        original = types.SimpleNamespace(directory=self.base, policy_path=self.base / 'policy',
                                         runner=mock.Mock(return_value=runner))
        adapter = worker.ExistingNativeService(original, 'fixture.db', 'a' * 64, protocol_generation=6)
        with mock.patch.object(worker.Runner, 'run', return_value='fixture-result') as run:
            result = adapter.run_worker(runner, OWNER, TASK_ROOT, TASK_ROOT / 'backend', ['mvn', 'test'],
                                        'valid', ['mysql:8.4.11'], {'selected': True})
        self.assertEqual(result, 'fixture-result')
        self.assertIs(run.call_args.args[0], runner)
        self.assertEqual(run.call_args.kwargs, {'selection': {'selected': True}})
        with mock.patch.object(worker.Runner, 'prepare', return_value='prepared') as prepare:
            self.assertEqual(run.call_args.args[-1]('job', 'volume', ['mysql:8.4.11'], 'valid'), 'prepared')
        prepare.assert_called_once_with(runner, 'job', 'volume', ['mysql:8.4.11'], 'valid')

    def test_activation_revocation_during_manifest_generation_denies_its_result(self):
        with self.service() as (service,docker,_verify,_closed):
            with mock.patch.object(worker,'native_file_hash',return_value='a'*64), \
                 mock.patch.object(worker,'load_selected_policy',side_effect=['a'*64,'b'*64]), \
                 mock.patch.object(worker,'build_source_manifest',return_value={'files':[{'path':'synthetic.txt','bytes':1}],'directories':[]}):
                with self.assertRaisesRegex(worker.WorkerError,'activation changed'):
                    service.handle({'test_worker_lease':OTHER},TASK_ROOT,TASK_ROOT,
                                   ['manifest','--include','src','--','mvn','test'],30)
            docker.command.assert_not_called()

    def test_help_is_generic_and_dispatch_free(self):
        with self.service() as (service, docker, verify, _closed):
            result = service.handle({}, TASK_ROOT, TASK_ROOT, ['--help'], 30)
            self.assertEqual(result['returncode'], 0)
            self.assertIn('--source-manifest TASK_RELATIVE_JSON', result['stdout'])
            self.assertNotIn(str(OWNER), result['stdout'])
            docker.command.assert_not_called(); verify.assert_not_called()



class DockerTransportTests(OfflineCase):
    @contextmanager
    def transport(self, stdout=(), stderr=()):
        class Pipe:
            def __init__(self, descriptor):
                self.descriptor, self.closed = descriptor, False
            def fileno(self):
                return self.descriptor
            def close(self):
                self.closed = True

        class Child:
            def __init__(self):
                self.stdin = None
                self.stdout, self.stderr = Pipe(501), Pipe(502)
                self.returncode, self.killed = None, False
            def poll(self):
                return self.returncode
            def kill(self):
                self.killed, self.returncode = True, -9
            def wait(self, timeout=None):
                if self.returncode is None:
                    self.returncode = 0
                return self.returncode

        class Poller:
            def __init__(self):
                self.streams, self.closed = {}, False
            def register(self, stream, _event):
                self.streams[stream.fileno()] = stream
            def unregister(self, stream):
                self.streams.pop(stream.fileno())
            def get_map(self):
                return self.streams
            def select(self, _timeout):
                return [(types.SimpleNamespace(fd=fd, fileobj=stream), 1)
                        for fd, stream in list(self.streams.items())]
            def close(self):
                self.closed = True

        chunks = {501: iter([*stdout, b'']), 502: iter([*stderr, b''])}
        child, poller = Child(), Poller()
        with mock.patch.object(worker.subprocess, 'Popen', return_value=child) as spawn, \
             mock.patch.object(worker.selectors, 'DefaultSelector', return_value=poller), \
             mock.patch.object(worker.os, 'set_blocking'), \
             mock.patch.object(worker.os, 'read', side_effect=lambda fd, _limit: next(chunks[fd])):
            yield worker.Docker(), child, poller, spawn

    def test_bounded_stdout_and_stderr_preserve_binary_content(self):
        with self.transport((b'first\x00', b'second'), (b'warning\xff',)) as (docker, child, poller, spawn):
            code, output, errors = docker.exchange(['fixture'], timeout=5, limit=64)
            self.assertEqual((code, output, errors), (0, b'first\x00second', b'warning\xff'))
            self.assertFalse(child.killed)
            self.assertTrue(poller.closed and child.stdout.closed and child.stderr.closed)
            self.assertEqual(set(spawn.call_args.kwargs['env']), {'PATH', 'HOME'})
            self.assertTrue(spawn.call_args.kwargs['close_fds'])

    def test_output_limit_is_enforced_during_read_and_kills_owned_child(self):
        with self.transport((b'12345', b'6'), ()) as (docker, child, poller, _spawn):
            with self.assertRaises(worker.WorkerError):
                docker.exchange(['fixture'], timeout=5, limit=5)
            self.assertTrue(child.killed and poller.closed)

    def test_revoked_launch_stops_transport_before_accepting_more_output(self):
        with self.transport((b'not accepted',), ()) as (docker, child, _poller, _spawn):
            valid = mock.Mock(side_effect=worker.WorkerError('revoked'))
            with self.assertRaises(worker.WorkerError):
                docker.exchange(['fixture'], timeout=5, limit=64, valid=valid)
            self.assertTrue(child.killed)
            valid.assert_called_once_with()

    def test_timeout_kills_owned_child_without_success_or_replay(self):
        with self.transport((b'not accepted',), ()) as (docker, child, _poller, spawn), \
             mock.patch.object(worker.time, 'monotonic', side_effect=(0, 10)):
            with self.assertRaises(worker.WorkerError):
                docker.exchange(['fixture'], timeout=1, limit=64)
            self.assertTrue(child.killed)
            spawn.assert_called_once()


if __name__ == '__main__':
    result = unittest.main(exit=False)
    print(json.dumps({'independent_offline_tests': result.result.testsRun,
                      'failures': len(result.result.failures),
                      'errors': len(result.result.errors),
                      'skips': len(result.result.skipped),
                      'forbidden_network_dispatch_or_process_reads': len(FORBIDDEN_ATTEMPTS)}, sort_keys=True))
    raise SystemExit(not result.result.wasSuccessful() or bool(FORBIDDEN_ATTEMPTS))
