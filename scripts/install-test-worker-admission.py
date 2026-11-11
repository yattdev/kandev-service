#!/usr/bin/env python3
"""Install reviewed local admission scripts and explicitly accept existing MAIN.

No image rebuild, provider lifecycle operation, credential or private source is
used. This operator entrypoint is not exposed to guarded agents.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
FILES = ('kandev-test-worker.py', 'kandev-agent-docker-operations.py', 'kandev-agent-docker-client')
EXPECTED_CORE = [
    '142d4d43eb1e82f6748fe1a8f62bffa9d81d563ae7006e701a52d7abb50a0d75  /app/apps/backend/bin/kandev',
    'c11380c778843df5c1f1052a59ebcaba371c7a68b2f33e1d51e5a9e363b8fa26  /usr/local/bin/agentctl',
]
EXPECTED = {
    'task_id': '63034467-16d2-40bf-8bf4-404e06a60297',
    'workspace_id': '25f53734-5aea-490e-b7ba-d5da6fe821dd',
    'session_id': 'a8f5343a-d7f8-49ec-a338-d7f76af2191e',
    'incarnation': 'ba808b3e-6ef1-49f3-82b8-65028919fe87',
    'environment_id': '49a07aec-5455-47e5-9ade-e68defa546f8',
    'ownership_generation': 1,
    'execution_id': '042cfd33-1419-4bbb-bcfc-d4e1e8e23939',
    'execution_workspace_path': '/data/tasks/8353-establish-the-i_lmgwxk88',
}

INSTALL = r'''
import base64,hashlib,json,os,stat,sys
from pathlib import Path
def require(condition):
 if not condition: raise RuntimeError('operator maintenance precondition failed')
bundle=json.load(sys.stdin)
require(set(bundle)=={'operation_id','files'})
require(set(bundle['files'])=={'kandev-test-worker.py','kandev-agent-docker-operations.py','kandev-agent-docker-client'})
backup=Path('/data/test-workers/control-backups')/bundle['operation_id']
backup.mkdir(mode=0o700,parents=True,exist_ok=False)
previous={}
for name,record in bundle['files'].items():
 data=base64.b64decode(record['bytes'],validate=True)
 require(hashlib.sha256(data).hexdigest()==record['sha256'])
 path=Path('/usr/local/bin')/name
 info=path.stat(follow_symlinks=False)
 require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode & 0o022)
 old=path.read_bytes(); (backup/name).write_bytes(old); (backup/name).chmod(0o400)
 previous[name]={'sha256':hashlib.sha256(old).hexdigest(),'mode':stat.S_IMODE(info.st_mode)}
(backup/'manifest.json').write_text(json.dumps(previous,sort_keys=True))
# Upgrade order keeps old clients functional during partial installation.
for name in ('kandev-test-worker.py','kandev-agent-docker-operations.py','kandev-agent-docker-client'):
 path=Path('/usr/local/bin')/name
 temporary=path.with_name('.'+name+'.'+bundle['operation_id'])
 fd=os.open(temporary,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o555)
 with os.fdopen(fd,'wb') as stream:
  stream.write(base64.b64decode(bundle['files'][name]['bytes'],validate=True)); stream.flush(); os.fsync(stream.fileno())
 os.replace(temporary,path)
print(json.dumps({'operation_id':bundle['operation_id'],'previous':previous,'installed':{k:v['sha256'] for k,v in bundle['files'].items()}},sort_keys=True))
'''

COLLECT = r'''
import json,os,runpy,select,socket,struct,sys
from pathlib import Path
def require(condition):
 if not condition: raise RuntimeError('operator maintenance precondition failed')
expected=json.load(sys.stdin)
module=runpy.run_path('/usr/local/bin/kandev-test-worker.py')
root=Path(expected['execution_workspace_path'])
# No application message or credential is sent/read. Only kernel peer identity.
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
 connection.connect('/run/kandev-agent-docker/broker.sock')
 broker_pid=struct.unpack('3i',connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[0]
 broker_fd=connection.getsockopt(socket.SOL_SOCKET,77)
 try:
  import sqlite3
  with sqlite3.connect('file:/data/data/kandev.db?mode=ro',uri=True,timeout=5) as db:
   rows=db.execute('SELECT local_pid FROM executors_running WHERE task_id=? AND session_id=? AND agent_execution_id=?',(expected['task_id'],expected['session_id'],expected['execution_id'])).fetchall()
  require(len(rows)==1 and rows[0][0]>0)
  controller_pid=rows[0][0]; children=set()
  for thread in (Path('/proc')/str(controller_pid)/'task').iterdir():
   try: children.update(map(int,(thread/'children').read_text().split()))
   except (OSError,ValueError): pass
  require(len(children)<=8192)
  matches=[]
  for pid in children:
   path=Path('/proc')/str(pid)
   try:
    if os.readlink(path/'cwd')!=str(root): continue
    if os.path.basename(os.readlink(path/'exe'))!='bwrap': continue
    with open(path/'environ','rb') as stream: ids=module['native_launch_ids'](stream.read(1024*1024+1))
    if any(ids[k]!=expected[k] for k in ('task_id','session_id','execution_id')): continue
    matches.append(pid)
   except OSError: continue
  require(len(matches)==1)
  snapshot=module['native_binding_snapshot']('/data/data/kandev.db',root,matches[0],broker_pid)
  require(snapshot['owner']==expected)
  representative=None
  for thread in (Path('/proc')/str(matches[0])/'task').iterdir():
   for pid in map(int,(thread/'children').read_text().split()):
    try:
     child=module['process'](pid)
     if child['mnt']!=snapshot['anchor']['mnt'] and child['userns']!=snapshot['anchor']['userns']:
      module['native_state_hidden'](pid,Path('/data/test-workers')); representative=pid; break
    except OSError: continue
  require(representative is not None)
  require(module['native_binding_snapshot']('/data/data/kandev.db',root,matches[0],broker_pid)==snapshot)
  require(not select.select([broker_fd],[],[],0)[0])
  print(json.dumps({'binding':snapshot,'guard_state_hidden':True,'native_probe_run':False},sort_keys=True))
 finally:os.close(broker_fd)
'''

ACCEPT = r'''
import hashlib,json,os,stat,sys,time,uuid
from pathlib import Path
def require(condition):
 if not condition: raise RuntimeError('operator maintenance precondition failed')
proposal=json.load(sys.stdin); binding=proposal['binding']
require(proposal['guard_state_hidden'] is True and proposal['native_probe_run'] is False)
for name,key in [('kandev-test-worker.py','control_sha256'),('kandev-agent-docker-operations.py','transport_sha256'),('kandev-agent-docker-client','client_sha256')]:
 path=Path('/usr/local/bin')/name
 info=path.stat(follow_symlinks=False)
 require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode & 0o022)
 require(hashlib.sha256(path.read_bytes()).hexdigest()==binding[key])
require(hashlib.sha256(Path('/etc/kandev/test-workers.json').read_bytes()).hexdigest()==binding['policy_sha256'])
directory=Path('/data/test-workers/native-bindings'); directory.mkdir(mode=0o755,exist_ok=True)
info=directory.stat(follow_symlinks=False)
require(stat.S_ISDIR(info.st_mode) and info.st_uid==0 and not info.st_mode & 0o022)
require(directory.resolve(strict=True)==directory)
now=time.time()
record={'version':3,'acceptance_id':str(uuid.uuid4()),'accepted':True,'accepted_at':now,'expires_at':now+86400,'binding':binding}
path=directory/(hashlib.sha256(os.fsencode(binding['root'])).hexdigest()+'.json')
raw=(json.dumps(record,sort_keys=True)+'\n').encode()
fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o444)
with os.fdopen(fd,'wb') as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
fd=os.open(directory,os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'acceptance_id':record['acceptance_id'],'receipt_sha256':hashlib.sha256(raw).hexdigest(),'expires_at':record['expires_at'],'native_caller_qualified':False},sort_keys=True))
'''


def command(args, data=None):
    result = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        # No exception stderr or rejected record contents are reflected.
        raise RuntimeError('operator step failed (exit %d); inspect exact installation state; do not replay acceptance' % result.returncode)
    return result.stdout


def container(code, value, user):
    return json.loads(command(['docker', 'exec', '--user', user, '-i', 'kandev', 'python3', '-I', '-c', code],
                              json.dumps(value).encode()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed-manifest', type=Path, required=True)
    parser.add_argument('--accept-existing-main', action='store_true', required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    if command(['git', '-C', str(ROOT), 'branch', '--show-current']).strip() != b'main':
        raise RuntimeError('deployment maintenance requires main')
    manifest = json.loads(args.reviewed_manifest.read_text())
    reviewed_names = set(FILES) | {Path(__file__).name}
    if (set(manifest) != {'version', 'files'} or manifest['version'] != 2
            or set(manifest['files']) != reviewed_names):
        raise RuntimeError('reviewed manifest schema differs')
    captures = {}
    for name in reviewed_names:
        captures[name] = (ROOT / 'scripts' / name).read_bytes()
        if hashlib.sha256(captures[name]).hexdigest() != manifest['files'][name]:
            raise RuntimeError('reviewed artifact revision differs')
    files = {}
    for name in FILES:
        data = captures[name]
        files[name] = {'bytes': base64.b64encode(data).decode(), 'sha256': hashlib.sha256(data).hexdigest()}
    before = json.loads(command(['docker', 'inspect', 'kandev', '--format', '{{json .State}}']))
    core_before = command(['docker', 'exec', 'kandev', 'sha256sum', '/app/apps/backend/bin/kandev', '/usr/local/bin/agentctl']).decode().splitlines()
    if core_before != EXPECTED_CORE:
        raise RuntimeError('installed core differs from the independently qualified official artifacts')
    operation_id = str(uuid.uuid4())
    evidence = {'version': 2, 'operation_id': operation_id, 'operator_host_uid': os.getuid(),
                'reviewed_manifest': manifest, 'expected_owner': EXPECTED,
                'state': 'PREPARED', 'installed': False,
                'backup_location': '/data/test-workers/control-backups/' + operation_id,
                'activation_scope': 'exact existing MAIN only; finite 24 hours; no automatic renewal',
                'core_binary_hashes_before': core_before,
                'main_and_broker_restarted': False, 'native_probe_run': False,
                'native_caller_qualified': False, 'product_tests_run': False}
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    def save():
        staged = args.evidence.with_name('.' + args.evidence.name + '.' + operation_id)
        with staged.open('w') as stream:
            json.dump(evidence, stream, indent=2, sort_keys=True)
            stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        os.replace(staged, args.evidence)
    save()
    try:
        evidence['state'] = 'INSTALLING_LOCAL_SCRIPTS'; save()
        evidence['installation'] = container(INSTALL, {'operation_id': operation_id, 'files': files}, '0')
        evidence['installed'] = True
        evidence['state'] = 'LOCAL_SCRIPTS_INSTALLED'; save()
        proposal = container(COLLECT, EXPECTED, 'kandev')
        evidence['structural_evidence'] = proposal
        evidence['state'] = 'STRUCTURAL_PREFLIGHT_VERIFIED'; save()
        after = json.loads(command(['docker', 'inspect', 'kandev', '--format', '{{json .State}}']))
        core_after = command(['docker', 'exec', 'kandev', 'sha256sum', '/app/apps/backend/bin/kandev', '/usr/local/bin/agentctl']).decode().splitlines()
        if before['Pid'] != after['Pid'] or before['StartedAt'] != after['StartedAt'] or core_before != core_after:
            raise RuntimeError('deployment or core identity changed; acceptance is not established')
        if container(COLLECT, EXPECTED, 'kandev') != proposal:
            raise RuntimeError('runtime changed before acceptance; do not claim native readiness')
        evidence['core_unchanged'] = True
        evidence['core_binary_hashes_after'] = core_after
        evidence['state'] = 'ACCEPTANCE_COMMIT_REQUESTED'; save()
        # A lost result is UNKNOWN, never permission to repeat this operation.
        acceptance = container(ACCEPT, proposal, '0')
        evidence['explicit_exact_runtime_acceptance'] = acceptance
        evidence['state'] = 'EXACT_RUNTIME_ACCEPTED_NATIVE_PROBE_PENDING'; save()
    except Exception:
        evidence['failed_or_unknown_stage'] = evidence['state']
        evidence['state'] = 'FAILED_OR_UNKNOWN_DO_NOT_REPLAY'
        save()
        raise
    print(json.dumps({'installed': True, 'core_unchanged': True, 'native_probe_required': True,
                      'evidence': str(args.evidence), 'acceptance_id': acceptance['acceptance_id']}, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('Native admission installation incomplete: ' + str(error), file=sys.stderr)
        sys.exit(78)
