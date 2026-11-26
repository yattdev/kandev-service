#!/usr/bin/env python3
"""N387 provenance counterexample, not an admitted metadata implementation.

Only synthetic registrations and a fake Engine exist here. The label-only
demonstrator is injected into this private broker process, never source dispatch.
It intentionally fails the independent-origin oracle even with the new budget.
"""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlsplit

spec = importlib.util.spec_from_file_location('capacity', '/tmp/legacy-capacity.py')
legacy = importlib.util.module_from_spec(spec); spec.loader.exec_module(legacy)
operations = runpy.run_path('/usr/local/bin/kandev-agent-docker-operations.py')
Base = operations['CloneContainerMetadata']
FORGED = '9' * 64
DENIED = 'kandev-agent-docker: CONTAINER_METADATA_DENIED\n'


class Engine(legacy.EngineHandler):
    def do_POST(self):
        self.server.calls.append(('POST', self.path))
        if self.path == '/v1.45/containers/' + FORGED + '/wait?condition=next-exit':
            self.server.waits.append(self.path)
            data = b'{"StatusCode":125,"Error":null}'
            self.send_response(200); self.send_header('Content-Length', str(len(data)))
            self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(data)
            return
        if urlsplit(self.path).path == '/v1.45/containers/' + FORGED + '/start':
            data = json.dumps({'message': 'private synthetic start rejected'}).encode()
            self.send_response(500); self.send_header('Content-Length', str(len(data)))
            self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(data)
            return
        if urlsplit(self.path).path != '/v1.45/containers/create':
            self.server.unexpected.append(('POST', self.path))
            data = b'{"message":"unhandled private fixture request"}'
            self.send_response(400); self.send_header('Content-Length', str(len(data)))
            self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(data)
            return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        # No real Docker resource is created. This is the native CLI's actual
        # serialized request received at the fake Engine's Unix socket.
        assert body['Image'] == 'fixture.invalid/already-local:synthetic'
        self.server.creates.append(body)
        identity = getattr(self.server, 'response_id', FORGED)
        info = legacy.record(identity)
        info['Config']['Labels'] = body['Labels']
        self.server.records[identity] = info
        # The private harness records the creator's actual subprocess cwd
        # independently of the caller-controlled HTTP labels.
        self.server.origins[identity] = self.server.creator_cwd
        data = json.dumps({'Id': identity, 'Warnings': []}).encode()
        self.send_response(201); self.send_header('Content-Length', str(len(data)))
        self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path != '/v1.45/containers/json':
            return super().do_GET()
        self.server.calls.append(('GET', self.path))
        query = parse_qs(parts.query)
        assert set(query) == {'all', 'filters'} and query['all'] == ['1']
        filters = json.loads(query['filters'][0])
        assert set(filters) == {'id', 'label'}
        filters = {k: list(v) for k, v in filters.items()}
        assert len(filters['id']) == 1 and len(filters['label']) == 4
        identity = filters['id'][0]
        assert len(identity) == 64 and set(identity) <= set('0123456789abcdef')
        rows = []
        for info in self.server.records.values():
            if info['Id'] == identity and all(info['Config']['Labels'].get(k) == v
                    for k, v in (item.split('=', 1) for item in filters['label'])):
                rows.append({'Id': info['Id'], 'Labels': info['Config']['Labels'],
                             'Names': ['/private-fixture'], 'State': info['State']['Status']})
        data = json.dumps(rows).encode()
        self.send_response(200); self.send_header('Content-Length', str(len(data)))
        self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(data)


legacy.EngineHandler = Engine


class UnsafeLabelOnlyDemonstrator(Base):
    """COUNTEREXAMPLE ONLY: stronger-looking pins do not attest creation.

    The synthetic model-digest label is deliberately an extra hypothetical pin,
    not a claim that Compose emits or protects such a native provenance field.
    A supported caller can choose this value just like every other label.
    """
    def member(self, project, identity, services):
        self.require(len(services) == 1)
        path = self.b.model_path(self.op.root, project)
        labels = {'com.docker.compose.project': project,
                  'com.docker.compose.service': services[0],
                  'com.docker.compose.project.working_dir': str(self.op.cwd),
                  'fixture.model-digest': hashlib.sha256(path.read_bytes()).hexdigest()}
        argv = [self.b.DOCKER_BIN, 'ps', '--all', '--no-trunc', '--format', '{{.ID}}',
                '--filter', 'id=' + identity]
        for key, value in sorted(labels.items()):
            argv.extend(['--filter', 'label=' + key + '=' + value])
        code, output, _ = self.b.run_command(argv, self.op.cwd, timeout=5, max_output=256)
        self.require(code == 0 and output == identity + '\n')
        return services[0]


class ProvenanceTests(legacy.CapacityTests):
    def setUp(self):
        super().setUp()
        self.engine.creates = []; self.engine.origins = {}; self.engine.unexpected = []; self.engine.waits = []
        self.lookup_override = None
        self.lookup_hook = None
        self.projection_hook = None
        self.labels = self.labels_for(legacy.PROJECT, self.clone)
        self.engine.records[legacy.OWN]['Config']['Labels'].update(self.labels)
        original = legacy.broker.runpy.run_path
        def private_dispatch(path, *args, **kwargs):
            loaded = original(path, *args, **kwargs)
            if Path(path).name != 'kandev-agent-docker-operations.py':
                return loaded
            normal = loaded['handle']
            def handle(b, root, cwd, argv, stdin=None):
                if argv[:2] == ['kandev', 'n387-unsafe-fixture-only']:
                    op = SimpleNamespace(b=b, root=root, cwd=cwd)
                    return UnsafeLabelOnlyDemonstrator(op).handle(argv[2:])
                return normal(b, root, cwd, argv, stdin)
            return {**loaded, 'handle': handle}
        patch = mock.patch.object(legacy.broker.runpy, 'run_path', side_effect=private_dispatch)
        patch.start(); self.addCleanup(patch.stop)

    def labels_for(self, project, cwd):
        return {'com.docker.compose.project': project, 'com.docker.compose.service': 'db',
                'com.docker.compose.project.working_dir': str(cwd),
                'com.docker.compose.project.config_files': '/synthetic/broker-rendered.json',
                'com.docker.compose.config-hash': '7' * 64,
                'fixture.model-digest': hashlib.sha256(legacy.broker.model_path(self.root, project).read_bytes()).hexdigest()}

    def native_formatter(self, argv, cwd, **kwargs):
        if argv[1] != 'ps':
            result = super().native_formatter(argv, cwd, **kwargs)
            if self.projection_hook: self.projection_hook(); self.projection_hook = None
            return result
        self.commands.append(argv)
        self.assertEqual(kwargs, {'timeout': 5, 'max_output': 256})
        result = self.native(argv[1:], cwd)
        answer = (result.returncode, result.stdout, result.stderr)
        if self.lookup_hook: self.lookup_hook(); self.lookup_hook = None
        return self.lookup_override or answer

    def native(self, argv, cwd=None, *, standard=False):
        env = dict(self.env) if standard else {'PATH': '/usr/local/bin:/usr/bin:/bin'}
        env.update(DOCKER_HOST='unix://' + str(self.base / 'engine.sock'),
                   DOCKER_CONFIG=str(self.base / 'empty-config'), DOCKER_API_VERSION='1.45')
        if standard: env['KANDEV_TASK_DOCKER_ACCESS'] = 'standard'
        return subprocess.run(['/usr/local/bin/docker', *argv], cwd=cwd or self.clone,
                              env=env, capture_output=True, text=True, timeout=12)

    def request(self, identity=legacy.OWN, project=legacy.PROJECT, extra=(), token=None):
        env = dict(self.env)
        if token is not None: env['KANDEV_AGENT_DOCKER_TOKEN'] = token
        return subprocess.run(['/usr/local/bin/docker', 'kandev', 'n387-unsafe-fixture-only',
                               project, identity, *extra], cwd=self.clone, env=env,
                              capture_output=True, text=True, timeout=20)

    def counts(self):
        return (sum(a[1] == 'ps' for a in self.commands), sum(a[1] == 'inspect' for a in self.commands))

    def deny(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIED))

    def forge(self):
        argv = ['create', '--pull=never']
        for key, value in sorted(self.labels.items()): argv += ['--label', key + '=' + value]
        self.engine.creator_cwd = str(self.sibling)
        result = self.native([*argv, 'fixture.invalid/already-local:synthetic'],
                             cwd=self.sibling, standard=True)
        self.assertEqual((result.returncode, result.stdout), (0, FORGED + '\n'), result.stderr)
        self.assertEqual(self.engine.creates[0]['Labels'], self.labels)
        self.assertEqual(self.protected_bytes(), self.before)
        self.engine.calls.clear(); self.commands.clear()

    def test_private_normal_wrapper_can_submit_reserved_compose_tuple(self):
        self.forge()
        self.assertEqual(self.engine.origins[FORGED], str(self.sibling))
        self.assertNotEqual(self.engine.origins[FORGED], str(self.clone))
        result = self.request(FORGED)
        self.assert_projection(result, FORGED)
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(sum(m == 'GET' and urlsplit(p).path == '/v1.45/containers/json'
                             for m, p in self.engine.calls), 1)
        self.assertEqual(sum(m == 'GET' and urlsplit(p).path.endswith('/' + FORGED + '/json')
                             for m, p in self.engine.calls), 1)
        # CLI stdout is ID-only; the native list HTTP response is not.
        self.assertTrue(any(m == 'HEAD' and p == '/_ping' for m, p in self.engine.calls))

    def test_native_create_wire_body_cannot_distinguish_registered_host_cwds(self):
        argv = ['create', '--pull=never']
        for key, value in sorted(self.labels.items()): argv += ['--label', key + '=' + value]
        origins = [(self.clone, '8' * 64), (self.sibling, FORGED)]
        for cwd, identity in origins:
            self.engine.creator_cwd = str(cwd)
            self.engine.response_id = identity
            result = self.native([*argv, 'fixture.invalid/already-local:synthetic'],
                                 cwd=cwd, standard=True)
            self.assertEqual((result.returncode, result.stdout), (0, identity + '\n'), result.stderr)
        # This checks actual native client serialization, independently of the
        # fake daemon's acceptance policy. Host cwd is not authenticated wire
        # provenance; identical caller-selected labels encode both requests.
        self.assertEqual(self.engine.creates[0], self.engine.creates[1])
        self.assertEqual(self.engine.origins['8' * 64], str(self.clone))
        self.assertEqual(self.engine.origins[FORGED], str(self.sibling))
        self.assertEqual(self.protected_bytes(), self.before)

    def test_actual_native_cidfile_support_and_help_handshakes(self):
        for command in ('create', 'run'):
            result = self.native([command, '--help'])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('--cidfile', result.stdout)
        env = {'PATH': '/usr/bin:/bin', 'HOME': str(self.base / 'empty-home'),
               'DOCKER_CONFIG': str(self.base / 'empty-config'),
               'DOCKER_HOST': 'unix://' + str(self.base / 'engine.sock'),
               'DOCKER_API_VERSION': '1.45'}
        for command in ('create', 'up', 'run'):
            result = subprocess.run([legacy.broker.COMPOSE_PLUGIN, command, '--help'],
                                    env=env, cwd=self.clone, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('--cidfile', result.stdout)
            before = list(self.engine.calls)
            cidfile = self.clone / 'unsupported-compose-cidfile'
            rejected = subprocess.run([legacy.broker.COMPOSE_PLUGIN, command, '--cidfile',
                                       str(cidfile), '--help'], env=env, cwd=self.clone,
                                      capture_output=True, text=True, timeout=10)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('unknown flag: --cidfile', rejected.stderr)
            self.assertFalse(cidfile.exists())
            self.assertEqual(self.engine.calls, before)
        # These pinned Docker help invocations also perform version pings.
        # No list, inspect or create request occurs during parser probing.
        self.assertEqual(self.engine.calls, [('HEAD', '/_ping'), ('HEAD', '/_ping')])
        self.assertEqual(self.protected_bytes(), self.before)

    def test_existing_restricted_run_has_no_caller_cidfile_writer(self):
        cidfile = self.clone / 'caller-cidfile'
        result = self.native_call(['run', '--cidfile', str(cidfile), '--detach',
                                   'fixture.invalid/already-local:synthetic'])
        self.assertEqual((result.returncode, result.stdout), (78, ''))
        self.assertIn('unsupported task Docker option: --cidfile', result.stderr)
        self.assertFalse(cidfile.exists())
        self.assertEqual(self.engine.calls, [])
        self.assertEqual(self.protected_bytes(), self.before)

    def cidfile_command(self, command):
        path = self.clone / 'native-response-cidfile'
        argv = [command, '--pull=never', '--cidfile', str(path)]
        if command == 'run': argv.append('--detach')
        for key, value in sorted(self.labels.items()): argv += ['--label', key + '=' + value]
        self.engine.creator_cwd = str(self.clone)
        return path, self.native([*argv, 'fixture.invalid/already-local:synthetic'], standard=True)

    def test_native_cidfile_captures_response_but_task_can_rewrite_it(self):
        path, result = self.cidfile_command('create')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_text().strip(), FORGED)
        self.assertEqual(result.stdout, FORGED + '\n')
        path.write_text(legacy.OTHER_TASK)
        self.assertEqual(path.read_text(), legacy.OTHER_TASK)
        self.assertEqual(self.protected_bytes(), self.before)

    def test_native_create_success_is_distinct_from_later_start_failure(self):
        path, result = self.cidfile_command('run')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('private synthetic start rejected', result.stderr)
        self.assertEqual(path.read_text().strip(), FORGED)
        self.assertIn(FORGED, self.engine.records)
        self.assertEqual(self.engine.unexpected, [])
        self.assertEqual(len(self.engine.waits), 1)
        allowed = {('HEAD', '/_ping'), ('POST', '/v1.45/containers/create'),
                   ('POST', '/v1.45/containers/' + FORGED + '/start'),
                   ('POST', '/v1.45/containers/' + FORGED + '/wait?condition=next-exit')}
        self.assertTrue(all(call in allowed for call in self.engine.calls))
        self.assertEqual(self.protected_bytes(), self.before)

    @unittest.expectedFailure
    def test_REQUIRED_origin_oracle_rejects_label_only_demonstrator(self):
        self.forge()
        # Required security oracle remains RED. Never count this as a qualified
        # route or erase the failure merely because the observation is bounded.
        self.deny(self.request(FORGED))

    def test_unknown_sibling_foreign_one_lookup_zero_inspect(self):
        for identity in (legacy.UNKNOWN, legacy.SIBLING, legacy.OTHER_TASK, legacy.FOREIGN):
            with self.subTest(identity=identity[0]):
                self.commands.clear(); self.deny(self.request(identity)); self.assertEqual(self.counts(), (1, 0))

    def test_wrong_project_malformed_multiple_before_lookup(self):
        for value in ('a' * 63, 'A' * 64, 'sha256:' + legacy.OWN, legacy.OWN + '\n', 'db'):
            self.deny(self.request(value))
        self.deny(self.request(project=legacy.SIBLING_PROJECT))
        self.deny(self.request(extra=[legacy.OWN]))
        self.assertEqual(self.counts(), (0, 0))

    def test_wrong_authenticated_root_token_before_lookup(self):
        result = self.request(token='synthetic-wrong-token')
        self.assertEqual((result.returncode, result.stdout), (78, ''))
        self.assertEqual(self.counts(), (0, 0))

    def test_root_hmac_and_requested_clone_do_not_measure_kernel_cwd(self):
        # The official client supplies its actual cwd; a same-root protocol
        # peer can instead claim another registered cwd. This is a scope
        # characterization, not a claim that root-authorized assignment is
        # forbidden or that an ID's ownership follows creator cwd alone.
        official = subprocess.run(['/usr/local/bin/docker', 'kandev', 'n387-unsafe-fixture-only',
                                   legacy.PROJECT, legacy.OWN], cwd=self.sibling, env=dict(self.env),
                                  capture_output=True, text=True, timeout=15)
        self.deny(official)
        self.assertEqual(self.counts(), (0, 0))
        program = '''import json,os,socket,sys
p=json.load(sys.stdin)
assert os.path.realpath(os.getcwd())==p['actual_cwd']
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
 s.settimeout(5);s.connect(p['socket'])
 s.sendall(json.dumps(p['request']).encode()+b'\\n'+bytes(4))
 s.shutdown(socket.SHUT_WR)
 chunks=[];total=0
 while True:
  data=s.recv(min(4096,65537-total))
  if not data:break
  total+=len(data);assert total<=65536;chunks.append(data)
 sys.stdout.buffer.write(b''.join(chunks))
'''
        payload = {'actual_cwd': str(self.sibling), 'socket': str(self.base / 'broker.sock'),
                   'request': {'task_root': str(self.root), 'cwd': str(self.clone),
                               'token': self.env['KANDEV_AGENT_DOCKER_TOKEN'],
                               'args': ['kandev', 'n387-unsafe-fixture-only', legacy.PROJECT, legacy.OWN]}}
        raw = subprocess.run(['/usr/bin/python3', '-I', '-c', program], cwd=self.sibling,
                             env={'PATH': '/usr/bin:/bin'}, input=json.dumps(payload),
                             capture_output=True, text=True, timeout=10)
        self.assertEqual(raw.returncode, 0, raw.stderr)
        envelope = json.loads(raw.stdout)
        self.assertEqual(envelope['returncode'], 0, envelope['stderr'])
        data = json.loads(envelope['stdout'])
        self.assertEqual((data['Id'], data['ComposeProject']), (legacy.OWN, legacy.PROJECT))
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(self.protected_bytes(), self.before)

    def test_duplicate_prefix_wrong_deleted_lookup_result_zero_inspect(self):
        for output in (legacy.OWN * 2, legacy.OWN + '\n' + legacy.OWN + '\n', legacy.OWN[:12] + '\n', '', legacy.FOREIGN + '\n'):
            self.commands.clear(); self.lookup_override = (0, output, '')
            self.deny(self.request()); self.assertEqual(self.counts(), (1, 0))

    def test_claim_drift_after_lookup_zero_inspect(self):
        path = legacy.broker.project_claim_path(legacy.PROJECT)
        self.lookup_hook = lambda: path.write_text('{}')
        self.deny(self.request()); self.assertEqual(self.counts(), (1, 0))

    def test_model_drift_after_projection_empty_output(self):
        path = legacy.broker.model_path(self.root, legacy.PROJECT)
        self.projection_hook = lambda: path.write_text('{}')
        self.deny(self.request()); self.assertEqual(self.counts(), (1, 1))

    def test_four_ordinary_shapes_projection_only_not_origin_coverage(self):
        for status, running, ports, memory in [('running', True, None, 0), ('exited', False, {}, 0),
                                              ('created', False, None, 2147483648), ('dead', False, {}, 0)]:
            info = self.engine.records[legacy.OWN]
            info['State'].update(Status=status, Running=running)
            info['NetworkSettings']['Ports'] = ports
            info['HostConfig'].update(NanoCpus=0, Memory=memory, PidsLimit=None)
            self.commands.clear(); result = self.request()
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            Base(SimpleNamespace(b=legacy.broker)).projection(data, legacy.PROJECT, 'db', legacy.OWN)
            self.assertNotIn('CANARY_PRIVATE', result.stdout)
            self.assertEqual(self.protected_bytes(), self.before)
            self.assertEqual(self.counts(), (1, 1))
            self.assertEqual(json.loads(result.stdout)['HostConfig']['PidsLimit'], None)


if __name__ == '__main__':
    # Inherited legacy tests run separately; this suite records only N387 cases.
    names = sorted(n for n in ProvenanceTests.__dict__ if n.startswith('test_'))
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(ProvenanceTests(n) for n in names))
    print(json.dumps({'kind': 'UNSAFE_LABEL_ONLY_COUNTEREXAMPLE_NOT_ROUTE', 'cases': result.testsRun,
                      'required_origin_oracle_RED': len(result.expectedFailures),
                      'native_lookup_budget': 1, 'native_typed_inspect_budget': 1,
                      'real_engine_or_owner_calls': 0, 'installation': False}), flush=True)
    raise SystemExit(not result.wasSuccessful() or len(result.expectedFailures) != 1)
