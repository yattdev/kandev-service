#!/usr/bin/env python3
"""Recorded-subset qualification, never a live grant or owner operation."""
from contextlib import redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest import mock

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

strict = load('strict_capacity', '/tmp/strict-capacity.py')
legacy = strict.legacy
issuer = load('preview_issuer', '/tmp/preview-issuer.py')

class AttestedTests(strict.CloneTests):
    def native_formatter(self, args, cwd, **kwargs):
        wrapper = '{"Metadata":' + legacy.TEMPLATE + ',"StartedAt":{{json .State.StartedAt}}}'
        self.assertEqual(args[1], 'inspect', 'attested route cannot list or look up unknown IDs')
        self.assertEqual(args[4:6], ['--format', wrapper])
        # Preserve the original native formatter fixture's closed argv checks,
        # with the new fixed internal boot wrapper instead of caller formatting.
        with mock.patch.object(legacy, 'TEMPLATE', wrapper):
            result = legacy.CapacityTests.native_formatter(self, args, cwd, **kwargs)
        if self.inject_projection is not None:
            result = self.inject_projection
        if self.after_projection:
            hook, self.after_projection = self.after_projection, None; hook()
        return result

    def setUp(self):
        super().setUp()
        self.state = Path('/run/kandev-task-preview')
        self.assertFalse(self.state.exists())
        self.addCleanup(lambda: shutil.rmtree(self.state) if self.state.exists() else None)
        info = self.engine.records[legacy.OWN]
        info['State']['StartedAt'] = '2023-01-01T00:00:00.123456789Z'
        info['NetworkSettings']['Ports'] = {'3306/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '41234'}]}
        model = legacy.broker.model_path(self.root, legacy.PROJECT)
        template = json.loads(Path('/tmp/preview-template.json').read_text())
        template.update(id='00000000-0000-0000-0000-000000000001',
                        approval_id='00000000-0000-0000-0000-000000000002',
                        environment_id='00000000-0000-0000-0000-000000000003',
                        task_id='00000000-0000-0000-0000-000000000004',
                        workspace_id='00000000-0000-0000-0000-000000000005',
                        main_origin='https://main.fixture.invalid',
                        preview_origin='https://preview.fixture.invalid:41235',
                        listen_address='127.0.0.1:41235', task_root=str(self.root), cwd=str(self.clone),
                        project=legacy.PROJECT, service='db', container_id=legacy.OWN,
                        image_id=info['Image'], container_port=3306, host_port=41234,
                        model_sha256=hashlib.sha256(model.read_bytes()).hexdigest())
        source = self.base / 'synthetic-reviewed-preview.json'; source.write_text(json.dumps(template))
        # Real issuer function and real native formatter, with ONLY its Engine
        # socket replaced by the private fake API. No actual daemon is reachable.
        def native(args, **kwargs):
            self.assertEqual(args[:5], ['/usr/bin/docker', 'inspect', '--type', 'container', '--format'])
            self.assertEqual(args[-1], legacy.OWN)
            self.assertEqual(kwargs['env']['DOCKER_HOST'], 'unix:///var/run/docker.sock')
            env = {'PATH': '/usr/bin:/bin', 'DOCKER_HOST': 'unix://' + str(self.base / 'engine.sock'),
                   'DOCKER_API_VERSION': '1.45', 'DOCKER_CONFIG': str(self.base / 'empty-config')}
            result = subprocess.run(args, env=env, cwd=self.clone, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        with mock.patch.object(issuer.subprocess, 'check_output', native), redirect_stdout(io.StringIO()):
            issuer.issue(source, self.state, legacy.broker.MODEL_DIR)
        self.manifest = self.state / 'manifest.json'
        self.original_record = json.loads(self.manifest.read_text())
        self.engine.calls.clear(); self.commands.clear()

    def strict(self, project=legacy.PROJECT, identity=legacy.OWN, cwd=None, extra=()):
        return subprocess.run(['/usr/local/bin/docker', 'kandev', 'container-metadata-attested', project, identity, *extra],
                              cwd=cwd or self.clone, env=dict(self.env), input='', capture_output=True,
                              text=True, timeout=20)

    def record(self, **changes):
        value = copy.deepcopy(self.original_record); value.update(changes)
        self.manifest.write_text(json.dumps(value)); self.manifest.chmod(0o600)

    def assert_no_engine(self, result):
        self.denied(result); self.assertEqual(self.commands, []); self.assertEqual(self.engine.calls, [])

    def test_attested_actual_issuer_positive_closed_projection_without_membership_listing(self):
        seen = []
        native_open = os.open
        def opened(path, *args, **kwargs):
            seen.append(str(path)); return native_open(path, *args, **kwargs)
        with mock.patch.object(os, 'open', opened):
            result = self.strict()
        self.assert_projection(result)
        self.assertEqual(len(self.inspect_calls()), 1)
        self.assertTrue(all(args[1] == 'inspect' for args in self.commands))
        self.assertTrue(all(not path.endswith('/key') and not path.endswith('/login.json') for path in seen))
        data = json.loads(result.stdout)
        self.assertNotIn('StartedAt', data); self.assertNotIn('Metadata', data)
        self.assertEqual(self.protected_bytes(), self.before)
        self.assertEqual(json.loads(self.manifest.read_text()), self.original_record)

    def test_attested_unknown_foreign_sibling_and_wrong_type_deny_before_engine(self):
        for identity in (legacy.UNKNOWN, legacy.FOREIGN, legacy.OTHER_TASK, legacy.SIBLING, 'sha256:' + legacy.OWN):
            self.assert_no_engine(self.strict(identity=identity))
        self.assert_no_engine(self.strict(legacy.SIBLING_PROJECT, legacy.SIBLING, cwd=self.sibling))
        self.assert_no_engine(self.strict(extra=(legacy.OWN,)))

    def test_attested_old_uninstalled_prototype_spelling_is_not_exposed(self):
        result = subprocess.run(['/usr/local/bin/docker', 'kandev', 'container-metadata', legacy.PROJECT, legacy.OWN],
                                cwd=self.clone, env=dict(self.env), capture_output=True, text=True, timeout=20)
        self.assertEqual((result.returncode, result.stdout), (78, ''))
        self.assertIn('unsupported', result.stderr)
        self.assertEqual((self.commands, self.engine.calls), ([], []))

    def test_attested_other_authenticated_task_cannot_inherit_record_identity(self):
        root = self.base / 'other-task'
        self.env.update(KANDEV_AGENT_DOCKER_ROOT=str(root),
                        KANDEV_AGENT_DOCKER_TOKEN=legacy.broker.expected_token(self.key, root),
                        COMPOSE_PROJECT_NAME='kd_other_task')
        self.assert_no_engine(self.strict(project='kd_other_task', identity=legacy.OTHER_TASK, cwd=root))

    def test_attested_model_service_and_identity_record_mismatches_deny_before_engine(self):
        changes = [{'task_root': str(self.base)}, {'cwd': str(self.sibling)}, {'project': legacy.SIBLING_PROJECT},
                   {'service': 'missing'}, {'container_id': legacy.UNKNOWN}, {'model_sha256': '0' * 64},
                   {'model_path': '/never-open-this-path'}, {'claim_path': '/never-open-this-path'},
                   {'image_id': 'image:untyped'}, {'approval_sha256': 'bad'}, {'container_port': True},
                   {'container_started_at': 'not-a-boot'}, {'id': 'not-a-uuid'}]
        for change in changes:
            self.record(**change); self.assert_no_engine(self.strict())
        self.record()

    def test_attested_missing_record_and_revocation_objects_deny_before_engine(self):
        saved = self.manifest.read_bytes(); self.manifest.unlink()
        self.assert_no_engine(self.strict()); self.manifest.write_bytes(saved); self.manifest.chmod(0o600)
        revoked = self.state / 'revoked'
        for kind in ('file', 'directory', 'dangling-link'):
            if kind == 'file': revoked.write_text('revoked')
            elif kind == 'directory': revoked.mkdir()
            else: revoked.symlink_to('/missing-private-fixture')
            self.assert_no_engine(self.strict())
            if kind == 'directory': revoked.rmdir()
            else: revoked.unlink()

    def test_attested_ttl_and_duplicate_json_are_not_valid_proof(self):
        issued = self.original_record['issued_at']
        for change in ({'issued_at': True}, {'expires_at': float('nan')}, {'expires_at': issued + 86401},
                       {'issued_at': issued - 172800, 'expires_at': issued - 86400},
                       {'issued_at': issued + 86400, 'expires_at': issued + 172800}):
            self.record(**change); self.assert_no_engine(self.strict())
        self.record()
        body = self.manifest.read_text()
        self.manifest.write_text('{"container_id":"' + legacy.OWN + '",' + body[1:])
        self.assert_no_engine(self.strict())

    def test_attested_private_record_custody_and_symlinks_fail_closed(self):
        for mode in (0o644, 0o666):
            self.manifest.chmod(mode); self.assert_no_engine(self.strict())
        self.manifest.chmod(0o600)
        self.state.chmod(0o755); self.assert_no_engine(self.strict()); self.state.chmod(0o700)
        backup = self.state / 'saved'; self.manifest.rename(backup); self.manifest.symlink_to(backup)
        self.assert_no_engine(self.strict()); self.manifest.unlink(); backup.rename(self.manifest)
        os.link(self.manifest, backup); self.assert_no_engine(self.strict()); backup.unlink()

    def test_attested_native_boot_image_ports_and_projection_change_never_return_data(self):
        original = copy.deepcopy(self.engine.records[legacy.OWN])
        for target, key, value in [('State', 'StartedAt', '2024-01-01T00:00:00Z'),
                                   ('State', 'Running', False), ('NetworkSettings', 'Ports', {}),
                                   (None, 'Image', 'sha256:' + '9' * 64)]:
            self.engine.records[legacy.OWN] = copy.deepcopy(original)
            (self.engine.records[legacy.OWN] if target is None else self.engine.records[legacy.OWN][target])[key] = value
            self.denied(self.strict())
        self.engine.records[legacy.OWN] = original
        self.inject_projection = (0, '{"Metadata":{},"StartedAt":"wrong","Env":["CANARY"]}', '')
        self.denied(self.strict())

    def test_attested_revocation_or_model_drift_after_inspect_or_audit_denies(self):
        self.after_projection = lambda: (self.state / 'revoked').write_text('revoked')
        self.denied(self.strict()); (self.state / 'revoked').unlink()
        audit = legacy.broker.audit_compose
        def revoked_after_audit(*args, **kwargs):
            audit(*args, **kwargs); (self.state / 'revoked').write_text('revoked')
        with mock.patch.object(legacy.broker, 'audit_compose', revoked_after_audit):
            self.denied(self.strict())
        (self.state / 'revoked').unlink()
        model = legacy.broker.model_path(self.root, legacy.PROJECT)
        self.after_projection = lambda: model.write_text(model.read_text() + ' ')
        self.denied(self.strict())

    def test_attested_expiry_after_native_read_never_returns_projection(self):
        clock = mock.patch.object(legacy.broker.time, 'time', return_value=self.original_record['expires_at'])
        self.addCleanup(clock.stop)
        self.after_projection = clock.start
        self.denied(self.strict())

    def test_attested_optional_zero_null_fields_are_preserved(self):
        info = self.engine.records[legacy.OWN]
        info['HostConfig'].update(NanoCpus=0, Memory=0, PidsLimit=None)
        info['Mounts'] = []; info['NetworkSettings']['Networks'] = {}
        result = self.strict()
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        data = json.loads(result.stdout)
        self.assertEqual((data['HostConfig']['NanoCpus'], data['HostConfig']['Memory'], data['HostConfig']['PidsLimit']), (0, 0, None))
        self.assertEqual((data['Mounts'], data['Networks']), ([], []))
        self.assertNotIn('CANARY_PRIVATE', result.stdout)

if __name__ == '__main__':
    suite = unittest.TestSuite(AttestedTests(name) for name in sorted(AttestedTests.__dict__)
                              if name.startswith('test_attested_'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
