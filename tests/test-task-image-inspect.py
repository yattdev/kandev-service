#!/usr/bin/env python3
"""Source-bound image admission tests: private models and a mocked local engine.

--installed uses installed broker/operations plus actual wrapper/client Unix
framing. No live broker, task, engine image, build, container or network is used.
"""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

INSTALLED = '--installed' in sys.argv
if INSTALLED:
    sys.argv.remove('--installed')
ROOT = Path(__file__).resolve().parents[1]
BROKER = Path('/usr/local/bin/kandev-agent-docker-broker') if INSTALLED else ROOT / 'scripts/kandev-agent-docker-broker'
OPERATIONS = Path('/usr/local/bin/kandev-agent-docker-operations.py') if INSTALLED else ROOT / 'scripts/kandev-agent-docker-operations.py'
loader = importlib.machinery.SourceFileLoader('image_test_broker', str(BROKER))
spec = importlib.util.spec_from_loader(loader.name, loader)
broker = importlib.util.module_from_spec(spec)
loader.exec_module(broker)
operations = runpy.run_path(str(OPERATIONS))
IMAGE_ID = 'sha256:' + 'a' * 64
REGISTRY_DIGEST = 'sha256:' + 'b' * 64
CONTAINER_ID = 'c' * 64


class ImageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='kandev-image-admission-')
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / 'task'
        self.clone = self.root / 'clone'
        self.sibling = self.root / 'sibling'
        self.clone.mkdir(parents=True)
        self.sibling.mkdir()
        for name, value in [('MODEL_DIR', self.base / 'models'), ('COMPOSE_AUDIT_LOG', self.base / 'audit.jsonl')]:
            patch = mock.patch.object(broker, name, value)
            patch.start(); self.addCleanup(patch.stop)
        self.project = 'kd_image_admission_fixture'
        self.tag = self.project + '_app:latest'
        self.model = {'services': {'app': {'image': self.tag, 'build': {'context': str(self.clone)}}}}
        broker.save_scoped_model(self.root, self.clone, self.project, self.model)
        self.calls = []
        self.exists = True
        self.identity = IMAGE_ID
        self.final_identity = IMAGE_ID
        self.bad_identity = False
        self.projection = {'Id': IMAGE_ID, 'RepoDigests': ['fixture.invalid/own@' + REGISTRY_DIGEST],
            'Os': 'linux', 'Architecture': 'amd64', 'Created': '2026-01-01T00:00:00Z',
            'Size': 123, 'Config': {'WorkingDir': '/fixture'}}
        patch = mock.patch.object(broker, 'run_command', side_effect=self.engine)
        patch.start(); self.addCleanup(patch.stop)
        self.op = operations['Operations'](SimpleNamespace(**vars(broker)), self.root, self.clone)
        self.op.original_prefix = []

    def engine(self, args, cwd, **kwargs):
        self.calls.append(args)
        self.assertEqual(args[0], broker.DOCKER_BIN)
        if args[1:3] == ['image', 'inspect']:
            target = args[-1]
            if target == self.tag:
                if not self.exists:
                    return 1, '', 'No such image'
                if args[3:-1] == ['--format', '{{json .Id}}']:
                    return 0, 'not json' if self.bad_identity else json.dumps(self.identity), ''
                # Synthetic legacy Docker shape, matching the captured field
                # categories only. No real capture values enter this fixture.
                return 0, json.dumps([{**self.projection, 'RepoTags': [self.tag],
                    'Config': {**self.projection['Config'], 'Env': ['SYNTHETIC=private'],
                               'Entrypoint': ['synthetic-private'], 'Cmd': ['synthetic-private']},
                    'RootFS': {}, 'Metadata': {}, 'Descriptor': {}, 'Identity': {}, 'Comment': ''}]), ''
            self.assertEqual(target, IMAGE_ID, 'unproven/sibling image reached engine')
            self.assertEqual(args[3], '--format')
            self.assertNotIn('.Env', args[4])
            self.assertNotIn('.Entrypoint', args[4])
            return 0, json.dumps({**self.projection, 'Id': self.final_identity}), ''
        if args[1:4] == ['inspect', '--type', 'container']:
            if args[-1] != CONTAINER_ID:
                return 1, '', 'No such container'
            return 0, json.dumps([{'Id': CONTAINER_ID, 'Config': {'Labels': {
                'com.docker.compose.project': self.project, 'com.docker.compose.service': 'app'}}}]), ''
        if args[1:] == ['inspect', CONTAINER_ID]:
            return 0, 'fixture-container-metadata\n', ''
        raise AssertionError('unexpected engine operation: ' + repr(args))

    def deny(self, args, code=None):
        with self.assertRaises(broker.BrokerError) as result:
            self.op.handle(args)
        if code:
            self.assertIn(code, str(result.exception))

    def test_exact_owned_local_id_is_admitted_with_curated_metadata(self):
        before = {str(p): p.read_bytes() for p in (self.base / 'models').rglob('*.json')}
        result = self.op.handle(['image', 'inspect', IMAGE_ID])
        data = json.loads(result['stdout'])[0]
        self.assertEqual(data['Id'], IMAGE_ID)
        self.assertEqual(data['RepoTags'], [self.tag])
        self.assertEqual(data['RepoDigests'], ['fixture.invalid/own@' + REGISTRY_DIGEST])
        self.assertEqual(data['Config'], {'WorkingDir': '/fixture'})
        self.assertEqual(self.calls[-1][-1], IMAGE_ID)
        self.assertEqual(before, {str(p): p.read_bytes() for p in (self.base / 'models').rglob('*.json')})

    def test_exact_id_formats_do_not_confuse_registry_digest(self):
        for fmt, expected in [('{{.Id}}', IMAGE_ID), ('{{json .RepoTags}}', json.dumps([self.tag])),
                              ('{{.Config.WorkingDir}}', '/fixture')]:
            result = self.op.handle(['image', 'inspect', '--format', fmt, IMAGE_ID])
            self.assertEqual(result['stdout'].strip(), expected)

    def test_generic_explicit_image_type_is_admitted(self):
        self.assertEqual(self.op.handle(['inspect', '--type=image', IMAGE_ID])['returncode'], 0)

    def test_existing_owned_build_tag_route_is_preserved(self):
        self.assertEqual(self.op.handle(['image', 'inspect', self.tag])['returncode'], 0)

    def assert_curated(self, result):
        self.assertEqual(result['returncode'], 0)
        self.assertEqual(result['stderr'], '')
        data = json.loads(result['stdout'])[0]
        self.assertEqual(set(data), {'Id', 'RepoTags', 'RepoDigests', 'Os', 'Architecture', 'Created', 'Size', 'Config'})
        self.assertEqual(data['Config'], {'WorkingDir': '/fixture'})
        self.assertEqual(data['Id'], IMAGE_ID)
        self.assertEqual(data['RepoTags'], [self.tag])
        return data

    def pin_output(self):
        # Synthetic platform receipt only; no real build or legacy migration.
        operations['record_successful_build_output'](self.op.b, self.root, self.clone,
                                                     self.project, 'app', self.tag)

    def test_current_model_tag_and_id_have_identical_curated_schema(self):
        self.assertEqual(self.assert_curated(self.op.handle(['image', 'inspect', self.tag])),
                         self.assert_curated(self.op.handle(['image', 'inspect', IMAGE_ID])))
        self.assertFalse(any(a[-1] == self.tag and a[3:-1] != ['--format', '{{json .Id}}'] for a in self.calls))

    def test_generic_tag_and_explicit_image_type_are_curated(self):
        for args in (['inspect', self.tag], ['inspect', '--type=image', self.tag]):
            self.assert_curated(self.op.handle(args))

    def test_tag_formats_are_bounded_before_any_engine_read(self):
        for fmt in ('{{json .Config.Env}}', '{{json .Config.Entrypoint}}', '{{json .Config.Cmd}}', '{{json .Config}}'):
            self.deny(['image', 'inspect', '--format', fmt, self.tag], 'IMAGE_METADATA_FORMAT')
        self.assertEqual(self.calls, [])
        for fmt, expected in [('{{.Id}}', IMAGE_ID), ('{{json .Id}}', json.dumps(IMAGE_ID)),
                              ('{{json .RepoTags}}', json.dumps([self.tag])),
                              ('{{json .RepoDigests}}', json.dumps(self.projection['RepoDigests'])),
                              ('{{.Config.WorkingDir}}', '/fixture')]:
            self.assertEqual(self.op.handle(['image', 'inspect', '--format', fmt, self.tag])['stdout'].strip(), expected)
        data = json.loads(self.op.handle(['image', 'inspect', '--format', '{{json .}}', self.tag])['stdout'])
        self.assertEqual(set(data['Config']), {'WorkingDir'})

    def test_retained_tag_schema_and_protected_files_are_unchanged(self):
        self.pin_output()
        broker.save_scoped_model(self.root, self.clone, self.project,
                                 {'services': {'app': {'image': self.tag}}})
        before = {str(p): p.read_bytes() for p in broker.MODEL_DIR.rglob('*') if p.is_file()}
        self.assert_curated(self.op.handle(['image', 'inspect', self.tag]))
        self.assertEqual(before, {str(p): p.read_bytes() for p in broker.MODEL_DIR.rglob('*') if p.is_file()})

    def test_current_model_cannot_erase_receipt_output_pin(self):
        self.pin_output()
        self.identity = REGISTRY_DIGEST
        self.calls.clear()
        for target in (self.tag, IMAGE_ID, REGISTRY_DIGEST):
            self.deny(['image', 'inspect', target], 'IMAGE_NOT_AUTHORIZED')
        self.assertTrue(all(a[-1] == self.tag for a in self.calls))

    def test_tag_reference_only_unknown_and_foreign_are_denied_without_query(self):
        broker.save_scoped_model(self.root, self.clone, self.project,
                                 {'services': {'app': {'image': self.tag}}})
        for target in (self.tag, 'kd_foreign_app:latest', 'unknown:latest'):
            self.deny(['image', 'inspect', target], 'IMAGE_NOT_AUTHORIZED')
        self.assertEqual(self.calls, [])

    def test_tag_only_resolves_selected_tag_even_if_another_owned_tag_shares_id(self):
        other_project = 'kd_other_own'
        broker.save_scoped_model(self.root, self.clone, other_project, {'services': {'db': {
            'image': other_project + '_db:latest', 'build': {'context': str(self.clone)}}}})
        self.assert_curated(self.op.handle(['image', 'inspect', self.tag]))
        self.assertTrue(all(a[-1] in (self.tag, IMAGE_ID) for a in self.calls))

    def test_malformed_or_private_projection_is_never_returned(self):
        original = json.loads(json.dumps(self.projection))
        for replacement in ({'Config': {'WorkingDir': {'Env': ['synthetic-private']}}},
                            {'Config': {'WorkingDir': False}}, {'Config': {'WorkingDir': 0}},
                            {'Config': {'WorkingDir': []}},
                            {'Config': {'WorkingDir': '/fixture', 'Env': ['synthetic-private']}},
                            {'Cmd': ['synthetic-private']}, {'Size': True}, {'RepoDigests': [{'Env': 'synthetic-private'}]}):
            self.projection = {**original, **replacement}
            self.deny(['image', 'inspect', self.tag], 'IMAGE_METADATA_UNAVAILABLE')

    def test_null_workdir_preserves_string_schema_without_runtime_cwd_guess(self):
        self.projection['Config']['WorkingDir'] = None
        for target in (self.tag, IMAGE_ID):
            result = self.op.handle(['image', 'inspect', target])
            self.assertEqual(result['returncode'], 0)
            self.assertEqual(json.loads(result['stdout'])[0]['Config'], {'WorkingDir': ''})
            self.assertEqual(self.op.handle(['image', 'inspect', '--format', '{{.Config.WorkingDir}}', target])['stdout'], '\n')

    def test_tag_identity_format_and_projection_race_fail_closed(self):
        self.bad_identity = True
        self.deny(['image', 'inspect', self.tag], 'IMAGE_METADATA_UNAVAILABLE')
        self.bad_identity = False
        self.identity = None
        self.deny(['image', 'inspect', self.tag], 'IMAGE_METADATA_UNAVAILABLE')
        self.identity = IMAGE_ID
        self.final_identity = REGISTRY_DIGEST
        self.deny(['image', 'inspect', self.tag], 'IMAGE_METADATA_UNAVAILABLE')

    def test_bare_id_does_not_implicitly_change_resource_type(self):
        self.deny(['inspect', IMAGE_ID])
        self.assertFalse(any(a[1:3] == ['image', 'inspect'] for a in self.calls))

    def test_registry_digest_is_not_an_image_id_alias(self):
        self.deny(['image', 'inspect', REGISTRY_DIGEST], 'IMAGE_NOT_AUTHORIZED')
        self.assertFalse(any(a[-1] == REGISTRY_DIGEST for a in self.calls))

    def test_arbitrary_or_unknown_image_id_is_never_inspected(self):
        unknown = 'sha256:' + 'd' * 64
        self.deny(['image', 'inspect', unknown], 'IMAGE_NOT_AUTHORIZED')
        self.assertFalse(any(a[-1] == unknown for a in self.calls))

    def test_model_reference_alone_does_not_grant_image_ownership(self):
        broker.save_scoped_model(self.root, self.clone, self.project, {'services': {'app': {'image': IMAGE_ID}}})
        self.deny(['image', 'inspect', IMAGE_ID], 'IMAGE_NOT_AUTHORIZED')
        self.assertEqual(self.calls, [])

    def test_sibling_clone_build_cannot_authorize_id(self):
        broker.save_scoped_model(self.root, self.clone, self.project, {'services': {'app': {'image': IMAGE_ID}}})
        sibling_project = 'kd_sibling_image_fixture'
        broker.save_scoped_model(self.root, self.sibling, sibling_project, {'services': {'app': {
            'image': sibling_project + '_app:latest', 'build': {'context': str(self.sibling)}}}})
        self.deny(['image', 'inspect', IMAGE_ID], 'IMAGE_NOT_AUTHORIZED')
        self.assertEqual(self.calls, [])

    def test_other_task_build_cannot_authorize_id(self):
        other = self.base / 'other-task'
        other.mkdir()
        broker.save_scoped_model(other, other, 'kd_other_image_fixture', {'services': {'app': {
            'image': 'kd_other_image_fixture_app:latest', 'build': {'context': str(other)}}}})
        self.exists = False
        self.deny(['image', 'inspect', IMAGE_ID], 'IMAGE_NOT_AUTHORIZED')
        self.assertFalse(any('kd_other_image_fixture' in ' '.join(a) for a in self.calls))

    def test_container_type_never_reads_image_metadata(self):
        self.deny(['container', 'inspect', self.tag])
        self.assertFalse(any(a[1:3] == ['image', 'inspect'] for a in self.calls))

    def test_image_type_never_falls_back_to_container(self):
        self.deny(['image', 'inspect', CONTAINER_ID], 'IMAGE_NOT_AUTHORIZED')
        self.assertEqual(self.calls, [])

    def test_conflicting_or_unsupported_type_is_denied(self):
        for args in (['image', 'inspect', '--type=container', self.tag],
                     ['container', 'inspect', '--type=image', self.tag],
                     ['inspect', '--type=volume', CONTAINER_ID], ['image', 'rm', CONTAINER_ID]):
            self.deny(args)
        self.assertEqual(self.calls, [])

    def test_container_inspection_still_works(self):
        self.assertEqual(self.op.handle(['container', 'inspect', CONTAINER_ID])['returncode'], 0)

    def test_private_env_format_is_denied_before_engine_query(self):
        self.deny(['image', 'inspect', '--format', '{{json .Config.Env}}', IMAGE_ID], 'IMAGE_METADATA_FORMAT')
        self.assertEqual(self.calls, [])

    def test_malformed_identity_or_changed_final_id_is_denied(self):
        self.bad_identity = True
        self.deny(['image', 'inspect', IMAGE_ID], 'IMAGE_METADATA_UNAVAILABLE')
        self.bad_identity = False
        self.final_identity = REGISTRY_DIGEST
        self.deny(['image', 'inspect', IMAGE_ID], 'IMAGE_METADATA_UNAVAILABLE')

    def test_model_claim_changes_during_lookup_are_denied(self):
        original = self.op.execute
        def changed(args, **kwargs):
            result = original(args, **kwargs)
            if args[-1] == self.tag:
                broker.save_scoped_model(self.root, self.clone, self.project, {'services': {'app': {'image': IMAGE_ID}}})
            return result
        with mock.patch.object(self.op, 'execute', side_effect=changed):
            self.deny(['image', 'inspect', IMAGE_ID], 'IMAGE_NOT_AUTHORIZED')

    def test_hmac_boundary_and_installed_client_framing(self):
        key = b'synthetic-image-test-key-not-a-live-credential'
        request = {'task_root': str(self.root), 'cwd': str(self.clone),
            'token': broker.expected_token(key, self.root), 'args': ['image', 'inspect', IMAGE_ID],
            'compose_environment': {'COMPOSE_PROJECT_NAME': self.project}}
        self.assertEqual(broker.handle_request(request, key)['returncode'], 0)
        with self.assertRaises(broker.BrokerError):
            broker.handle_request({**request, 'token': 'wrong'}, key)
        with self.assertRaises(broker.BrokerError):
            broker.handle_request({**request, 'cwd': str(self.base)}, key)
        if INSTALLED:
            socket_path = self.base / 'private.sock'
            with broker.ThreadedUnixServer(str(socket_path), broker.BrokerHandler) as server:
                server.broker_key = key
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    env = {**os.environ, 'KANDEV_AGENT_GUARD_ACTIVE': '1', 'KANDEV_AGENT_GUARD_SCOPE': 'project',
                        'KANDEV_TASK_DOCKER_ACCESS': 'restricted', 'COMPOSE_PROJECT_NAME': self.project,
                        'KANDEV_AGENT_DOCKER_ROOT': str(self.root), 'KANDEV_AGENT_DOCKER_TOKEN': request['token'],
                        'KANDEV_AGENT_DOCKER_SOCKET': str(socket_path)}
                    for target in (IMAGE_ID, self.tag):
                        result = subprocess.run(['/usr/local/bin/docker', 'image', 'inspect', target],
                            cwd=self.clone, env=env, input='', capture_output=True, text=True, timeout=10)
                        self.assert_curated({'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
                    before = len(self.calls)
                    env['KANDEV_AGENT_DOCKER_TOKEN'] = 'wrong'
                    result = subprocess.run(['/usr/local/bin/docker', 'image', 'inspect', self.tag],
                        cwd=self.clone, env=env, input='', capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 78)
                    self.assertEqual(len(self.calls), before)
                finally:
                    server.shutdown(); thread.join(timeout=5)
                    self.assertFalse(thread.is_alive())


if __name__ == '__main__':
    print(json.dumps({'installed': INSTALLED, 'source_sha256': {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (BROKER, OPERATIONS)},
        'live_task_operations': 0, 'real_engine_calls': 0, 'builds': 0, 'pulls': 0}), flush=True)
    unittest.main(verbosity=2)
