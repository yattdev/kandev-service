"""Assessment journal tests; no Docker, lifecycle or live-state observation."""
import importlib.util
import json
import os
import stat
import subprocess
import types
from pathlib import Path
from unittest import mock
import unittest
import test_test_worker as base

spec = importlib.util.spec_from_file_location('description_activation',
    base.ROOT / 'scripts/kandev-description-preserving-activation.py')
activation = importlib.util.module_from_spec(spec); spec.loader.exec_module(activation)


class ActivationTests(base.OfflineCase):
    def observed(self):
        return {name: {'sha256': value, 'device': 1, 'inode': i+2,
                       'uid': 1000 if name == 'backend' else 0, 'gid': 0,
                       'mode': 0o555, 'bytes': 80}
                for i, (name, value) in enumerate(activation.EXPECTED.items())}

    def fixture(self):
        root = self.base / 'repo'; root.mkdir(mode=0o700)
        for name in activation.SOURCE:
            path = root / name
            parent = root
            for part in Path(name).parts[:-1]:
                parent = parent / part
                parent.mkdir(mode=0o700, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w') as stream: stream.write('synthetic reviewed source')
        source = {name: activation.hashlib.sha256((root/name).read_bytes()).hexdigest()
                  for name in activation.SOURCE}
        directory = root/'docs/residual-interfaces-fe41d25b'; directory.mkdir(mode=0o700)
        return root, source, directory/'operation.jsonl'

    def test_matching_versions_still_hold_for_real_preservation_contract(self):
        result = activation.assess(self.observed(), dict(activation.SOURCE))
        self.assertEqual(result['state'], 'HELD')
        self.assertIn('backend', result['conflict'])
        self.assertFalse(result['installed']); self.assertFalse(result['activated'])
        self.assertGreater(len(result['unsatisfied_predicates']), 4)

    def test_manufactured_empty_inventory_or_true_flag_cannot_qualify(self):
        for key in ('all_sessions_preserved', 'fifo_empty', 'handover_approved'):
            data = self.observed(); data[key] = True
            self.assertEqual(activation.assess(data, activation.SOURCE)['reason'],
                             'CLOSED_SNAPSHOT_OR_REVIEW_SCHEMA_MISMATCH')

    def test_core_broker_worker_and_policy_drift_stop(self):
        for key in activation.EXPECTED:
            data = self.observed(); data[key]['sha256'] = '0'*64
            self.assertEqual(activation.assess(data, activation.SOURCE)['reason'], 'INSTALLED_VERSION_DRIFT')

    def test_unknown_effect_is_retained_and_same_journal_cannot_be_replayed(self):
        root, source, path = self.fixture()
        with mock.patch.object(activation, 'ROOT', root), mock.patch.object(activation, 'SOURCE', source):
            def failed():
                self.assertEqual(json.loads(path.read_text())['state'], 'ASSESSMENT_PREPARED')
                raise RuntimeError('opaque private failure detail')
            with self.assertRaisesRegex(RuntimeError, '^assessment unavailable'):
                activation.journal_assessment(path, failed)
            retained = path.read_bytes()
            self.assertNotIn(b'opaque private', retained)
            self.assertEqual(activation.read_assessment(path)['state'], 'READBACK_UNKNOWN_NO_AUTOMATIC_RETRY')
            with self.assertRaises(FileExistsError): activation.journal_assessment(path, failed)
            self.assertEqual(path.read_bytes(), retained)

    def test_torn_final_append_preserves_complete_prepared_checkpoint(self):
        _, _, path = self.fixture()
        path.write_bytes(b'{"state":"ASSESSMENT_PREPARED"}\n{"state":')
        result = activation.read_assessment(path)
        self.assertEqual(result['state'], 'UNKNOWN_PARTIAL_CHECKPOINT')
        self.assertEqual(result['last_complete_state'], 'ASSESSMENT_PREPARED')
        self.assertFalse(result['automatic_retry'])

    def test_actual_source_custody_rejection_retains_installed_readback_and_never_normalizes(self):
        root, source, path = self.fixture()
        (root/'scripts').chmod(0o775)
        with mock.patch.object(activation, 'ROOT', root), mock.patch.object(activation, 'SOURCE', source):
            record = activation.journal_assessment(path, self.observed)
        self.assertEqual(record['state'], 'HELD')
        self.assertEqual(record['assessment']['reason'], 'REVIEW_SOURCE_CUSTODY_UNQUALIFIED')
        self.assertEqual(record['observed'], self.observed())
        self.assertEqual((root/'scripts').stat().st_mode & 0o777, 0o775)

    def test_bad_custody_is_not_confused_with_an_unchanged_digest(self):
        for field, value in [('uid', 1000), ('mode', 0o777)]:
            data = self.observed(); data['broker'][field] = value
            self.assertEqual(activation.assess(data, activation.SOURCE)['reason'], 'INSTALLED_CUSTODY_DRIFT')

    def test_successful_readback_commits_only_a_held_assessment(self):
        root, source, path = self.fixture()
        with mock.patch.object(activation, 'ROOT', root), mock.patch.object(activation, 'SOURCE', source):
            record = activation.journal_assessment(path, self.observed)
        self.assertEqual(record['state'], 'HELD')
        self.assertFalse(record['assessment']['installed'])
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_arbitrary_evidence_location_rejected_before_observation(self):
        collect = mock.Mock()
        with self.assertRaises(RuntimeError): activation.journal_assessment(self.base/'other.json', collect)
        collect.assert_not_called()

    def test_docker_observation_has_finite_timeout_and_no_retry(self):
        with mock.patch.object(activation.subprocess, 'run',
                side_effect=subprocess.TimeoutExpired('bounded observation', 30)) as run:
            with self.assertRaises(subprocess.TimeoutExpired): activation.capture_installed()
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.kwargs['timeout'], 30)

    def test_source_symlink_parent_symlink_and_oversize_reject(self):
        for case in ('file', 'parent', 'oversize'):
            root, source, _ = self.fixture() if case == 'file' else self._another_fixture(case)
            name = next(iter(source)); path = root/name
            if case == 'file':
                original = path.with_suffix('.original'); path.rename(original); path.symlink_to(original)
            if case == 'parent':
                original = path.parent.with_name('original'); path.parent.rename(original)
                path.parent.symlink_to(original)
            if case == 'oversize':
                with path.open('wb') as stream: stream.truncate(1024*1024+1)
            with mock.patch.object(activation, 'ROOT', root), mock.patch.object(activation, 'SOURCE', source), \
                 self.assertRaises((OSError, RuntimeError)):
                activation.source_hash(name)

    def _another_fixture(self, name):
        previous = self.base
        self.base = previous/name; self.base.mkdir(mode=0o700)
        try: return self.fixture()
        finally: self.base = previous

    def test_initial_checkpoint_fsyncs_its_parent_before_observation(self):
        root, source, path = self.fixture(); fsync = activation.os.fsync; kinds = []
        def observe_sync(fd):
            kinds.append(stat.S_ISDIR(os.fstat(fd).st_mode)); return fsync(fd)
        def collect():
            self.assertIn(True, kinds)
            return self.observed()
        with mock.patch.object(activation, 'ROOT', root), mock.patch.object(activation, 'SOURCE', source), \
             mock.patch.object(activation.os, 'fsync', side_effect=observe_sync):
            activation.journal_assessment(path, collect)

    def test_growing_installed_file_is_bounded_before_hash_completion(self):
        class FakePath:
            def __init__(self, spelling): self.spelling = spelling
            def resolve(self, **kwargs): return self
            def __eq__(self, other): return self is other
        info = types.SimpleNamespace(st_mode=stat.S_IFREG|0o555, st_nlink=1,
            st_size=64, st_dev=1, st_ino=2, st_uid=0, st_gid=0, st_mtime_ns=1, st_ctime_ns=1)
        stream = mock.MagicMock(); stream.__enter__.return_value = stream
        stream.fileno.return_value = 900; stream.read.return_value = b'x'*128
        with mock.patch('pathlib.Path', FakePath), \
             mock.patch.object(activation.os, 'open', return_value=900), \
             mock.patch.object(activation.os, 'fdopen', return_value=stream), \
             mock.patch.object(activation.os, 'fstat', return_value=info), \
             self.assertRaisesRegex(RuntimeError, 'file exceeds bound'):
            exec(compile(activation.READBACK, '<synthetic-readback>', 'exec'), {})
        self.assertEqual(stream.read.call_count, 1)

    def test_committed_capture_reads_only_fixed_local_objects_without_hooks_or_network(self):
        root, source, _ = self.fixture()
        bodies = {name: (root/name).read_bytes() for name in source}
        calls = []
        def git(args, **kwargs):
            calls.append((args, kwargs))
            name = args[-1].split(':', 1)[1]
            return types.SimpleNamespace(returncode=0, stdout=(str(len(bodies[name])).encode()
                if args[-2] == '-s' else bodies[name]))
        with mock.patch.object(activation, 'SOURCE', source), \
             mock.patch.object(activation, 'SEALED_PARENT', self.base), \
             mock.patch.object(activation.subprocess, 'run', side_effect=git):
            result = activation.capture_committed_sources()
        self.assertEqual(result['source_pins'], source)
        bundle = Path(result['bundle'])
        self.assertEqual(stat.S_IMODE(bundle.stat().st_mode), 0o700)
        for name in source:
            self.assertEqual((bundle/name).read_bytes(), bodies[name])
            self.assertEqual(stat.S_IMODE((bundle/name).stat().st_mode), 0o400)
        self.assertEqual(len(calls), 4)
        for args, kwargs in calls:
            self.assertEqual(args[0], '/usr/bin/git')
            self.assertEqual(kwargs['timeout'], 10)
            self.assertEqual(kwargs['env']['GIT_NO_LAZY_FETCH'], '1')
            self.assertEqual(kwargs['env']['GIT_ALLOW_PROTOCOL'], '')
            self.assertNotIn('core.hooksPath', ' '.join(args))
            self.assertNotIn('HOME', kwargs['env'])
        self.assertEqual((root/'scripts').stat().st_mode & 0o777, 0o700)

    def test_committed_capture_rejects_wrong_hash_size_and_git_failure(self):
        for fault in ('hash', 'oversize', 'failure'):
            def git(args, **kwargs):
                if fault == 'failure': return types.SimpleNamespace(returncode=1, stdout=b'')
                return types.SimpleNamespace(returncode=0, stdout=(b'1048577'
                    if fault == 'oversize' else b'8' if args[-2] == '-s' else b'incorrect'))
            with mock.patch.object(activation, 'SEALED_PARENT', self.base), \
                 mock.patch.object(activation.subprocess, 'run', side_effect=git), \
                 self.assertRaises(RuntimeError):
                activation.capture_committed_sources()

    def test_sealed_sources_clear_custody_only_never_the_lifecycle_gate(self):
        root, source, path = self.fixture()
        (root/'scripts').chmod(0o775)
        sealed = {'source_pins': source, 'bundle': '/synthetic/private/bundle',
                  'manifest_sha256': '1'*64}
        with mock.patch.object(activation, 'ROOT', root), mock.patch.object(activation, 'SOURCE', source), \
             mock.patch.object(activation, 'capture_committed_sources', return_value=sealed) as capture:
            record = activation.journal_assessment(path, self.observed, committed=True)
        capture.assert_called_once_with()
        self.assertEqual(record['assessment']['reason'], 'PRESERVING_LIFECYCLE_OPERATION_UNAVAILABLE')
        self.assertFalse(record['assessment']['installed'])
        self.assertEqual(record['reviewed_capture'], sealed)
        self.assertEqual(stat.S_IMODE((root/'scripts').stat().st_mode), 0o775)


if __name__ == '__main__':
    unittest.main()
