#!/usr/bin/env python3
"""Reviewed local generation-6 selected-closure upgrade. No core or session restart."""
import argparse
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import stat
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
FILES = ('kandev-test-worker.py', 'kandev-agent-docker-operations.py', 'kandev-agent-docker-client')
POLICY_NAME = 'test-worker-v6-selected-policy.json'
BASE_POLICY_NAME = 'test-worker-v5-base-policy.json'
BASE_INSTALLER = 'install-test-worker-admission.py'
OLD_POLICY_SHA = '4655089a4c82325ce3341f6a65e32e9de991cd8381a5d02060d08cdce25a18c2'
EXPECTED_CORE = [
 '6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b  /app/apps/backend/bin/kandev',
 '933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917  /usr/local/bin/agentctl',
]
EXPECTED_EXECUTION = '8b50332f-2e4c-46a0-8f24-0dfce32785b4'

INSTALL_SELECTED = r"""
import base64,hashlib,json,os,stat,sys
from pathlib import Path
def require(v):
 if not v:raise RuntimeError('selected activation publication precondition failed')
data=json.load(sys.stdin);raw=base64.b64decode(data['bytes'],validate=True)
require(hashlib.sha256(raw).hexdigest()==data['sha256'])
policy=json.loads(raw)
require(set(policy)=={'version','enabled','metadata_scope','base_policy_sha256','control_sha256'}
 and type(policy['version']) is int and policy['version']==1 and policy['enabled'] is True
 and policy['metadata_scope']=='selected-closure-v2'
 and policy['base_policy_sha256']==data['base_policy_sha256']
 and policy['control_sha256']==hashlib.sha256(Path('/usr/local/bin/kandev-test-worker.py').read_bytes()).hexdigest())
parent=Path('/data/test-workers/activation');parent.mkdir(mode=0o755,exist_ok=True)
info=parent.lstat();require(stat.S_ISDIR(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022 and parent.resolve()==parent)
path=parent/'selected-source-v6.json'
fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o444)
with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'path':str(path),'sha256':data['sha256'],'enabled':True,'metadata_scope':'selected-closure-v2'}))
"""

GATE = r"""
import base64,hashlib,json,os,stat,sys
from pathlib import Path
def require(value):
 if not value: raise RuntimeError('policy gate precondition failed')
data=json.load(sys.stdin); path=Path('/etc/kandev/test-workers.json')
fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,'rb') as stream:
 info=os.fstat(stream.fileno());require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode & 0o022 and info.st_nlink==1 and info.st_size<=1048576)
 old=stream.read(1048577);require(len(old)<=1048576)
require(hashlib.sha256(old).hexdigest()==data['expected_prior_sha256'])
wanted=base64.b64decode(data['policy_bytes'],validate=True)
require(hashlib.sha256(wanted).hexdigest()==data['policy_sha256'])
a=json.loads(old);b=json.loads(wanted)
require(b['enabled'] is True and {k:v for k,v in b.items() if k not in ('enabled','approved_images','runner_image')}=={k:v for k,v in a.items() if k not in ('enabled','approved_images','runner_image')})
require(all(b['approved_images'].get(k)==v for k,v in a['approved_images'].items()))
backup=Path('/data/test-workers/policy-upgrades')/data['operation_id'];backup.mkdir(mode=0o700,parents=True,exist_ok=False)
with (backup/'before.json').open('xb') as stream:stream.write(old);stream.flush();os.fsync(stream.fileno())
(backup/'before.json').chmod(0o400)
fd=os.open(backup,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
b['enabled']=False;disabled=(json.dumps(b,indent=2,sort_keys=True)+'\n').encode()
temporary=path.with_name('.test-workers-disabled-'+data['operation_id'])
fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o444)
with os.fdopen(fd,'wb') as stream:stream.write(disabled);stream.flush();os.fsync(stream.fileno())
os.replace(temporary,path)
fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'previous_policy_sha256':hashlib.sha256(old).hexdigest(),'disabled_policy_sha256':hashlib.sha256(disabled).hexdigest(),'backup':str(backup)}))
"""

OBSERVE = r"""
import json,stat
from pathlib import Path
jobs=[]
for path in Path('/data/test-workers').glob('*.json'):
 if path.name=='instance.json':continue
 info=path.lstat()
 if not stat.S_ISREG(info.st_mode) or info.st_size>1048576:raise RuntimeError('ledger metadata unavailable')
 data=json.loads(path.read_text())
 if data.get('cleaned') is not True:jobs.append({'id':data.get('id'),'state':data.get('state')})
print(json.dumps({'observed_noncleaned_jobs':jobs,'atomic_admission_quiescence_claimed':False}))
"""

ENABLE = r"""
import base64,hashlib,json,os,stat,sys
from pathlib import Path
data=json.load(sys.stdin);path=Path('/etc/kandev/test-workers.json')
fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,'rb') as stream:
 info=os.fstat(stream.fileno())
 if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode & 0o022 or info.st_nlink!=1 or info.st_size>1048576:raise RuntimeError('policy publication custody differs')
 current=stream.read(1048577)
if hashlib.sha256(current).hexdigest()!=data['disabled_policy_sha256']:raise RuntimeError('disabled policy changed')
raw=base64.b64decode(data['policy_bytes'],validate=True)
if hashlib.sha256(raw).hexdigest()!=data['policy_sha256'] or json.loads(raw)['enabled'] is not True:raise RuntimeError('reviewed policy differs')
temporary=path.with_name('.test-workers-enabled-'+data['operation_id'])
fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o444)
with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
os.replace(temporary,path)
fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'enabled_policy_sha256':hashlib.sha256(raw).hexdigest()}))
"""


def reviewed_base(source):
 namespace={'__file__':str(ROOT/'scripts'/BASE_INSTALLER),'__name__':'reviewed_base_installer'}
 exec(compile(source,namespace['__file__'],'exec'),namespace)
 return namespace


def acceptance_v6(source):
 old_version,old_path="record={'version':3",".hexdigest()+'.json')"
 if source.count(old_version)!=1 or source.count(old_path)!=1:raise RuntimeError('reviewed acceptance transformation differs')
 result=source.replace(old_version,"record={'version':6").replace(old_path,".hexdigest()+'.v6.json')")
 anchor="directory=Path('/data/test-workers/native-bindings')"
 if source.count(anchor)!=1:raise RuntimeError('reviewed acceptance anchor differs')
 result=result.replace(anchor,"require(hashlib.sha256(Path('/data/test-workers/activation/selected-source-v6.json').read_bytes()).hexdigest()==binding['selected_policy_sha256'])\n"+anchor)
 compile(result,'<reviewed-generation6-acceptance>','exec')
 return result


@contextmanager
def deployment_lock():
 path=Path(os.environ.get('KANDEV_DEPLOY_LOCK') or str(Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')/'kandev-safe-deploy.lock'))
 path.parent.mkdir(parents=True,exist_ok=True)
 fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
 try:
  info=os.fstat(fd)
  if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1:raise RuntimeError('deployment lock custody differs')
  fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  yield str(path)
 finally:os.close(fd)


def install(lock_path):
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--reviewed-manifest',type=Path,required=True)
 parser.add_argument('--accept-existing-main',action='store_true',required=True)
 parser.add_argument('--evidence',type=Path,required=True)
 args=parser.parse_args()
 manifest=json.loads(args.reviewed_manifest.read_text())
 names=set(FILES)|{POLICY_NAME,BASE_POLICY_NAME,BASE_INSTALLER,Path(__file__).name}
 if set(manifest)!={'version','files'} or type(manifest['version']) is not int or manifest['version']!=6 or not isinstance(manifest['files'],dict) or set(manifest['files'])!=names:raise RuntimeError('review manifest schema differs')
 captures={}
 for name in names:
  source=ROOT/'docs/test-worker-evidence'/name if name in (POLICY_NAME,BASE_POLICY_NAME) else ROOT/'scripts'/name
  captures[name]=source.read_bytes()
  if hashlib.sha256(captures[name]).hexdigest()!=manifest['files'][name]:raise RuntimeError('reviewed artifact differs')
 namespace=reviewed_base(captures[BASE_INSTALLER])
 expected={**namespace['EXPECTED'],'execution_id':EXPECTED_EXECUTION}
 accept=acceptance_v6(namespace['ACCEPT'])
 command,container=namespace['command'],namespace['container']
 if command(['git','-C',str(ROOT),'branch','--show-current']).strip()!=b'main':raise RuntimeError('main required')
 core_args=['docker','exec','kandev','sha256sum','/app/apps/backend/bin/kandev','/usr/local/bin/agentctl']
 before=json.loads(command(['docker','inspect','kandev','--format','{{json .State}}']))
 core=command(core_args).decode().splitlines()
 if core!=EXPECTED_CORE:raise RuntimeError('official core provenance differs')
 desired_base=json.loads(captures[BASE_POLICY_NAME])
 if command(['docker','image','inspect',desired_base['runner_image'],'--format','{{.Id}}']).decode().strip()!=desired_base['runner_image']:raise RuntimeError('reviewed runner artifact is unavailable')
 operation_id=str(uuid.uuid4())
 record={'version':6,'operation_id':operation_id,'operator_host_uid':os.getuid(),'manifest':manifest,
  'expected_current_owner':expected,
  'state':'PREPARED','native_product_tests_run':False,'native_probe_run':False,
  'deployment_lock':lock_path,'policy_backup':'/data/test-workers/policy-upgrades/'+operation_id+'/before.json',
  'controls_backup':'/data/test-workers/control-backups/'+operation_id,
  'selected_activation_path':'/data/test-workers/activation/selected-source-v6.json',
  'policy_disposition':'PRIOR_POLICY_EXPECTED_ENABLED_NO_MUTATION_YET','controls_disposition':'NO_MUTATION_YET',
  'prior_successful_probe':'broker report843c560b at2026-11-12T00:28:13Z; preserved, not replayed',
  'core_unchanged':False,'main_or_broker_restarted':False}
 args.evidence.parent.mkdir(parents=True,exist_ok=True)
 journal_created=False
 def sync_journal_directory():
  fd=os.open(args.evidence.parent,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
 def save():
  nonlocal journal_created
  if not journal_created:
   fd=os.open(args.evidence,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
   with os.fdopen(fd,'w') as stream:json.dump(record,stream,indent=2,sort_keys=True);stream.write('\n');stream.flush();os.fsync(stream.fileno())
   journal_created=True
   sync_journal_directory()
   return
  temporary=args.evidence.with_name('.'+args.evidence.name+'.'+operation_id)
  fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as stream:json.dump(record,stream,indent=2,sort_keys=True);stream.write('\n');stream.flush();os.fsync(stream.fileno())
  os.replace(temporary,args.evidence)
  sync_journal_directory()
 save()
 policy={'operation_id':operation_id,'policy_bytes':base64.b64encode(captures[BASE_POLICY_NAME]).decode(),'policy_sha256':manifest['files'][BASE_POLICY_NAME]}
 try:
  record['state']='READ_ONLY_EXISTING_MAIN_PREFLIGHT';save()
  record['pre_upgrade_structural_evidence']=container(namespace['COLLECT'],expected,'kandev');save()
  record['state']='DISABLE_POLICY_REQUESTED';record['policy_disposition']='DISABLE_REQUESTED_OUTCOME_UNKNOWN';save()
  record['policy_gate']=container(GATE,{**policy,'expected_prior_sha256':OLD_POLICY_SHA},'0')
  record['state']='POLICY_DISABLED';record['policy_disposition']='CONFIRMED_DISABLED';save()
  for attempt in range(31):
   observation=container(OBSERVE,{},'kandev');record['worker_observation']=observation;save()
   if not observation['observed_noncleaned_jobs']:break
   if attempt==30:raise RuntimeError('exact worker reconciliation remains pending; no cleanup or replay performed')
   time.sleep(1)
  record['state']='INSTALLING_REVIEWED_CONTROLS';record['controls_disposition']='INSTALL_REQUESTED_OUTCOME_UNKNOWN';save()
  files={name:{'bytes':base64.b64encode(captures[name]).decode(),'sha256':manifest['files'][name]} for name in FILES}
  record['installation']=container(namespace['INSTALL'],{'operation_id':operation_id,'files':files},'0')
  record['state']='PUBLISH_SELECTED_ACTIVATION_REQUESTED';save()
  record['selected_activation']=container(INSTALL_SELECTED,{'operation_id':operation_id,'bytes':base64.b64encode(captures[POLICY_NAME]).decode(),'sha256':manifest['files'][POLICY_NAME],'base_policy_sha256':manifest['files'][BASE_POLICY_NAME]},'0')
  record['state']='CONTROLS_INSTALLED_POLICY_DISABLED';record['controls_disposition']='CONFIRMED_INSTALLED';save()
  container(namespace['COLLECT'],expected,'kandev')
  record['state']='ENABLE_REVIEWED_POLICY_REQUESTED';record['policy_disposition']='ENABLE_REQUESTED_OUTCOME_UNKNOWN';save()
  record['policy_enable']=container(ENABLE,{**policy,'disabled_policy_sha256':record['policy_gate']['disabled_policy_sha256']},'0')
  record['policy_disposition']='CONFIRMED_ENABLED';save()
  proposal=container(namespace['COLLECT'],expected,'kandev')
  controls={'control_sha256','transport_sha256','client_sha256','policy_sha256','selected_policy_sha256'}
  stable=lambda binding:{key:value for key,value in binding.items() if key not in controls}
  if stable(proposal['binding'])!=stable(record['pre_upgrade_structural_evidence']['binding']):raise RuntimeError('existing MAIN runtime identity changed during upgrade')
  after=json.loads(command(['docker','inspect','kandev','--format','{{json .State}}']))
  if before['Pid']!=after['Pid'] or before['StartedAt']!=after['StartedAt'] or command(core_args).decode().splitlines()!=core:raise RuntimeError('core or runtime changed')
  if container(namespace['COLLECT'],expected,'kandev')!=proposal:raise RuntimeError('structural evidence changed')
  record['core_unchanged']=True;record['structural_evidence']=proposal;record['state']='EXPLICIT_GENERATION6_ACCEPTANCE_REQUESTED';save()
  record['acceptance']=container(accept,proposal,'0')
  record['state']='INSTALLED_ACTIVATED_NATIVE_REVISION6_QUALIFICATION_PENDING';save()
  staged=ROOT/'.local-test-workers/registry.json';staged.parent.mkdir(exist_ok=True)
  temporary=staged.with_name('.registry-'+operation_id);temporary.write_bytes(captures[BASE_POLICY_NAME]);os.replace(temporary,staged)
 except Exception:
  record['failed_or_unknown_stage']=record['state'];record['state']='FAILED_OR_UNKNOWN_NO_AUTOMATIC_REPLAY';save();raise
 print(json.dumps({'installed':True,'policy_enabled':True,'core_unchanged':True,'native_revision6_qualification_pending':True,'evidence':str(args.evidence)}))


def main():
 with deployment_lock() as lock_path:install(lock_path)

if __name__=='__main__':
 try:main()
 except Exception as error:
  print('Input capability upgrade incomplete: '+str(error),file=sys.stderr);sys.exit(78)
