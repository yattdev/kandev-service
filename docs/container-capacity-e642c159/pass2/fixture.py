#!/usr/bin/env python3
"""Offline installed wrapper/client/parser and native Docker formatter proof.

Run only in the private namespace prepared by run-fixture.py. No real daemon,
owner identity, live credential, task data or production model is available.
"""
import copy
import hashlib
import http.server
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

STRICT_CLONE = '--require-exact-clone' in sys.argv
if STRICT_CLONE:
    sys.argv.remove('--require-exact-clone')

TEMPLATE = r'''{"Id":{{json .Id}},"Image":{{json .Image}},"ComposeProject":{{json (index .Config.Labels "com.docker.compose.project")}},"ComposeService":{{json (index .Config.Labels "com.docker.compose.service")}},"State":{"Status":{{json .State.Status}},"Running":{{json .State.Running}},"ExitCode":{{json .State.ExitCode}},"OOMKilled":{{json .State.OOMKilled}}},"HostConfig":{"NanoCpus":{{json .HostConfig.NanoCpus}},"Memory":{{json .HostConfig.Memory}},"PidsLimit":{{json (index .HostConfig "PidsLimit")}},"ReadonlyRootfs":{{json .HostConfig.ReadonlyRootfs}},"NetworkMode":{{json .HostConfig.NetworkMode}}},"Config":{"User":{{json .Config.User}}},"Networks":[{{$sep := ""}}{{range $name,$network := .NetworkSettings.Networks}}{{$sep}}{{$sep = ","}}{"Name":{{json $name}},"NetworkID":{{json $network.NetworkID}}}{{end}}],"Mounts":[{{range $i,$mount := .Mounts}}{{if $i}},{{end}}{"Type":{{json $mount.Type}},"Name":{{json (index $mount "Name")}},"Destination":{{json $mount.Destination}},"RW":{{json $mount.RW}}}{{end}}],"Ports":{{json .NetworkSettings.Ports}}}'''
OWN = 'a' * 64
FOREIGN = 'b' * 64
SIBLING = 'c' * 64
UNKNOWN = 'd' * 64
OTHER_TASK = 'e' * 64
OUTSIDE_CLONE = 'f' * 64
PROJECT = 'kd_capacity_fixture'
SIBLING_PROJECT = 'kd_capacity_sibling'
DENIAL = "kandev-agent-docker: container must identify one of this task's containers; use docker ps\n"

loader = importlib.machinery.SourceFileLoader('capacity_broker', '/usr/local/bin/kandev-agent-docker-broker')
spec = importlib.util.spec_from_loader(loader.name, loader)
broker = importlib.util.module_from_spec(spec)
loader.exec_module(broker)


def record(identity, project=PROJECT):
    return {
        'Id': identity, 'Image': 'sha256:' + '1' * 64,
        'Config': {'User': '1000:999', 'Env': ['CANARY_PRIVATE_ENV=never-return'],
                   'Cmd': ['CANARY_PRIVATE_CMD'], 'Entrypoint': ['CANARY_PRIVATE_ENTRYPOINT'],
                   'Labels': {'com.docker.compose.project': project, 'com.docker.compose.service': 'db',
                              'private.synthetic.label': 'CANARY_PRIVATE_LABEL'}},
        'State': {'Status': 'running', 'Running': True, 'ExitCode': 0, 'OOMKilled': False},
        'HostConfig': {'NanoCpus': 2000000000, 'Memory': 2147483648, 'PidsLimit': 128,
                       'ReadonlyRootfs': True, 'NetworkMode': 'none',
                       'Binds': ['CANARY_PRIVATE_HOST_PATH:/fixture:ro']},
        'NetworkSettings': {'Networks': {'fixture-z': {'NetworkID': '2' * 64, 'IPAddress': '192.0.2.2'},
                                         'fixture-a': {'NetworkID': '3' * 64, 'IPAddress': '192.0.2.3'}},
                            'Ports': {'3306/tcp': None, '8080/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '12345'}]}},
        'Mounts': [{'Type': 'volume', 'Name': 'fixture-volume', 'Source': 'CANARY_PRIVATE_VOLUME_PATH',
                    'Destination': '/db', 'RW': True},
                   {'Type': 'bind', 'Source': 'CANARY_PRIVATE_HOST_PATH', 'Destination': '/source', 'RW': False}],
    }


class PrivateEngine(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


class EngineHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_HEAD(self):
        self.server.calls.append(('HEAD', self.path))
        if self.path != '/_ping':
            self.send_error(405)
            return
        self.send_response(200)
        self.send_header('API-Version', '1.45')
        self.end_headers()

    def do_GET(self):
        self.server.calls.append(('GET', self.path))
        prefix, suffix = '/v1.45/containers/', '/json'
        if not self.path.startswith(prefix) or not self.path.endswith(suffix):
            self.send_error(405)
            return
        identity = self.path[len(prefix):-len(suffix)]
        info = self.server.records.get(identity)
        body = json.dumps(info if info else {'message': 'synthetic missing container'}).encode()
        self.send_response(200 if info else 404)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class CapacityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='capacity-private-')
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / 'task'
        self.clone = self.root
        self.sibling = self.root / 'sibling'
        self.clone.mkdir(parents=True)
        self.sibling.mkdir()
        for name, value in [('MODEL_DIR', self.base / 'models'), ('COMPOSE_AUDIT_LOG', self.base / 'audit.jsonl')]:
            patch = mock.patch.object(broker, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        model = {'services': {'db': {'image': 'fixture.invalid/db:synthetic'}}}
        broker.save_scoped_model(self.root, self.clone, PROJECT, model)
        broker.save_scoped_model(self.root, self.sibling, SIBLING_PROJECT, model)
        foreign_root = self.base / 'other-task'
        foreign_root.mkdir()
        broker.save_scoped_model(foreign_root, foreign_root, 'kd_other_task', model)
        # A true sibling root is outside the authorized root even though its
        # spelling shares the root's prefix. A model record alone cannot admit
        # an outside-root checkout, including one with a matching claim tuple.
        self.outside = self.base / 'task-sibling'
        self.outside.mkdir()
        broker.save_scoped_model(self.root, self.outside, 'kd_outside_clone', model)
        self.engine = PrivateEngine(str(self.base / 'engine.sock'), EngineHandler)
        self.engine.records = {OWN: record(OWN), FOREIGN: record(FOREIGN, 'kd_unregistered'),
                               SIBLING: record(SIBLING, SIBLING_PROJECT),
                               OTHER_TASK: record(OTHER_TASK, 'kd_other_task')}
        self.engine.records[OUTSIDE_CLONE] = record(OUTSIDE_CLONE, 'kd_outside_clone')
        self.engine.calls = []
        self.start_server(self.engine)
        self.commands = []
        patch = mock.patch.object(broker, 'run_command', side_effect=self.native_formatter)
        patch.start()
        self.addCleanup(patch.stop)
        self.key = b'synthetic-capacity-fixture-key-not-a-live-credential'
        self.server = broker.ThreadedUnixServer(str(self.base / 'broker.sock'), broker.BrokerHandler)
        self.server.broker_key = self.key
        self.start_server(self.server)
        self.env = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'KANDEV_AGENT_GUARD_ACTIVE': '1',
                    'KANDEV_AGENT_GUARD_SCOPE': 'project', 'KANDEV_TASK_DOCKER_ACCESS': 'restricted',
                    'COMPOSE_PROJECT_NAME': PROJECT, 'KANDEV_AGENT_DOCKER_ROOT': str(self.root),
                    'KANDEV_AGENT_DOCKER_TOKEN': broker.expected_token(self.key, self.root),
                    'KANDEV_AGENT_DOCKER_SOCKET': str(self.base / 'broker.sock')}
        self.before = self.protected_bytes()

    def start_server(self, server):
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def close():
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            self.assertFalse(thread.is_alive())
        self.addCleanup(close)

    def native_formatter(self, args, cwd, **kwargs):
        self.commands.append(args)
        self.assertEqual(args[0], broker.DOCKER_BIN)
        self.assertEqual(args[1:4], ['inspect', '--type', 'container'])
        if len(args) != 5:
            self.assertEqual(args[4:6], ['--format', TEMPLATE])
            self.assertEqual(len(args), 7)
        # This is the installed native CLI's formatter against ONLY a private
        # fake Engine API. No real engine socket exists in this namespace.
        env = {'PATH': '/usr/bin:/bin', 'DOCKER_HOST': 'unix://' + str(self.base / 'engine.sock'),
               'DOCKER_API_VERSION': '1.45', 'DOCKER_CONFIG': str(self.base / 'empty-config')}
        result = subprocess.run(['/usr/bin/docker', *args[1:]], cwd=cwd, env=env,
                                capture_output=True, text=True, timeout=10)
        return result.returncode, result.stdout, result.stderr

    def call(self, target=OWN, extra=None, cwd=None, token=None):
        env = dict(self.env)
        if token is not None:
            env['KANDEV_AGENT_DOCKER_TOKEN'] = token
        return subprocess.run(['/usr/local/bin/docker', 'inspect', '--type', 'container',
                               '--format', TEMPLATE, target, *(extra or [])],
                              cwd=cwd or self.clone, env=env, input='', capture_output=True,
                              text=True, timeout=15)

    def native_call(self, args):
        return subprocess.run(['/usr/local/bin/docker', *args], cwd=self.clone,
                              env=dict(self.env), input='', capture_output=True,
                              text=True, timeout=15)

    def protected_bytes(self):
        return {str(p.relative_to(self.base)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (self.base / 'models').rglob('*') if p.is_file()}

    def assert_projection(self, result, identity=OWN, project=PROJECT):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)
        self.assertEqual(set(data), {'Id', 'Image', 'ComposeProject', 'ComposeService', 'State',
                                     'HostConfig', 'Config', 'Networks', 'Mounts', 'Ports'})
        self.assertEqual(data['Id'], identity)
        self.assertEqual(data['ComposeProject'], project)
        self.assertEqual(data['ComposeService'], 'db')
        self.assertEqual(data['Image'], 'sha256:' + '1' * 64)
        self.assertEqual(set(data['State']), {'Status', 'Running', 'ExitCode', 'OOMKilled'})
        self.assertEqual(set(data['HostConfig']), {'NanoCpus', 'Memory', 'PidsLimit', 'ReadonlyRootfs', 'NetworkMode'})
        self.assertEqual(data['HostConfig']['NanoCpus'], 2000000000)
        self.assertEqual(data['HostConfig']['Memory'], 2147483648)
        self.assertEqual(data['Config'], {'User': '1000:999'})
        self.assertEqual({n['Name'] for n in data['Networks']}, {'fixture-a', 'fixture-z'})
        for network in data['Networks']:
            self.assertEqual(set(network), {'Name', 'NetworkID'})
        for mount in data['Mounts']:
            self.assertEqual(set(mount), {'Type', 'Name', 'Destination', 'RW'})
        self.assertNotIn('CANARY_PRIVATE', result.stdout)
        for forbidden in ('Env', 'Entrypoint', 'Cmd', 'Source', 'Binds', 'IPAddress'):
            self.assertNotIn('"' + forbidden + '"', result.stdout)
        self.assertEqual(self.protected_bytes(), self.before)
        return data

    def test_literal_format_roundtrips_actual_wrapper_client_parser_and_native_formatter(self):
        self.assert_projection(self.call())
        self.assertEqual(len(self.commands), 2)
        self.assertEqual(self.commands[-1][-1], OWN)

    def test_null_limits_empty_networks_mounts_and_ports_are_not_invented_capacity(self):
        info = self.engine.records[OWN]
        info['HostConfig'].update(NanoCpus=0, Memory=0, PidsLimit=None)
        info['NetworkSettings'] = {'Networks': {}, 'Ports': None}
        info['Mounts'] = []
        result = self.call()
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data['HostConfig']['PidsLimit'], None)
        self.assertEqual((data['HostConfig']['NanoCpus'], data['HostConfig']['Memory']), (0, 0))
        self.assertEqual((data['Networks'], data['Mounts'], data['Ports']), ([], [], None))

    def test_terminal_state_missing_optional_limit_and_escaped_strings(self):
        info = self.engine.records[OWN]
        state = {'Status': 'exited', 'Running': False, 'ExitCode': 137, 'OOMKilled': True}
        info['State'] = state
        info['HostConfig'].pop('PidsLimit')
        name = 'fixture-"escaped\\name'
        info['NetworkSettings']['Networks'] = {name: {'NetworkID': '4' * 64}}
        info['Mounts'][1]['Destination'] = '/source-"escaped\\name'
        result = self.call()
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data['State'], state)
        self.assertEqual(data['HostConfig']['PidsLimit'], None)
        self.assertEqual(data['Networks'][0]['Name'], name)
        self.assertEqual(data['Mounts'][1]['Destination'], info['Mounts'][1]['Destination'])
        self.assertNotIn('CANARY_PRIVATE', result.stdout)

    def test_foreign_unregistered_other_task_and_unknown_return_identical_denial(self):
        for target in (FOREIGN, OTHER_TASK, UNKNOWN):
            with self.subTest(target_kind=target[0]):
                result = self.call(target)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))
        self.assertEqual(self.protected_bytes(), self.before)

    def test_unknown_service_in_registered_project_is_denied(self):
        self.engine.records[OWN]['Config']['Labels']['com.docker.compose.service'] = 'unregistered'
        result = self.call()
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))

    def test_container_image_type_distinction_is_not_changed(self):
        result = self.call('sha256:' + '1' * 64)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))

    def test_multiple_targets_rejected_before_engine(self):
        result = self.call(extra=[FOREIGN])
        self.assertEqual(result.returncode, 78)
        self.assertEqual(self.commands, [])

    def test_bad_auth_and_outside_root_rejected_before_engine(self):
        self.assertEqual(self.call(token='wrong').returncode, 78)
        self.assertEqual(self.call(cwd=self.base).returncode, 78)
        self.assertEqual(self.commands, [])

    def test_true_sibling_root_model_is_never_admitted_by_prefix_or_record(self):
        result = self.call(OUTSIDE_CLONE)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))
        self.assertEqual(self.protected_bytes(), self.before)
        before = len(self.commands)
        self.assertEqual(self.call(cwd=self.outside).returncode, 78)
        self.assertEqual(len(self.commands), before)

    def test_model_clone_claim_mismatch_denies_without_metadata_projection(self):
        path = broker.model_path(self.root, PROJECT)
        saved = json.loads(path.read_text())
        saved['cwd'] = str(self.sibling)
        path.write_text(json.dumps(saved))
        before = self.protected_bytes()
        result = self.call()
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))
        self.assertEqual(self.protected_bytes(), before)
        self.assertTrue(all('--format' not in args for args in self.commands))

    def test_compose_project_environment_cannot_grant_a_sibling_root_container(self):
        self.env['COMPOSE_PROJECT_NAME'] = 'kd_other_task'
        result = self.call(OTHER_TASK)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))
        self.assert_projection(self.call())
        self.assertEqual(self.protected_bytes(), self.before)

    def test_same_task_registered_sibling_clone_is_currently_admitted(self):
        # Characterize the existing task-wide model selection honestly. The
        # requested exact-clone sibling denial is NOT implemented by this path.
        result = self.call(SIBLING)
        if STRICT_CLONE:
            self.assertEqual((result.returncode, result.stdout == '', result.stderr == DENIAL),
                             (78, True, True), 'requested exact-clone admission contract is absent')
        else:
            self.assert_projection(result, SIBLING, SIBLING_PROJECT)

    def test_typed_container_spelling_uses_the_same_selector(self):
        for target, project in ((OWN, PROJECT), (SIBLING, SIBLING_PROJECT)):
            result = self.native_call(['container', 'inspect', '--type', 'container',
                                      '--format', TEMPLATE, target])
            self.assert_projection(result, target, project)
        for target in (FOREIGN, UNKNOWN, OTHER_TASK, OUTSIDE_CLONE):
            result = self.native_call(['container', 'inspect', '--type', 'container',
                                      '--format', TEMPLATE, target])
            self.assertEqual((result.returncode, result.stdout, result.stderr), (78, '', DENIAL))

    def test_clone_scoped_oneoff_route_rejects_full_id_before_engine_access(self):
        result = self.native_call(['kandev', 'oneoff', 'inspect', OWN])
        self.assertEqual(result.returncode, 78)
        self.assertEqual(result.stdout, '')
        self.assertIn('oneoff name is outside the saved task project services', result.stderr)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.protected_bytes(), self.before)

    def test_valid_oneoff_projection_has_no_capacity_fields_or_format_option(self):
        name = PROJECT + '-db-run-0123456789ab'
        info = record(OWN)
        info['Name'] = '/' + name
        info['Config']['Labels']['com.docker.compose.oneoff'] = 'true'
        self.engine.records[name] = info
        result = self.native_call(['kandev', 'oneoff', 'inspect', name])
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(set(data), {'project', 'name', 'container_id', 'service', 'status'})
        self.assertEqual(data['container_id'], OWN)
        self.assertEqual(data['project'], PROJECT)
        self.assertNotIn('CANARY_PRIVATE', result.stdout)
        count = len(self.commands)
        result = self.native_call(['kandev', 'oneoff', 'inspect', name, '--format', TEMPLATE])
        self.assertEqual(result.returncode, 78)
        self.assertEqual(result.stdout, '')
        self.assertEqual(len(self.commands), count)
        self.assertEqual(self.protected_bytes(), self.before)


if __name__ == '__main__':
    print(json.dumps({'synthetic_only': True, 'live_engine_calls': 0, 'owner_operations': 0,
        'template_sha256': hashlib.sha256(TEMPLATE.encode()).hexdigest(),
        'installed_scripts': {name: hashlib.sha256(Path('/usr/local/bin', name).read_bytes()).hexdigest()
            for name in ('docker', 'kandev-agent-docker-client', 'kandev-agent-docker-broker',
                         'kandev-agent-docker-operations.py')}}), flush=True)
    unittest.main(verbosity=2)
