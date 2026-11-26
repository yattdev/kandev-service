#!/usr/bin/env python3
"""Private installed-wrapper/client/parser + native formatter regression.

Only a fake Engine API and synthetic model/receipt state exist in this namespace.
No owner image, credentials, task source, production socket or live build is used.
"""
import hashlib
import http.server
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import runpy
import socketserver
import subprocess
import tempfile
import threading
import unittest
from unittest import mock
from urllib.parse import unquote

loader = importlib.machinery.SourceFileLoader('optional_broker', '/usr/local/bin/kandev-agent-docker-broker')
spec = importlib.util.spec_from_loader(loader.name, loader)
broker = importlib.util.module_from_spec(spec)
loader.exec_module(broker)
operations = runpy.run_path('/usr/local/bin/kandev-agent-docker-operations.py')
IMAGE = 'sha256:' + 'a' * 64
OTHER = 'sha256:' + 'b' * 64
CANARY = 'SYNTHETIC_PRIVATE_NEVER_OUTPUT'

class Engine(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

class EngineHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_HEAD(self):
        self.server.calls.append(('HEAD', self.path))
        assert self.path == '/_ping'
        self.send_response(200)
        self.send_header('API-Version', '1.45')
        self.end_headers()

    def do_GET(self):
        self.server.calls.append(('GET', self.path))
        prefix, suffix = '/v1.45/images/', '/json'
        if not self.path.startswith(prefix) or not self.path.endswith(suffix):
            self.send_error(405)
            return
        target = unquote(self.path[len(prefix):-len(suffix)])
        info = self.server.records.get(target)
        data = json.dumps(info if info is not None else {'message': 'No such image'}).encode()
        self.send_response(200 if info is not None else 404)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

class OptionalWorkdirTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='optional-image-fixture-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / 'task'
        self.root.mkdir()
        self.project = 'kd_optional_image_fixture'
        self.tag = self.project + '_db_base:fixture'
        for name, path in [('MODEL_DIR', self.base / 'models'), ('COMPOSE_AUDIT_LOG', self.base / 'audit.jsonl')]:
            patch = mock.patch.object(broker, name, path)
            patch.start(); self.addCleanup(patch.stop)
        self.model = {'services': {'db_base': {'image': self.tag, 'build': {'context': str(self.root)}}}}
        broker.save_scoped_model(self.root, self.root, self.project, self.model)
        # Schema matches the observed omission; values are wholly synthetic.
        self.record = {'Id': IMAGE, 'RepoTags': [self.tag], 'RepoDigests': None, 'Os': 'linux',
            'Architecture': 'amd64', 'Created': '2026-01-01T00:00:00Z', 'Size': 123,
            'Config': {'Env': [CANARY], 'Entrypoint': [CANARY], 'Cmd': [CANARY],
                       'ExposedPorts': {}, 'Labels': {'private': CANARY}, 'Volumes': {}}}
        self.engine = Engine(str(self.base / 'engine.sock'), EngineHandler)
        self.engine.records = {self.tag: self.record, IMAGE: self.record}
        self.engine.calls = []
        self.server(self.engine)
        self.commands = []
        patch = mock.patch.object(broker, 'run_command', side_effect=self.native)
        patch.start(); self.addCleanup(patch.stop)
        self.key = b'synthetic-only-key'
        self.broker = broker.ThreadedUnixServer(str(self.base / 'broker.sock'), broker.BrokerHandler)
        self.broker.broker_key = self.key
        self.server(self.broker)
        self.env = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'KANDEV_AGENT_GUARD_ACTIVE': '1',
            'KANDEV_AGENT_GUARD_SCOPE': 'project', 'KANDEV_TASK_DOCKER_ACCESS': 'restricted',
            'COMPOSE_PROJECT_NAME': self.project, 'KANDEV_AGENT_DOCKER_ROOT': str(self.root),
            'KANDEV_AGENT_DOCKER_TOKEN': broker.expected_token(self.key, self.root),
            'KANDEV_AGENT_DOCKER_SOCKET': str(self.base / 'broker.sock')}
        self.before = self.protected()

    def server(self, server):
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def close():
            server.shutdown(); thread.join(timeout=5); server.server_close()
            self.assertFalse(thread.is_alive())
        self.addCleanup(close)

    def native(self, args, cwd, **_kwargs):
        self.commands.append(args)
        self.assertEqual(args[:3], [broker.DOCKER_BIN, 'image', 'inspect'])
        self.assertEqual(args[3], '--format')
        self.assertIn(args[-1], (self.tag, IMAGE))
        self.assertNotIn('.Env', args[4]); self.assertNotIn('.Entrypoint', args[4]); self.assertNotIn('.Cmd', args[4])
        env = {'PATH': '/usr/bin:/bin', 'DOCKER_API_VERSION': '1.45',
               'DOCKER_CONFIG': str(self.base / 'empty-config'),
               'DOCKER_HOST': 'unix://' + str(self.base / 'engine.sock')}
        result = subprocess.run(['/usr/bin/docker', *args[1:]], cwd=cwd, env=env,
                                capture_output=True, text=True, timeout=10)
        return result.returncode, result.stdout, result.stderr

    def call(self, target=None, fmt=None, cwd=None, env=None):
        args = ['/usr/local/bin/docker', 'image', 'inspect']
        if fmt: args += ['--format', fmt]
        return subprocess.run([*args, target or self.tag], cwd=cwd or self.root, env=env or self.env,
                              capture_output=True, text=True, timeout=15)

    def protected(self):
        return {str(p.relative_to(self.base)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (self.base / 'models').rglob('*') if p.is_file()}

    def curated(self, result, directory=''):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)[0]
        self.assertEqual(set(data), {'Id', 'RepoTags', 'RepoDigests', 'Os', 'Architecture', 'Created', 'Size', 'Config'})
        self.assertEqual(data['Id'], IMAGE)
        self.assertEqual(data['RepoTags'], [self.tag])
        self.assertEqual(data['Config'], {'WorkingDir': directory})
        self.assertNotIn(CANARY, result.stdout)
        self.assertEqual(self.protected(), self.before)
        return data

    def pin_receipt(self):
        operations['record_successful_build_output'](broker, self.root, self.root,
                                                    self.project, 'db_base', self.tag)
        self.before = self.protected()

    def test_omitted_workdir_tag_and_exact_id_are_curated(self):
        self.assertEqual(self.curated(self.call()), self.curated(self.call(IMAGE)))
        self.assertEqual(self.call(fmt='{{.Config.WorkingDir}}').stdout, '\n')

    def test_receipt_retains_omitted_workdir_metadata_after_runtime_model(self):
        self.pin_receipt()
        broker.save_scoped_model(self.root, self.root, self.project,
                                 {'services': {'db_base': {'image': self.tag}}})
        self.before = self.protected()
        self.curated(self.call()); self.curated(self.call(IMAGE))

    def test_empty_null_and_explicit_string_workdirs(self):
        for value in ('', None, '/fixture-"quoted\\path'):
            with self.subTest(value=value):
                self.record['Config']['WorkingDir'] = value
                self.curated(self.call(), value or '')

    def test_invalid_workdir_types_are_not_coerced(self):
        for value in (False, 0, [], {CANARY: CANARY}):
            with self.subTest(kind=type(value).__name__):
                self.record['Config']['WorkingDir'] = value
                result = self.call()
                self.assertEqual(result.returncode, 78)
                self.assertEqual(result.stdout, '')
                # Native Docker rejects a non-string Config.WorkingDir while
                # decoding even the tag's .Id preflight. It never reaches the
                # curated projection. Direct malformed-projection validation is
                # independently covered by test-task-image-inspect.py.
                self.assertIn('IMAGE_NOT_AUTHORIZED', result.stderr)
                self.assertTrue(all(a[4] == '{{json .Id}}' for a in self.commands))
                self.assertNotIn(CANARY, result.stderr)
                self.assertEqual(self.protected(), self.before)

    def test_reference_only_unknown_foreign_and_sibling_cannot_use_projection(self):
        broker.save_scoped_model(self.root, self.root, self.project,
                                 {'services': {'db_base': {'image': self.tag}}})
        self.before = self.protected()
        sibling = self.root / 'sibling'; sibling.mkdir()
        for target, cwd in ((self.tag, self.root), (OTHER, self.root),
                            ('kd_foreign_db_base:fixture', self.root), (self.tag, sibling)):
            result = self.call(target, cwd=cwd)
            self.assertEqual(result.returncode, 78)
            self.assertEqual(result.stdout, '')
            self.assertIn('IMAGE_NOT_AUTHORIZED', result.stderr)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.protected(), self.before)

    def test_changed_tag_and_missing_exact_output_fail_closed(self):
        self.pin_receipt()
        changed = {**self.record, 'Id': OTHER}
        self.engine.records[self.tag] = changed
        result = self.call()
        self.assertEqual(result.returncode, 78)
        self.assertIn('IMAGE_NOT_AUTHORIZED', result.stderr)
        self.engine.records[self.tag] = self.record
        del self.engine.records[IMAGE]
        result = self.call()
        self.assertEqual(result.returncode, 78)
        self.assertIn('IMAGE_METADATA_UNAVAILABLE', result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertEqual(self.protected(), self.before)

    def test_formats_and_caller_boundary_preserved(self):
        for fmt in ('{{json .Config.Env}}', '{{json .Config}}', '{{json .Config.Cmd}}'):
            result = self.call(fmt=fmt)
            self.assertEqual(result.returncode, 78)
            self.assertIn('IMAGE_METADATA_FORMAT', result.stderr)
        env = {**self.env, 'KANDEV_AGENT_DOCKER_TOKEN': 'wrong'}
        self.assertEqual(self.call(env=env).returncode, 78)
        self.assertEqual(self.commands, [])

if __name__ == '__main__':
    print(json.dumps({'engine': 'private fake API + actual native formatter', 'owner_operations': 0,
        'real_engine_calls': 0, 'operations_sha256': hashlib.sha256(
            Path('/usr/local/bin/kandev-agent-docker-operations.py').read_bytes()).hexdigest()}), flush=True)
    unittest.main(verbosity=2)
