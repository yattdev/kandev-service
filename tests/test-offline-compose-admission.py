#!/usr/bin/env python3
"""Qualify restricted offline-build framing without an engine build or live task."""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import mock

installed = '--installed' in sys.argv
root = Path(__file__).resolve().parents[1]
path = Path('/usr/local/bin/kandev-agent-docker-broker') if installed else root / 'scripts/kandev-agent-docker-broker'
loader = importlib.machinery.SourceFileLoader('offline_admission_broker', str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
broker = importlib.util.module_from_spec(spec)
loader.exec_module(broker)

with tempfile.TemporaryDirectory(prefix='kandev-offline-admission-') as temporary:
    base = Path(temporary).resolve()
    task = base / 'task'
    private = task / '.kandev'
    snapshot = private / 'frozen-source'
    snapshot.mkdir(parents=True)
    (snapshot / 'metadata.txt').write_text('synthetic-public-metadata-only\n')
    project = 'kd_offline_admission_fixture'
    local_tag = 'kd_offline_prior_fixture_app:locked'
    image_id = 'sha256:' + 'a' * 64
    base_model = {'services': {'db': {'image': 'fixture.invalid/db:local'}, 'app': {'image': image_id}}}
    build = {'context': str(snapshot), 'network': 'none', 'pull': False,
             'args': {'EXPECTED_ENGINE_IMAGE_ID': image_id, 'EXPECTED_LOCK_SHA256': 'b' * 64},
             'dockerfile_inline': 'FROM ' + local_tag + '\nWORKDIR /opt/current\nCOPY . /opt/current/\nRUN ["/usr/local/bin/php", "-n", "-r", "echo \'inert metadata check only\';"]\n'}
    overlay = {'services': {'app': {'build': build}}}
    base_file, overlay_file = private / 'base.yml', private / 'offline.yml'
    base_file.write_text(json.dumps(base_model))
    overlay_file.write_text(json.dumps(overlay))
    args = ['compose', '--project-directory', str(task), '-f', str(base_file), '-f', str(overlay_file),
            'build', '--pull=false', '--no-cache', 'app']
    replay = []
    render = []
    key = b'private-synthetic-offline-admission-key'
    request = {'task_root': str(task), 'cwd': str(task), 'token': broker.expected_token(key, task),
               'args': args, 'compose_environment': {'COMPOSE_PROJECT_NAME': project}}
    real_tempfile = tempfile.NamedTemporaryFile

    def private_tempfile(*args, **kwargs):
        assert kwargs.pop('dir') == '/run/kandev-agent-docker'
        return real_tempfile(*args, **kwargs, dir=base)

    def command(argv, cwd, **kwargs):
        if argv[0] == broker.GUARD_BIN:
            render.append(argv)
            assert argv[1:3] == ['--', broker.COMPOSE_PLUGIN]
            assert argv[-3:] == ['config', '--format', 'json']
            assert str(base_file) in argv and str(overlay_file) in argv
            if installed:
                result = subprocess.run(argv[2:], cwd=cwd, env={**os.environ, **kwargs['environment_overrides']},
                                        capture_output=True, text=True, timeout=15)
                return result.returncode, result.stdout, result.stderr
            return 0, json.dumps({'services': {'db': base_model['services']['db'],
                'app': {'image': image_id, 'build': build}}}), ''
        assert argv[:2] == [broker.DOCKER_BIN, 'compose']
        assert argv[-4:] == ['build', '--pull=false', '--no-cache', 'app']
        model = json.loads(Path(argv[argv.index('-f') + 1]).read_text())
        app = model['services']['app']
        assert app['image'] == project + '_app:latest'
        assert app['build']['network'] == 'none'
        assert app['build'].get('pull', False) is False
        assert app['build']['context'] == str(snapshot)
        assert app['build']['dockerfile_inline'] == build['dockerfile_inline']
        assert app['build']['args']['EXPECTED_ENGINE_IMAGE_ID'] == image_id
        assert model['services']['db']['image'] == base_model['services']['db']['image']
        replay.append(argv)
        return 0, 'INERT_REPLAY_ONLY_NO_ENGINE_BUILD\n', ''

    with mock.patch.object(broker, 'MODEL_DIR', base / 'models'), \
         mock.patch.object(broker, 'translate_to_host', side_effect=lambda p: p), \
         mock.patch.object(broker, 'run_command', side_effect=command), \
         mock.patch.object(broker.tempfile, 'NamedTemporaryFile', side_effect=private_tempfile):
        result = broker.handle_request(request, key)
        assert result['returncode'] == 0 and result['project'] == project
        assert len(render) == 1 and len(replay) == 1
        saved = broker.load_scoped_model(task, task, project)
        assert saved['services']['app']['build']['network'] == 'none'
        for forbidden, value in [('additional_contexts', {'foreign': 'docker-image://other'}),
                                 ('cache_from', ['type=registry,ref=other']),
                                 ('ssh', ['default']), ('secrets', ['secret']),
                                 ('entitlements', ['network.host'])]:
            bad = json.loads(json.dumps(saved))
            bad['services']['app']['build'][forbidden] = value
            try:
                broker.validate_model(bad, task, task, task, project)
            except broker.BrokerError:
                pass
            else:
                raise AssertionError('forbidden build input admitted: ' + forbidden)
        for flag in ('--builder=other', '--ssh=default', '--secret=id=secret'):
            try:
                broker.split_compose_args([*args[:-1], flag, 'app'], task, task)
            except broker.BrokerError:
                pass
            else:
                raise AssertionError('forbidden caller build flag admitted: ' + flag)
        before = len(replay)
        try:
            broker.handle_request({**request, 'token': 'wrong'}, key)
        except broker.BrokerError:
            pass
        else:
            raise AssertionError('wrong caller token admitted')
        assert len(replay) == before

print(json.dumps({'result': 'PASS', 'installed_parser': installed,
    'broker_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
    'qualified': ['same-root alias and explicit project directory', 'two-file model render',
        'local inline Dockerfile, literal args, network none and pull false retained',
        'selected app-only replay with --pull=false --no-cache', 'forbidden inputs and wrong caller denied'],
    'real_engine_calls': 0, 'builds': 0, 'pulls': 0, 'live_task_operations': 0,
    'limit': 'source/installed-parser admission only; no actual base resolution or vendor/autoload acceptance'}, indent=2))
