#!/usr/bin/env python3
"""Synthetic operator-install checkpoints; no Docker call or live task read."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('native_admission_install', ROOT / 'scripts/install-test-worker-admission.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class InstallTests(unittest.TestCase):
    def fixture(self, directory):
        manifest = {'version': 2, 'files': {name: hashlib.sha256((ROOT / 'scripts' / name).read_bytes()).hexdigest()
                    for name in (*installer.FILES, 'install-test-worker-admission.py')}}
        manifest_path = directory / 'review.json'
        manifest_path.write_text(json.dumps(manifest))
        evidence = directory / 'evidence.json'
        arguments = ['install-test-worker-admission.py', '--reviewed-manifest', str(manifest_path),
                     '--accept-existing-main', '--evidence', str(evidence)]
        calls = []
        def command(args, data=None):
            calls.append(args)
            if args[0] == 'git': return b'main\n'
            if args[:2] == ['docker', 'inspect']: return b'{"Pid":11,"StartedAt":"unchanged"}'
            if args[:2] == ['docker', 'exec']: return ('\n'.join(installer.EXPECTED_CORE) + '\n').encode()
            raise AssertionError('unexpected synthetic command')
        return manifest_path, evidence, arguments, calls, command

    def test_every_installed_artifact_and_installer_must_match_before_docker_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path, evidence, args, calls, command = self.fixture(Path(temporary))
            manifest = json.loads(manifest_path.read_text())
            manifest['files']['kandev-agent-docker-operations.py'] = '0' * 64
            manifest_path.write_text(json.dumps(manifest))
            with mock.patch.object(sys, 'argv', args), mock.patch.object(installer, 'command', side_effect=command), \
                 mock.patch.object(installer, 'container') as container:
                with self.assertRaises(RuntimeError): installer.main()
                container.assert_not_called()
                self.assertTrue(all(call[0] == 'git' for call in calls))
                self.assertFalse(evidence.exists())

    def test_unqualified_core_binary_hash_denies_before_any_install_or_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest, evidence, args, calls, normal = self.fixture(Path(temporary))
            def wrong_core(command, data=None):
                if command[:2] == ['docker', 'exec']:
                    return b'unqualified-core-hash\n'
                return normal(command, data)
            with mock.patch.object(sys, 'argv', args), mock.patch.object(installer, 'command', side_effect=wrong_core), \
                 mock.patch.object(installer, 'container') as container:
                with self.assertRaises(RuntimeError): installer.main()
                container.assert_not_called()
                self.assertFalse(evidence.exists())

    def test_install_and_unknown_acceptance_are_journaled_without_replay(self):
        for unknown in (False, True):
            with self.subTest(unknown=unknown), tempfile.TemporaryDirectory() as temporary:
                manifest, evidence, args, calls, command = self.fixture(Path(temporary))
                stages = []
                def container(code, value, user):
                    stages.append(code)
                    current = json.loads(evidence.read_text())
                    if code == installer.INSTALL:
                        self.assertEqual(current['state'], 'INSTALLING_LOCAL_SCRIPTS')
                        self.assertTrue(current['backup_location'].endswith(current['operation_id']))
                        return {'installed': True}
                    if code == installer.COLLECT:
                        return {'binding': {'owner': installer.EXPECTED}, 'guard_state_hidden': True, 'native_probe_run': False}
                    if code == installer.ACCEPT:
                        self.assertEqual(current['state'], 'ACCEPTANCE_COMMIT_REQUESTED')
                        if unknown: raise RuntimeError('synthetic lost acceptance response')
                        return {'acceptance_id': 'synthetic-acceptance'}
                    raise AssertionError('unexpected operator phase')
                with mock.patch.object(sys, 'argv', args), mock.patch.object(installer, 'command', side_effect=command), \
                     mock.patch.object(installer, 'container', side_effect=container), mock.patch('builtins.print'):
                    if unknown:
                        with self.assertRaises(RuntimeError): installer.main()
                    else:
                        installer.main()
                result = json.loads(evidence.read_text())
                self.assertEqual(stages.count(installer.ACCEPT), 1)
                self.assertFalse(result['native_caller_qualified'])
                if unknown:
                    self.assertEqual(result['state'], 'FAILED_OR_UNKNOWN_DO_NOT_REPLAY')
                    self.assertEqual(result['failed_or_unknown_stage'], 'ACCEPTANCE_COMMIT_REQUESTED')
                else:
                    self.assertEqual(result['state'], 'EXACT_RUNTIME_ACCEPTED_NATIVE_PROBE_PENDING')
                    self.assertTrue(result['core_unchanged'])

    def test_container_security_checks_survive_python_optimization(self):
        for source in (installer.INSTALL, installer.COLLECT, installer.ACCEPT):
            tree = ast.parse(source)
            self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
            compile(source, '<isolated-maintenance>', 'exec', optimize=2)


if __name__ == '__main__':
    unittest.main()
