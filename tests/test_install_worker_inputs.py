#!/usr/bin/env python3
"""Synthetic v4 installer checkpoints and policy helper acceptance, no engine."""
import ast
from contextlib import redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('input_install', ROOT / 'scripts/install-test-worker-inputs.py')
installer = importlib.util.module_from_spec(spec); spec.loader.exec_module(installer)
base = installer.reviewed_base((ROOT / 'scripts' / installer.BASE_INSTALLER).read_bytes())


class InstallTests(unittest.TestCase):
    def fixture(self, root):
        (root / 'scripts').mkdir(); (root / 'docs/test-worker-evidence').mkdir(parents=True)
        names = (*installer.FILES, installer.BASE_INSTALLER, 'install-test-worker-inputs.py')
        for name in names: (root / 'scripts' / name).write_bytes((ROOT / 'scripts' / name).read_bytes())
        policy = (ROOT / 'docs/test-worker-evidence' / installer.POLICY_NAME).read_bytes()
        (root / 'docs/test-worker-evidence' / installer.POLICY_NAME).write_bytes(policy)
        hashes = {name: hashlib.sha256((root / 'scripts' / name).read_bytes()).hexdigest() for name in names}
        hashes[installer.POLICY_NAME] = hashlib.sha256(policy).hexdigest()
        manifest = root / 'review.json'; manifest.write_text(json.dumps({'version': 4, 'files': hashes}))
        evidence = root / 'evidence.json'
        args = ['installer', '--reviewed-manifest', str(manifest), '--accept-existing-main', '--evidence', str(evidence)]
        def command(args, data=None):
            if args[0] == 'git': return b'main\n'
            if args[:2] == ['docker', 'inspect']: return b'{"Pid":11,"StartedAt":"unchanged"}'
            if args[:2] == ['docker', 'exec']: return ('\n'.join(base['EXPECTED_CORE']) + '\n').encode()
            raise AssertionError('unexpected synthetic command')
        return args, evidence, manifest, command

    def test_all_captured_hashes_must_match_before_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); args, evidence, manifest, command = self.fixture(root)
            value = json.loads(manifest.read_text()); value['files'][installer.POLICY_NAME] = '0' * 64
            manifest.write_text(json.dumps(value))
            with mock.patch.object(installer, 'ROOT', root), mock.patch.object(sys, 'argv', args), \
                 mock.patch.object(installer, 'reviewed_base') as load, self.assertRaises(RuntimeError):
                installer.install('synthetic-lock')
            load.assert_not_called(); self.assertFalse(evidence.exists())

    def test_checkpoint_order_and_lost_acceptance_are_never_replayed(self):
        for fail in (None, 'disable', 'install', 'enable', 'identity', 'accept'):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); args, evidence, _manifest, command = self.fixture(root)
                phases = []
                def container(code, value, user):
                    state = json.loads(evidence.read_text())['state']
                    if code == installer.GATE:
                        self.assertEqual(state, 'DISABLE_POLICY_REQUESTED'); phases.append('disable')
                        checkpoint = json.loads(evidence.read_text())
                        self.assertEqual(checkpoint['policy_disposition'], 'DISABLE_REQUESTED_OUTCOME_UNKNOWN')
                        self.assertTrue(checkpoint['policy_backup'].endswith(checkpoint['operation_id'] + '/before.json'))
                        if fail == 'disable': raise RuntimeError('synthetic unknown disable')
                        return {'disabled_policy_sha256': 'd' * 64}
                    if code == installer.OBSERVE:
                        phases.append('observe'); return {'observed_noncleaned_jobs': [], 'atomic_admission_quiescence_claimed': False}
                    if code == base['INSTALL']:
                        self.assertEqual(state, 'INSTALLING_REVIEWED_CONTROLS'); phases.append('install')
                        if fail == 'install': raise RuntimeError('synthetic unknown install')
                        return {'installed': True}
                    if code == base['COLLECT']:
                        phases.append('collect')
                        owner = {**base['EXPECTED'], 'execution_id': 'changed'} if fail == 'identity' and 'enable' in phases else base['EXPECTED']
                        return {'binding': {'owner': owner}, 'guard_state_hidden': True, 'native_probe_run': False}
                    if code == installer.ENABLE:
                        self.assertEqual(state, 'ENABLE_REVIEWED_POLICY_REQUESTED'); phases.append('enable')
                        if fail == 'enable': raise RuntimeError('synthetic unknown enable')
                        return {'enabled_policy_sha256': 'e' * 64}
                    if code == installer.acceptance_v4(base['ACCEPT']):
                        self.assertEqual(state, 'EXPLICIT_GENERATION4_ACCEPTANCE_REQUESTED'); phases.append('accept')
                        if fail == 'accept': raise RuntimeError('synthetic unknown acceptance')
                        return {'acceptance_id': 'synthetic-acceptance'}
                    raise AssertionError('unexpected phase')
                namespace = {**base, 'container': container, 'command': command}
                with mock.patch.object(installer, 'ROOT', root), mock.patch.object(sys, 'argv', args), \
                     mock.patch.object(installer, 'reviewed_base', return_value=namespace), mock.patch('builtins.print'):
                    if fail:
                        with self.assertRaises(RuntimeError): installer.install('synthetic-lock')
                    else: installer.install('synthetic-lock')
                result = json.loads(evidence.read_text())
                self.assertEqual(phases.count('disable'), 1)
                self.assertEqual(phases.count('install'), 0 if fail == 'disable' else 1)
                self.assertFalse(result['native_product_tests_run']); self.assertFalse(result['native_probe_run'])
                if fail:
                    self.assertEqual(result['state'], 'FAILED_OR_UNKNOWN_NO_AUTOMATIC_REPLAY')
                    self.assertFalse((root / '.local-test-workers/registry.json').exists())
                else:
                    self.assertEqual(result['state'], 'INSTALLED_ACTIVATED_NATIVE_REVISION4_QUALIFICATION_PENDING')
                    self.assertTrue(result['core_unchanged'])
                    self.assertEqual(phases, ['collect', 'disable', 'observe', 'install', 'collect', 'enable', 'collect', 'collect', 'accept'])
                self.assertEqual(phases.count('accept'), 1 if fail in (None, 'accept') else 0)
                if fail in ('disable', 'install'): self.assertNotIn('enable', phases)

    def test_wrong_core_provenance_denies_before_policy_or_control_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); args, evidence, _manifest, command = self.fixture(root)
            def wrong(args, data=None):
                return b'wrong-core\n' if args[:2] == ['docker', 'exec'] else command(args, data)
            container = mock.Mock()
            namespace = {**base, 'command': wrong, 'container': container}
            with mock.patch.object(installer, 'ROOT', root), mock.patch.object(sys, 'argv', args), \
                 mock.patch.object(installer, 'reviewed_base', return_value=namespace), self.assertRaises(RuntimeError):
                installer.install('synthetic-lock')
            container.assert_not_called(); self.assertFalse(evidence.exists())

    def test_existing_journal_cannot_be_overwritten_or_replayed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);args,evidence,_manifest,command=self.fixture(root)
            evidence.write_bytes(b'prior unknown outcome retained')
            container=mock.Mock();namespace={**base,'command':command,'container':container}
            with mock.patch.object(installer,'ROOT',root),mock.patch.object(sys,'argv',args), \
                 mock.patch.object(installer,'reviewed_base',return_value=namespace),self.assertRaises(FileExistsError):
                installer.install('synthetic-lock')
            self.assertEqual(evidence.read_bytes(),b'prior unknown outcome retained');container.assert_not_called()

    def test_shared_deployment_lock_is_nonblocking_and_exclusive(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(os.environ, {
                'KANDEV_DEPLOY_LOCK': str(Path(temporary) / 'safe-deploy.lock')}):
            with installer.deployment_lock():
                with self.assertRaises(BlockingIOError):
                    with installer.deployment_lock(): self.fail('concurrent installer entered')
            with installer.deployment_lock(): pass

    def test_acceptance_v4_is_exact_versioned_exclusive_and_old_receipt_preserved(self):
        code = installer.acceptance_v4(base['ACCEPT'])
        self.assertIn("record={'version':4", code); self.assertIn(".hexdigest()+'.v4.json')", code)
        self.assertIn('os.O_EXCL', code)
        self.assertEqual(base['ACCEPT'].count(".hexdigest()+'.json')"), 1)
        with self.assertRaises(RuntimeError): installer.acceptance_v4(base['ACCEPT'] + base['ACCEPT'])
        for helper in (installer.GATE, installer.OBSERVE, installer.ENABLE, code):
            self.assertFalse(any(isinstance(n, ast.Assert) for n in ast.walk(ast.parse(helper))))
            compile(helper, '<synthetic-helper>', 'exec', optimize=2)

    def run_helper(self, code, value, root):
        code = code.replace('/etc/kandev/test-workers.json', str(root / 'policy.json'))
        code = code.replace('/data/test-workers/policy-upgrades', str(root / 'policy-upgrades'))
        original = os.fstat
        def owned(fd):
            info = list(original(fd)); info[4] = 0; return os.stat_result(info)
        output = io.StringIO()
        with mock.patch.object(sys, 'stdin', io.StringIO(json.dumps(value))), \
             mock.patch.object(os, 'fstat', side_effect=owned), redirect_stdout(output):
            exec(compile(code, '<synthetic-policy-helper>', 'exec'), {})
        return json.loads(output.getvalue())

    def test_disabled_policy_publication_and_exact_enable_compare_and_swap(self):
        desired = (ROOT / 'docs/test-worker-evidence' / installer.POLICY_NAME).read_bytes()
        current = json.loads(desired)
        for key in list(current['approved_images']):
            if '8.4.11' in key or '0.12.0' in key: del current['approved_images'][key]
        old = (json.dumps(current, indent=2, sort_keys=True) + '\n').encode()
        import base64
        value = {'operation_id': 'synthetic-upgrade', 'expected_prior_sha256': hashlib.sha256(old).hexdigest(),
                 'policy_bytes': base64.b64encode(desired).decode(), 'policy_sha256': hashlib.sha256(desired).hexdigest()}
        for change in (None, 'quota', 'old-pin'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); path = root / 'policy.json'; path.write_bytes(old); path.chmod(0o444)
                request = copy.deepcopy(value)
                if change:
                    policy = json.loads(desired)
                    if change == 'quota': policy['max_workers'] = 3
                    else: policy['approved_images'][next(iter(current['approved_images']))] = 'sha256:' + '0' * 64
                    raw = json.dumps(policy).encode(); request.update(policy_bytes=base64.b64encode(raw).decode(), policy_sha256=hashlib.sha256(raw).hexdigest())
                    with self.assertRaises(RuntimeError): self.run_helper(installer.GATE, request, root)
                    self.assertEqual(path.read_bytes(), old); continue
                receipt = self.run_helper(installer.GATE, request, root)
                self.assertFalse(json.loads(path.read_bytes())['enabled'])
                self.assertEqual((root / 'policy-upgrades/synthetic-upgrade/before.json').read_bytes(), old)
                with self.assertRaises(RuntimeError):
                    self.run_helper(installer.ENABLE, {**request, 'disabled_policy_sha256': '0' * 64}, root)
                self.assertFalse(json.loads(path.read_bytes())['enabled'])
                self.run_helper(installer.ENABLE, {**request, **receipt}, root)
                self.assertEqual(path.read_bytes(), desired)


if __name__ == '__main__': unittest.main()
