#!/usr/bin/env python3
"""Inert model-registration acceptance; never dispatch a network reservation.

Default: source broker with synthetic Compose rendering. --installed: installed
wrapper/client/broker and real Compose config, against a private synthetic broker
socket. Only the synthetic renderer omits the task guard (there is no live task
identity); validation, HMAC, claim ownership and model persistence remain real.
Every daemon call is rejected; ps is an empty synthetic response.
"""
import argparse
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
from unittest import mock


def qualify(installed=False):
    root = Path(__file__).resolve().parents[1]
    broker_path = (Path('/usr/local/bin/kandev-agent-docker-broker') if installed
                   else root / 'scripts/kandev-agent-docker-broker')
    loader = importlib.machinery.SourceFileLoader('registration_broker', str(broker_path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    broker = importlib.util.module_from_spec(spec)
    loader.exec_module(broker)
    calls = []
    with tempfile.TemporaryDirectory(prefix='kandev-model-registration-') as temporary:
        base = Path(temporary).resolve()
        task = base / 'task'
        private = task / '.kandev'
        private.mkdir(parents=True)
        project = 'kd_registration_inert'
        model = {
            'name': project,
            'services': {
                'db': {'image': 'alpine:3.20', 'volumes': [
                    {'type': 'volume', 'source': 'fixture-db', 'target': '/fixture'}]},
                'app': {'image': 'busybox:1.36'},
            },
            'networks': {'default': {'name': project + '_default', 'ipam': {}}},
            'volumes': {'fixture-db': {'name': project + '_fixture-db'}},
        }
        compose = private / 'docker-compose.task.yml'
        compose.write_text(json.dumps(model))
        broker.MODEL_DIR = base / 'models'
        key = b'synthetic-registration-key-never-a-live-credential'
        token = broker.expected_token(key, task)
        options = ['--project-directory', str(task), '-f', str(compose)]
        environment = {'COMPOSE_PROJECT_NAME': project}
        actual_tempfile = tempfile.NamedTemporaryFile

        def private_tempfile(*args, **kwargs):
            assert kwargs.pop('dir') == '/run/kandev-agent-docker'
            return actual_tempfile(*args, **kwargs, dir=base)

        def inert_command(args, cwd, **kwargs):
            calls.append(args)
            if args[0] == broker.GUARD_BIN:
                assert args[1:3] == ['--', broker.COMPOSE_PLUGIN]
                assert args[-3:] == ['config', '--format', 'json']
                assert '--project-directory' in args and str(compose) in args
                # Real parsing of synthetic input only. No live task/guard is
                # impersonated; never invoke a daemon or lifecycle operation.
                if installed:
                    result = subprocess.run(args[2:], cwd=cwd, env={
                        **os.environ, **kwargs['environment_overrides']},
                        capture_output=True, text=True, timeout=15)
                    return result.returncode, result.stdout, result.stderr
                return 0, json.dumps(model), ''
            assert args[:2] == [broker.DOCKER_BIN, 'compose'], args
            assert (args[-3:] == ['config', '--format', 'json']
                    or args[-4:] == ['ps', '-a', '--format', 'json']), args
            if 'config' in args:
                saved = json.loads(Path(args[args.index('-f') + 1]).read_text())
                return 0, json.dumps(saved), ''
            return 0, '[]\n', ''

        def request(arguments, supplied_token=token, cwd=task):
            return broker.handle_request({'task_root': str(task), 'cwd': str(cwd),
                'token': supplied_token, 'args': arguments,
                'compose_environment': environment}, key)

        def denied(function):
            try:
                function()
            except broker.BrokerError:
                return
            raise AssertionError('operation unexpectedly accepted')

        with mock.patch.object(broker, 'run_command', side_effect=inert_command), \
             mock.patch.object(broker, 'translate_to_host', side_effect=lambda path: path), \
             mock.patch.object(broker.tempfile, 'NamedTemporaryFile', side_effect=private_tempfile):
            denied(lambda: broker.load_scoped_model(task, task, project))
            denied(lambda: request(['compose', *options, 'config'], 'invalid'))
            assert not calls
            if installed:
                socket_path = base / 'broker.sock'
                with broker.ThreadedUnixServer(str(socket_path), broker.BrokerHandler) as server:
                    server.broker_key = key
                    thread = threading.Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    try:
                        env = {**os.environ, 'KANDEV_AGENT_GUARD_ACTIVE': '1',
                            'KANDEV_AGENT_GUARD_SCOPE': 'project',
                            'KANDEV_AGENT_DOCKER_ROOT': str(task),
                            'KANDEV_AGENT_DOCKER_SOCKET': str(socket_path),
                            'KANDEV_AGENT_DOCKER_TOKEN': token,
                            'COMPOSE_PROJECT_NAME': project}
                        env.pop('KANDEV_TASK_DOCKER_ACCESS', None)
                        ordinary = subprocess.run(['/usr/local/bin/docker', '--kandev-print-argv',
                            'compose', *options, 'config', '--format', 'json'],
                            cwd=task, env=env, capture_output=True, text=True, timeout=15)
                        assert ordinary.returncode == 0, ordinary.stderr
                        assert not broker.project_claim_path(project).exists()
                        assert not broker.model_path(task, project).exists()
                        assert not calls
                        env['KANDEV_TASK_DOCKER_ACCESS'] = 'restricted'
                        for tail in (['config', '--format', 'json'], ['ps', '-a', '--format', 'json']):
                            result = subprocess.run(['/usr/local/bin/docker', 'compose', *options, *tail],
                                cwd=task, env=env, input='', capture_output=True, text=True, timeout=15)
                            assert result.returncode == 0, result.stderr
                            assert not result.stderr, result.stderr
                            if tail[0] == 'config':
                                assert json.loads(result.stdout)['name'] == project
                            else:
                                assert json.loads(result.stdout) == []
                    finally:
                        server.shutdown()
                        thread.join(timeout=5)
                        assert not thread.is_alive()
            else:
                assert request(['compose', *options, 'config', '--format', 'json'])['returncode'] == 0
                assert request(['compose', *options, 'ps', '-a', '--format', 'json'])['returncode'] == 0
            loaded = broker.load_scoped_model(task, task, project)
            assert loaded['name'] == project
            assert loaded['networks'] == model['networks'], loaded['networks']
            assert loaded['volumes']['fixture-db']['name'] == project + '_fixture-db'
            assert len(loaded['services']) == 2
            assert {s['image'] for s in loaded['services'].values()} == {'alpine:3.20', 'busybox:1.36'}
            assert all(not s.get('ports') for s in loaded['services'].values())
            assert all(m['type'] != 'bind' for s in loaded['services'].values()
                       for m in s.get('volumes', []))
            sibling = task / 'sibling'
            sibling.mkdir()
            denied(lambda: broker.load_scoped_model(task, sibling, project))
            denied(lambda: broker.load_scoped_model(base, task, project))
            dangerous = json.loads(json.dumps(model))
            dangerous['services']['app']['privileged'] = True
            denied(lambda: broker.validate_model(dangerous, task, task, task, project))
        identities = {str(broker_path): hashlib.sha256(broker_path.read_bytes()).hexdigest()}
        if installed:
            identities.update({str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (Path('/usr/local/bin/docker'), Path('/usr/local/bin/kandev-agent-docker-client'))})
        print(json.dumps({'result': 'PASS', 'installed': installed, 'source_sha256': identities,
            'verified': ['standard route leaves no claim', 'restricted config registers model',
                'restricted ps loads same model', 'reservation model lookup succeeds',
                'wrong token/task/clone and privileged model denied'] if installed else
                ['config registers model', 'ps loads same model', 'wrong token/task/clone and privileged model denied'],
            'daemon_calls': 0, 'reservation_dispatches': 0, 'live_task_operations': 0}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', action='store_true')
    qualify(parser.parse_args().installed)
