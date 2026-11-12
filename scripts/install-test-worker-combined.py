#!/usr/bin/env python3
"""Install a committed, reviewed selected-worker revision without restarting callers.

No task lifecycle API, credential, source copy, guest dispatch or resource cleanup.
A disabled policy is retained on uncertain installation; never replay blindly.
"""
import argparse
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
FILES=('scripts/kandev-test-worker.py','scripts/kandev-agent-docker-operations.py',
       'scripts/kandev-agent-docker-broker','scripts/kandev-agent-docker-client')
INSTALLED={name:'/usr/local/bin/'+Path(name).name for name in FILES}
ACCOUNTING='selected-content+serialized-pax+control-v1'
ACCEPTED_EXISTING_FAILURES={'pre-existing empty USER in running container',
                            'pre-existing empty LOGNAME in running container'}
TESTS=('tests/test_worker_combined_budget.py','tests/test_test_worker.py','tests/test_worker_selection.py',
       'tests/test_effective_runner_contract.py','tests/test-test-worker-guest.py','tests/test-test-worker-artifacts.py',
       'tests/test_install_worker_combined.py','tests/test-agent-docker-client.py','test.sh')

HELPER=r'''
import base64,hashlib,json,os,re,runpy,socket,stat,struct,subprocess,sys,time
from pathlib import Path
def require(value):
 if not value:raise RuntimeError('combined worker maintenance precondition failed')
def raw(path,limit=1048576):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as stream:
  info=os.fstat(stream.fileno());require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022 and info.st_nlink==1 and info.st_size<=limit)
  data=stream.read(limit+1);require(len(data)<=limit)
 return data
def digest(data):return hashlib.sha256(data).hexdigest()
def publish(path,data,mode=0o444):
 path=Path(path);temporary=path.with_name('.'+path.name+'-'+request['operation_id'])
 fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
 with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
 os.replace(temporary,path)
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def backup(path,data):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400)
 with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
def observation():
 count=0
 for path in Path('/data/test-workers').glob('*.json'):
  if path.name=='instance.json':continue
  require(path.is_file() and not path.is_symlink() and path.stat().st_size<=1048576)
  value=json.loads(path.read_bytes())
  if value.get('cleaned') is not True or value.get('in_progress') is True:count+=1
 return count
def binding():
 expected=request['preserve_owner'];root=Path(expected['root'])
 require(set(expected)=={'task_id','session_id','execution_id','root'})
 require(all(re.fullmatch('[0-9a-f-]{36}',expected[key]) for key in ('task_id','session_id','execution_id')))
 require(root.parent==Path('/data/tasks') and root.resolve(strict=True)==root)
 receipt_path=Path('/data/test-workers/native-bindings')/(digest(os.fsencode(str(root)))+'.v6.json')
 receipt=json.loads(raw(receipt_path,16384));old=receipt['binding']
 require(old['root']==str(root) and all(old['owner'][key]==expected[key] for key in ('task_id','session_id','execution_id')))
 # The receipt is historical evidence only. Kernel readback uses the existing
 # backend UID (root lacks ptrace-read permission here); no new privileges.
 snapshot_code="""
import json,runpy,socket,struct,sys
from pathlib import Path
request=json.load(sys.stdin)
module=runpy.run_path('/usr/local/bin/kandev-test-worker.py')
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as peer:
 peer.connect('/run/kandev-agent-docker/broker.sock')
 broker=struct.unpack('3i',peer.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[0]
current=module['native_binding_snapshot']('/data/data/kandev.db',Path(request['root']),request['anchor_pid'],broker)
argv=(Path('/proc')/str(request['anchor_pid'])/'cmdline').read_bytes().split(b'\\0')
print(json.dumps({'binding':current,'registered':b'KANDEV_TEST_WORKER_LEASE' in argv}))
"""
 result=subprocess.run(['/usr/sbin/gosu','kandev','/usr/bin/python3','-I','-B','-c',snapshot_code],
  input=json.dumps({'root':str(root),'anchor_pid':old['anchor']['pid']}).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 require(result.returncode==0 and len(result.stdout)<=65536)
 observed=json.loads(result.stdout);require(observed['registered'] is True);current=observed['binding']
 stable=lambda value:{key:item for key,item in value.items() if key not in ('control_sha256','transport_sha256','client_sha256','policy_sha256','selected_policy_sha256')}
 require(stable(current)==stable(old))
 return stable(current)
request=json.load(sys.stdin);phase=request['phase'];base=Path('/etc/kandev/test-workers.json');selected=Path('/data/test-workers/activation/selected-source-v6.json')
require(os.getuid()==0 and re.fullmatch('[0-9a-f-]{36}',request['operation_id']))
if phase=='preflight':
 prior=raw(base);policy=json.loads(prior);require(policy['enabled'] is True)
 require(observation()==0)
 original_binding=binding()
 # Other finite grants must not silently acquire new revision bindings.
 other=0
 for path in Path('/data/test-workers/native-bindings').glob('*.v6.json'):
  grant=json.loads(raw(path,16384));revoked=Path('/data/test-workers/native-binding-revocations')/(grant['acceptance_id']+'.json')
  if grant['binding']['root']!=request['preserve_owner']['root'] and grant['accepted_at']<=time.time()<grant['expires_at'] and not revoked.exists():other+=1
 require(other==0)
 controls={name:digest(raw('/usr/local/bin/'+name)) for name in ('kandev-test-worker.py','kandev-agent-docker-operations.py','kandev-agent-docker-broker','kandev-agent-docker-client')}
 print(json.dumps({'base_sha256':digest(prior),'selected_sha256':digest(raw(selected)),'controls':controls,'binding':original_binding,'base_policy':policy,'active_or_unknown_jobs':0,'other_live_finite_grants':0}))
elif phase=='gate':
 prior=raw(base);require(digest(prior)==request['expected_base_sha256'] and observation()==0)
 require(binding()==request['binding'])
 require(digest(raw(selected))==request['expected_selected_sha256'])
 require(all(digest(raw('/usr/local/bin/'+name))==value for name,value in request['expected_controls'].items()))
 parent=Path('/data/test-workers/control-backups');parent.mkdir(mode=0o700,exist_ok=True)
 info=parent.lstat();require(stat.S_ISDIR(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022 and parent.resolve()==parent)
 directory=parent/request['operation_id'];directory.mkdir(mode=0o700,exist_ok=False)
 backup(directory/'base.json',prior)
 backup(directory/'selected.json',raw(selected))
 for name in request['files']:
  path=Path('/usr/local/bin')/name;old=raw(path);backup(directory/name,old)
 fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 policy=json.loads(prior);policy['enabled']=False;disabled=(json.dumps(policy,sort_keys=True,indent=2)+'\n').encode();publish(base,disabled)
 print(json.dumps({'disabled_policy_sha256':digest(disabled),'backup':str(directory)}))
elif phase=='install':
 require(digest(raw(base))==request['disabled_policy_sha256'] and observation()==0)
 for name,record in request['files'].items():
  require(name in ('kandev-test-worker.py','kandev-agent-docker-operations.py','kandev-agent-docker-broker','kandev-agent-docker-client'))
  data=base64.b64decode(record['bytes'],validate=True);require(digest(data)==record['sha256'])
  publish(Path('/usr/local/bin')/name,data,0o555)
 policy=request['selected_policy'];require(policy['control_sha256']==digest(raw('/usr/local/bin/kandev-test-worker.py')) and policy['input_accounting']=='selected-content+serialized-pax+control-v1')
 require(policy['base_policy_sha256']==request['enabled_policy_sha256'])
 publish(selected,(json.dumps(policy,sort_keys=True,indent=2)+'\n').encode())
 require(binding()==request['binding'])
 print(json.dumps({'installed':True,'binding_preserved':True,'selected_policy_sha256':digest(raw(selected))}))
elif phase=='enable':
 require(digest(raw(base))==request['disabled_policy_sha256'] and observation()==0)
 enabled=base64.b64decode(request['enabled_policy_bytes'],validate=True);require(digest(enabled)==request['enabled_policy_sha256'])
 require(binding()==request['binding'])
 require(enabled==raw(Path('/data/test-workers/control-backups')/request['operation_id']/'base.json'))
 for name,value in request['expected_controls'].items():
  path=Path('/usr/local/bin')/name;require(digest(raw(path))==value and stat.S_IMODE(path.stat().st_mode)==0o555)
 disabled=raw(base)
 try:
  publish(base,enabled)
  module=runpy.run_path('/usr/local/bin/kandev-test-worker.py');report=module['installation_preflight']()
  require(binding()==request['binding'])
 except BaseException:
  # This phase owns the gate; retain its exact disabled bytes on failure.
  current=raw(base);require(digest(current) in (request['enabled_policy_sha256'],request['disabled_policy_sha256']))
  publish(base,disabled)
  raise
 print(json.dumps(report))
elif phase=='hold-disabled':
 require(all(os.readlink('/proc/self/ns/'+namespace)==request['binding']['broker'][key] for key,namespace in (('mnt','mnt'),('pidns','pid'),('userns','user'))))
 require(digest(raw(base)) in (request['enabled_policy_sha256'],request['disabled_policy_sha256']))
 policy=json.loads(raw(Path('/data/test-workers/control-backups')/request['operation_id']/'base.json'));policy['enabled']=False
 disabled=(json.dumps(policy,sort_keys=True,indent=2)+'\n').encode();require(digest(disabled)==request['disabled_policy_sha256'])
 publish(base,disabled);print(json.dumps({'disabled_policy_sha256':digest(raw(base)),'disabled_confirmed':True}))
else:raise RuntimeError('unsupported maintenance phase')
'''


def run(args,data=None):
    result=subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if result.returncode:raise RuntimeError('maintenance step failed (exit %d); retain journal and do not retry blindly'%result.returncode)
    return result.stdout


def call(phase,operation,preserve,**fields):
    value={'phase':phase,'operation_id':operation,'preserve_owner':preserve,**fields}
    return json.loads(run(['docker','exec','--user','0','-i','kandev','/usr/bin/python3','-I','-B','-c',HELPER],json.dumps(value).encode()))


def capture_committed(root,manifest):
    required=set(FILES)|set(TESTS)|{'scripts/install-test-worker-combined.py'}
    if set(manifest)!=required:raise RuntimeError('reviewed file set differs')
    captures={name:(root/name).read_bytes() for name in required}
    for name,data in captures.items():
        if hashlib.sha256(data).hexdigest()!=manifest[name]:raise RuntimeError('reviewed artifact differs: '+name)
        committed=run(['git','-C',str(root),'show','HEAD:'+name])
        if committed!=data:raise RuntimeError('canonical source publication required before installation: '+name)
    return captures


def validate_receipt(validation, reviewed):
    if validation.get('source_sha256')!=reviewed or validation.get('command')!='bash test.sh':
        raise RuntimeError('validation receipt is not bound to reviewed sources')
    if type(validation.get('exit')) is not int:
        raise RuntimeError('validation exit is unavailable')
    if validation['exit'] == 0:
        if validation.get('failures') != []:
            raise RuntimeError('green validation must report zero failures')
    else:
        # This is an operator attestation of an EXISTING explicit owner
        # instruction, never an authorization grant supplied by this file.
        if (not isinstance(validation.get('failures'), list)
                or len(validation['failures']) != 2
                or set(validation['failures']) != ACCEPTED_EXISTING_FAILURES):
            raise RuntimeError('owner exception does not cover these validation failures')
        exception = validation.get('explicit_owner_exception')
        if not (isinstance(exception, dict) and set(exception) == {'authority','reference','scope'}
                and exception['authority'] == 'instance-owner'
                and isinstance(exception['reference'], str) and exception['reference'].strip()
                and exception['scope'] == 'publish-and-install-this-reviewed-worker-revision'):
            raise RuntimeError('green deployment suite or explicit recorded owner exception required')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed-manifest',type=Path,required=True)
    parser.add_argument('--preserve-owner',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--validation-receipt',type=Path,required=True)
    parser.add_argument('--install',action='store_true')
    args=parser.parse_args()
    if run(['git','-C',str(ROOT),'branch','--show-current']).strip()!=b'main':raise RuntimeError('main required')
    reviewed=json.loads(args.reviewed_manifest.read_text())
    captures=capture_committed(ROOT,reviewed)
    validation=json.loads(args.validation_receipt.read_text())
    validate_receipt(validation, reviewed)
    preserve=json.loads(args.preserve_owner.read_text());operation=str(uuid.uuid4())
    record={'operation_id':operation,'source_commit':run(['git','-C',str(ROOT),'rev-parse','HEAD']).decode().strip(),
            'state':'PREFLIGHT','installed':False,'activated':False,'caller_qualified':False,
            'application_tests_run':False,'provider_or_broker_restart':False}
    record['validation']=validation
    args.evidence.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(args.evidence,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    def save():
        temporary=args.evidence.with_name('.'+args.evidence.name+'.'+operation)
        with temporary.open('w') as stream:json.dump(record,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
        temporary.chmod(0o600);os.replace(temporary,args.evidence)
        descriptor=os.open(args.evidence.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(descriptor)
        finally:os.close(descriptor)
    save()
    try:
        before=json.loads(run(['docker','inspect','kandev','--format','{"image":{{json .Image}},"started":{{json .State.StartedAt}},"pid":{{.State.Pid}}}']))
        preflight=call('preflight',operation,preserve);record['preflight']=preflight;save()
        if not args.install:
            record['state']='PREFLIGHT_ONLY';save();print(json.dumps(record));return
        files={Path(name).name:{'sha256':hashlib.sha256(captures[name]).hexdigest(),'bytes':base64.b64encode(captures[name]).decode()} for name in FILES}
        enabled=run(['docker','exec','kandev','cat','/etc/kandev/test-workers.json'])
        if hashlib.sha256(enabled).hexdigest()!=preflight['base_sha256']:raise RuntimeError('policy changed')
        policy={'version':1,'enabled':True,'metadata_scope':'selected-closure-v2','input_accounting':ACCOUNTING,
                'control_sha256':files['kandev-test-worker.py']['sha256'],'base_policy_sha256':preflight['base_sha256']}
        record['state']='GATE_REQUESTED';save()
        gate=call('gate',operation,preserve,expected_base_sha256=preflight['base_sha256'],
                  expected_selected_sha256=preflight['selected_sha256'],expected_controls=preflight['controls'],
                  binding=preflight['binding'],files=files);record['gate']=gate;save()
        common={'disabled_policy_sha256':gate['disabled_policy_sha256'],'binding':preflight['binding'],
                'enabled_policy_sha256':preflight['base_sha256']}
        record['state']='INSTALL_REQUESTED';save()
        record['installation']=call('install',operation,preserve,files=files,selected_policy=policy,**common);record['installed']=True;save()
        record['state']='ENABLE_REQUESTED';save()
        record['bootstrap']=call('enable',operation,preserve,enabled_policy_bytes=base64.b64encode(enabled).decode(),
                                 expected_controls={name:item['sha256'] for name,item in files.items()},**common)
        after=json.loads(run(['docker','inspect','kandev','--format','{"image":{{json .Image}},"started":{{json .State.StartedAt}},"pid":{{.State.Pid}}}']))
        if before!=after:raise RuntimeError('running Kandev identity changed')
        record['runtime_before']=before;record['runtime_after']=after
        record['state']='INSTALLED_POLICY_ENABLED_OWNER_PREFLIGHT_PENDING';record['policy_enabled']=True;save()
    except BaseException:
        record['failed_or_unknown_stage']=record['state'];record['state']='FAILED_OR_UNKNOWN_DO_NOT_REPLAY'
        if 'gate' in record:
            try:
                record['retained_gate']=call('hold-disabled',operation,preserve,
                    disabled_policy_sha256=record['gate']['disabled_policy_sha256'],
                    enabled_policy_sha256=record['preflight']['base_sha256'],binding=record['preflight']['binding'])
            except BaseException:
                record['retained_gate']='UNKNOWN_RECONCILE_EXACT_OPERATION'
        save();raise
    print(json.dumps(record))


@contextmanager
def deployment_lock():
    path=Path(os.environ.get('KANDEV_DEPLOY_LOCK') or str(Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')/'kandev-safe-deploy.lock'))
    descriptor=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        info=os.fstat(descriptor)
        if info.st_uid!=os.getuid() or not info.st_nlink==1:raise RuntimeError('deployment lock custody differs')
        fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:os.close(descriptor)


if __name__=='__main__':
    with deployment_lock():main()
