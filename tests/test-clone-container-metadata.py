#!/usr/bin/env python3
"""Private real wrapper/client/parser and native formatter source qualification."""
import hashlib
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

spec = importlib.util.spec_from_file_location('legacy_capacity', '/tmp/legacy-capacity.py')
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
DENIAL = 'kandev-agent-docker: CONTAINER_METADATA_DENIED\n'

class MembershipEngine(legacy.EngineHandler):
    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path != '/v1.45/containers/json':
            return super().do_GET()
        self.server.calls.append(('GET', self.path))
        query = parse_qs(parts.query)
        filters = json.loads(query['filters'][0])
        assert set(filters) == {'id', 'label'} and len(filters['id']) == 1 and len(filters['label']) == 2
        # Native Docker's API1.45 encoder uses a bool-map filter set. Accept
        # the documented array form too, retaining exact values/counts.
        for key, values in list(filters.items()):
            if isinstance(values, dict):
                assert all(value is True for value in values.values())
                filters[key] = list(values)
            assert isinstance(filters[key], list)
        identity = filters['id'][0]
        assert len(identity) == 64 and all(c in '0123456789abcdef' for c in identity)
        rows = []
        for info in self.server.records.values():
            labels = info['Config']['Labels']
            if info['Id'] != identity or any(labels.get(k) != v for k, v in (x.split('=', 1) for x in filters['label'])):
                continue
            rows.append({'Id': info['Id'], 'Names': ['/fixture'], 'Labels': labels, 'State': 'running'})
        data = json.dumps(rows).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers(); self.wfile.write(data)

legacy.EngineHandler = MembershipEngine

class CloneTests(legacy.CapacityTests):
    def setUp(self):
        super().setUp()
        self.after_membership = None
        self.after_projection = None
        self.inject_membership = None
        self.inject_projection = None

    def native_formatter(self, args, cwd, **kwargs):
        if args[1] != 'ps':
            result = super().native_formatter(args, cwd, **kwargs)
            if self.inject_projection is not None:
                result = self.inject_projection
            if self.after_projection:
                hook, self.after_projection = self.after_projection, None; hook()
            return result
        self.commands.append(args)
        self.assertEqual(args[:6], [legacy.broker.DOCKER_BIN, 'ps', '--all', '--no-trunc', '--format', '{{.ID}}'])
        self.assertEqual(kwargs, {'timeout': 5, 'max_output': 256})
        env = {'PATH': '/usr/bin:/bin', 'DOCKER_HOST': 'unix://' + str(self.base / 'engine.sock'),
               'DOCKER_API_VERSION': '1.45', 'DOCKER_CONFIG': str(self.base / 'empty-config')}
        result = subprocess.run(['/usr/bin/docker', *args[1:]], cwd=cwd, env=env,
                                capture_output=True, text=True, timeout=10)
        answer = (result.returncode, result.stdout, result.stderr)
        if self.inject_membership is not None:
            answer = self.inject_membership
        if self.after_membership:
            hook, self.after_membership = self.after_membership, None; hook()
        return answer

    def strict(self, project=legacy.PROJECT, identity=legacy.OWN, cwd=None, extra=()):
        return subprocess.run(['/usr/local/bin/docker', 'kandev', 'container-metadata', project, identity, *extra],
                              cwd=cwd or self.clone, env=dict(self.env), input='', capture_output=True,
                              text=True, timeout=20)

    def denied(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))

    def inspect_calls(self):
        return [a for a in self.commands if a[1] == 'inspect']

    def test_clone_original_positive_and_registered_sibling_denied(self):
        self.assert_projection(self.strict())
        self.assertEqual(len(self.inspect_calls()), 1)
        self.assertTrue(all('--format' in a for a in self.commands))
        self.commands.clear()
        self.denied(self.strict(legacy.SIBLING_PROJECT, legacy.SIBLING))
        self.assertEqual(self.commands, [])

    def test_clone_foreign_unknown_and_wrong_service_have_no_inspect(self):
        for identity in (legacy.FOREIGN, legacy.OTHER_TASK, legacy.OUTSIDE_CLONE, legacy.UNKNOWN):
            self.denied(self.strict(identity=identity))
        self.engine.records[legacy.OWN]['Config']['Labels']['com.docker.compose.service'] = 'unknown'
        self.denied(self.strict())
        self.assertEqual(self.inspect_calls(), [])
        self.assertTrue(all(a[1] == 'ps' and 'id=' in ' '.join(a) for a in self.commands))
        self.assertEqual(self.protected_bytes(), self.before)

    def test_clone_same_protected_inputs_two_engine_worlds_need_membership_observation(self):
        # Counterexample for the FULL literal contract, not a zero-Engine pass:
        # models/claims/cwd/request are identical; only private Engine existence
        # changes. A genuine positive cannot be distinguished offline from the
        # now-unknown full ID using those protected records alone.
        before = self.protected_bytes()
        self.assert_projection(self.strict())
        self.assertEqual(self.protected_bytes(), before)
        self.engine.records.pop(legacy.OWN)
        self.commands.clear(); self.engine.calls.clear()
        self.denied(self.strict())
        self.assertEqual(self.protected_bytes(), before)
        self.assertTrue(self.commands)
        self.assertTrue(all(args[1] == 'ps' for args in self.commands))
        self.assertTrue(self.engine.calls)
        self.assertTrue(any(method == 'GET' and urlsplit(path).path == '/v1.45/containers/json'
                            for method, path in self.engine.calls))
        self.assertTrue(all((method == 'GET' and urlsplit(path).path == '/v1.45/containers/json')
                            or (method == 'HEAD' and path == '/_ping')
                            for method, path in self.engine.calls))
        self.assertEqual(self.inspect_calls(), [])
        # The existing audit is an operation decision, not a container-ID map.
        audit = [json.loads(line) for line in (self.base / 'audit.jsonl').read_text().splitlines()]
        self.assertTrue(audit)
        self.assertTrue(all('container_id' not in row and 'service' not in row for row in audit))

    def test_clone_unregistered_and_ambiguous_nested_cwd_denied_before_engine(self):
        nested = self.root / 'nested'; nested.mkdir()
        self.denied(self.strict(cwd=nested))
        self.denied(self.strict(legacy.SIBLING_PROJECT, legacy.SIBLING, cwd=self.sibling))
        self.assertEqual(self.commands, [])

    def test_clone_unique_exact_nested_registration_can_identify_its_own_clone(self):
        # Remove only the synthetic ancestor registration. No real cleanup.
        legacy.broker.model_path(self.root, legacy.PROJECT).unlink()
        self.before = self.protected_bytes()
        self.assert_projection(self.strict(legacy.SIBLING_PROJECT, legacy.SIBLING, cwd=self.sibling),
                               legacy.SIBLING, legacy.SIBLING_PROJECT)

    def test_clone_malformed_duplicate_multiple_and_wrong_type_denied_before_engine(self):
        for identity in ('', 'a' * 63, 'a' * 65, 'A' * 64, 'sha256:' + legacy.OWN, 'db', legacy.OWN + '\n'):
            self.denied(self.strict(identity=identity))
        self.denied(self.strict(extra=[legacy.OWN]))
        self.denied(self.strict(extra=['--type', 'image']))
        self.denied(self.strict(project='unregistered'))
        self.assertEqual(self.commands, [])

    def test_clone_environment_project_cannot_repin_scope(self):
        self.env['COMPOSE_PROJECT_NAME'] = 'kd_other_task'
        self.assert_projection(self.strict())
        self.commands.clear()
        self.denied(self.strict('kd_other_task', legacy.OTHER_TASK))
        self.assertEqual(self.commands, [])

    def test_clone_wrong_immutable_claim_and_duplicate_model_fail_before_engine(self):
        path = legacy.broker.project_claim_path(legacy.PROJECT)
        saved = path.read_bytes()
        obj = json.loads(saved); obj['cwd'] = str(self.sibling); path.write_text(json.dumps(obj))
        self.denied(self.strict()); self.assertEqual(self.commands, [])
        path.write_bytes(saved)
        model = legacy.broker.model_path(self.root, legacy.PROJECT)
        (model.parent / 'duplicate.json').write_bytes(model.read_bytes())
        self.denied(self.strict()); self.assertEqual(self.commands, [])

    def test_clone_symlink_or_hardlink_registration_cannot_authorize(self):
        path = legacy.broker.model_path(self.root, legacy.PROJECT)
        saved = path.read_bytes(); alias = self.base / 'private-model.json'; alias.write_bytes(saved)
        path.unlink(); path.symlink_to(alias)
        self.denied(self.strict()); self.assertEqual(self.commands, [])
        path.unlink(); os.link(alias, path)
        self.denied(self.strict()); self.assertEqual(self.commands, [])

    def test_clone_model_drift_after_membership_stops_before_inspect(self):
        path = legacy.broker.model_path(self.root, legacy.PROJECT)
        def drift():
            data = json.loads(path.read_text()); data['model']['services']['db']['read_only'] = True
            path.write_text(json.dumps(data))
        self.after_membership = drift
        self.denied(self.strict()); self.assertEqual(self.inspect_calls(), [])

    def test_clone_claim_drift_during_projection_never_returns_data(self):
        path = legacy.broker.project_claim_path(legacy.PROJECT)
        def drift():
            data = json.loads(path.read_text()); data['project'] = 'changed'; path.write_text(json.dumps(data))
        self.after_projection = drift
        self.denied(self.strict()); self.assertEqual(len(self.inspect_calls()), 1)

    def test_clone_filtered_membership_must_return_one_exact_identity(self):
        for output in (legacy.OWN + '\n' + legacy.OWN + '\n', legacy.FOREIGN + '\n', legacy.OWN[:12] + '\n'):
            self.commands.clear(); self.inject_membership = (0, output, '')
            self.denied(self.strict()); self.assertEqual(self.inspect_calls(), [])

    def test_clone_metadata_identity_private_fields_and_overflow_fail_closed(self):
        valid = json.loads(self.strict().stdout)
        bad = []
        for key, value in [('Id', legacy.FOREIGN), ('ComposeProject', legacy.SIBLING_PROJECT),
                           ('ComposeService', 'wrong'), ('Image', legacy.FOREIGN)]:
            data = copy.deepcopy(valid); data[key] = value; bad.append(data)
        for key, value in [('Config', {'User': '1000:999', 'Env': ['CANARY_PRIVATE']}),
                           ('HostConfig', {**valid['HostConfig'], 'NanoCpus': False}),
                           ('HostConfig', {**valid['HostConfig'], 'Memory': -1}),
                           ('State', {**valid['State'], 'Running': 1}),
                           ('State', {**valid['State'], 'ExitCode': True}),
                           ('Networks', [{'Name': 'fixture', 'NetworkID': 'x', 'Source': 'CANARY_PRIVATE'}]),
                           ('Mounts', [{**valid['Mounts'][0], 'Source': 'CANARY_PRIVATE'}]),
                           ('Ports', {'3306/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '123', 'Secret': 'CANARY_PRIVATE'}]})]:
            data = copy.deepcopy(valid); data[key] = value; bad.append(data)
        for data in bad:
            self.inject_projection = (0, json.dumps(data), '')
            self.denied(self.strict())
        self.inject_projection = (0, ' ' * 65537, '')
        self.denied(self.strict())
        self.inject_projection = (1, '', 'CANARY_PRIVATE failure')
        self.denied(self.strict())

    def test_clone_registration_custody_and_service_budget_fail_before_engine(self):
        path = legacy.broker.model_path(self.root, legacy.PROJECT)
        path.chmod(0o620)
        self.denied(self.strict()); self.assertEqual(self.commands, [])
        path.chmod(0o600)
        actual = path.stat(); original = os.fstat
        def wrong_uid(fd):
            info = original(fd)
            if (info.st_dev, info.st_ino) == (actual.st_dev, actual.st_ino):
                fields = {key: getattr(info, key) for key in ('st_mode', 'st_uid', 'st_nlink')}
                fields['st_uid'] += 1
                return SimpleNamespace(**fields)
            return info
        with mock.patch.object(os, 'fstat', side_effect=wrong_uid):
            self.denied(self.strict()); self.assertEqual(self.commands, [])
        saved = path.read_bytes()
        path.unlink(); path.mkdir()
        self.denied(self.strict()); self.assertEqual(self.commands, [])
        path.rmdir(); path.write_bytes(saved); path.chmod(0o600)
        record = json.loads(saved)
        record['model']['services'] = {('service'+str(i)): {} for i in range(17)}
        path.write_text(json.dumps(record))
        self.denied(self.strict()); self.assertEqual(self.commands, [])

    def test_clone_control_directory_mode_and_directory_replacement_denied(self):
        control = legacy.broker.MODEL_DIR / 'projects'
        control.chmod(0o777)
        self.denied(self.strict()); self.assertEqual(self.commands, [])
        control.chmod(0o755)
        def swap():
            renamed = self.base / 'old-root'
            self.root.rename(renamed); self.root.mkdir()
        self.after_membership = swap
        self.denied(self.strict()); self.assertEqual(self.inspect_calls(), [])

    def test_clone_optional_null_zero_and_terminal_metadata_preserved(self):
        info = self.engine.records[legacy.OWN]
        info['HostConfig'].update(NanoCpus=0, Memory=0, PidsLimit=None)
        info['State'].update(Status='exited', Running=False, ExitCode=137, OOMKilled=True)
        info['NetworkSettings'] = {'Networks': {}, 'Ports': None}; info['Mounts'] = []
        result = self.strict(); self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data['HostConfig']['NanoCpus'], data['HostConfig']['Memory'], data['HostConfig']['PidsLimit']), (0, 0, None))
        self.assertEqual(data['State'], info['State'])
        self.assertEqual((data['Networks'], data['Mounts'], data['Ports']), ([], [], None))
        self.assertEqual(self.protected_bytes(), self.before)

    def test_clone_wrong_project_label_is_denied_before_inspect(self):
        self.engine.records[legacy.OWN]['Config']['Labels']['com.docker.compose.project'] = legacy.SIBLING_PROJECT
        self.denied(self.strict()); self.assertEqual(self.inspect_calls(), [])

class PreEngineContractTests(CloneTests):
    """Literal requested boundary: a failure here is not a bounded-route pass."""

    def strict_denial_without_engine(self, identity):
        # Establish that the genuine positive is reachable with the same
        # source, immutable fixture claims and actual native formatter.
        self.assert_projection(self.strict())
        self.commands.clear(); self.engine.calls.clear()
        self.denied(self.strict(identity=identity))
        self.assertEqual(self.protected_bytes(), self.before)
        self.assertEqual(self.engine.calls, [], 'literal contract forbids Engine reads before this denial')
        self.assertEqual(self.commands, [])

    def test_unknown_before_any_engine_metadata(self):
        self.strict_denial_without_engine(legacy.UNKNOWN)

    def test_foreign_before_any_engine_metadata(self):
        self.strict_denial_without_engine(legacy.OTHER_TASK)

    def test_wrong_service_before_any_engine_metadata(self):
        self.assert_projection(self.strict())
        self.engine.records[legacy.OWN]['Config']['Labels']['com.docker.compose.service'] = 'unknown'
        self.commands.clear(); self.engine.calls.clear()
        self.denied(self.strict())
        self.assertEqual(self.protected_bytes(), self.before)
        self.assertEqual(self.engine.calls, [], 'literal contract forbids Engine reads before this denial')
        self.assertEqual(self.commands, [])


if __name__ == '__main__':
    print(json.dumps({'candidate_operations_sha256': hashlib.sha256(Path('/usr/local/bin/kandev-agent-docker-operations.py').read_bytes()).hexdigest(),
                     'legacy_cases_retained': 15, 'real_engine_calls': 0, 'owner_operations': 0}), flush=True)
    if sys.argv[1:] == ['--strict-pre-engine-contract']:
        suite = unittest.TestSuite(PreEngineContractTests(name) for name in sorted(PreEngineContractTests.__dict__)
                                  if name.startswith('test_'))
    else:
        assert sys.argv[1:] in ([], ['--legacy-only'])
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(legacy.CapacityTests))
        if not sys.argv[1:]:
            for name in sorted(CloneTests.__dict__):
                if name.startswith('test_clone_'): suite.addTest(CloneTests(name))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
