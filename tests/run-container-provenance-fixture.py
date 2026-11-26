#!/usr/bin/env python3
"""N387 offline public-code fixture; never uses docker exec or a live socket.

PUBLIC_CACHE must contain the separately verified fixed public-code archive.
All writes occur in an empty user/network namespace. No owner tree is mounted.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('public_cache', type=Path)
parser.add_argument('mode', choices=['provenance', 'legacy', 'subset', 'image', 'workdir',
                                    'capture', 'history', 'lifecycle', 'volume'])
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
pins = {
    'docker': 'd05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41',
    'kandev-agent-docker-client': 'fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133',
    'kandev-agent-docker-broker': '9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91',
    'kandev-agent-docker-operations.py': '25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf',
    'native-docker': '4b3afc083d4b1424fa12af5220d14dde7ae3690f3f0080c45301b3f4481ce003',
    'native-compose': 'af426722a8af5de812fcee30cc1c39f0639f5f723cbadefb25e5d4db054064cf',
    'native-buildx': 'c928ca76b5f4417029086635d8aa34145e6df2c4ab4b2727c6564c51bca47bd0',
}
for name, expected in pins.items():
    assert hashlib.sha256((args.public_cache / name).read_bytes()).hexdigest() == expected, name
candidate = root / 'scripts/kandev-agent-docker-operations.py'
assert hashlib.sha256(candidate.read_bytes()).hexdigest() == 'fbe379ae1c5174aeb619f010058ab5c855a98ea24a1ef11bbc290d066bbfc1e8'
files = ['tests/test-container-provenance.py', 'tests/test-clone-container-metadata.py',
         'tests/test-attested-container-metadata.py', 'tests/test-task-image-inspect.py',
         'tests/test-image-optional-workdir.py', 'tests/test-compose-build-capture.py',
         'tests/test-fresh-build-bootstrap.py', 'tests/test-build-history.py',
         'tests/test-task-lifecycle.py', 'tests/test-volume-preservation.py',
         'scripts/kandev-task-preview-issue', 'scripts/kandev-test-worker.py',
         'tests/fixtures/task-preview-issue-template.json',
         'docs/container-capacity-e642c159/pass2/fixture.py']
payload = {name: (root / name).read_text() for name in files}
for name in ('docker', 'kandev-agent-docker-client', 'kandev-agent-docker-broker'):
    payload['public/' + name] = (args.public_cache / name).read_text()
payload['public/kandev-agent-docker-operations.py'] = candidate.read_text()
bootstrap = r'''
import json, pathlib, os, shutil, sys
os.umask(0o077)
p=json.load(sys.stdin)
base=pathlib.Path('/fixture-platform')
for name,source in p.items():
 target=(pathlib.Path('/usr/local/bin')/name[7:]) if name.startswith('public/') else base/name
 target.parent.mkdir(parents=True,exist_ok=True);target.write_text(source);target.chmod(0o555)
for source,target in {
 'docs/container-capacity-e642c159/pass2/fixture.py':'legacy-capacity.py',
 'tests/test-clone-container-metadata.py':'strict-capacity.py',
 'tests/test-attested-container-metadata.py':'attested-capacity.py',
 'tests/test-fresh-build-bootstrap.py':'test-fresh-build-bootstrap.py',
 'scripts/kandev-task-preview-issue':'preview-issuer.py',
 'tests/fixtures/task-preview-issue-template.json':'preview-template.json'}.items():
 shutil.copyfile(base/source,pathlib.Path('/tmp')/target)
shutil.copyfile('/usr/local/bin/kandev-agent-docker-operations.py',base/'scripts/kandev-agent-docker-operations.py')
shutil.copyfile(base/'scripts/kandev-test-worker.py','/usr/local/bin/kandev-test-worker.py')
for name in (() if sys.argv[1]=='volume' else ('compose','buildx')):
 target=pathlib.Path('/usr/libexec/docker/cli-plugins/docker-'+name)
 shutil.copyfile('/fixture-native/'+name,target);target.chmod(0o555)
backend=pathlib.Path('/app/apps/backend/bin/kandev')
shutil.copyfile('/usr/bin/python3',backend);backend.chmod(0o555)
mode=sys.argv[1]
commands={
 'provenance':[str(base/'tests/test-container-provenance.py')],
 'legacy':['/tmp/strict-capacity.py','--legacy-only'],
 'subset':['/tmp/attested-capacity.py'],
 'image':[str(base/'tests/test-task-image-inspect.py'),'--installed'],
 'workdir':[str(base/'tests/test-image-optional-workdir.py')],
 'capture':[str(base/'tests/test-compose-build-capture.py'),'--isolated','--installed'],
 'history':[str(base/'tests/test-build-history.py'),'--isolated','--reader-installed'],
 'lifecycle':[str(base/'tests/test-task-lifecycle.py'),'--isolated','--installed'],
 'volume':[str(base/'tests/test-volume-preservation.py')]}
executable=str(backend) if mode=='lifecycle' else '/usr/bin/python3'
os.execv(executable,['__backend' if mode=='lifecycle' else executable,'-I',*commands[mode]])
'''
# The volume suite has a real permission-denial oracle; namespace root would
# legitimately skip it. It uses only source/private files, never native tools.
fixture_uid = '1000' if args.mode == 'volume' else '0'
argv = ['bwrap', '--unshare-user', '--uid', fixture_uid, '--gid', fixture_uid, '--unshare-net',
        '--tmpfs', '/', '--ro-bind', '/usr', '/usr', '--tmpfs', '/usr/local/bin',
        '--ro-bind', '/lib', '/lib', '--ro-bind', '/lib64', '/lib64',
        '--ro-bind', '/bin', '/bin', '--proc', '/proc', '--dev', '/dev',
        '--dir', '/etc', '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache',
        '--dir', '/run', '--dir', '/tmp', '--dir', '/data/tasks',
        '--dir', '/app/apps/backend/bin', '--die-with-parent', '--clearenv',
        '--setenv', 'PATH', '/usr/local/bin:/usr/bin:/bin', '--chdir', '/tmp',
        '--ro-bind', str(args.public_cache.resolve() / 'native-docker'), '/usr/bin/docker',
        '--tmpfs', '/usr/libexec/docker/cli-plugins',
        '--ro-bind', str(args.public_cache.resolve() / 'native-compose'), '/fixture-native/compose',
        '--ro-bind', str(args.public_cache.resolve() / 'native-buildx'), '/fixture-native/buildx',
        '/usr/bin/python3', '-I', '-c', bootstrap, args.mode]
raise SystemExit(subprocess.run(argv, input=json.dumps(payload).encode(), timeout=240).returncode)
