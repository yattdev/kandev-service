"""Closed host Support staging/provisioning for request3b0bf10a; no host checks.

stage() reads only the existing public syntax admission/28 declared files, exact
inventories and existing public known-host records. Actual inventory host values
stay in a private staging payload and the task-owned capability, never receipts
or Git. No private key is read/copied and no project host is contacted.
"""
import base64
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import stat
import subprocess
import sys
import tempfile
import yaml

REPOSITORY=Path(__file__).resolve().parents[1]
HOST_ROOT=Path('/home/ayattara/.local/share/kandev/tasks/8353-co-up-and-inatr_jobh9tr5')
TASK_ROOT='/data/tasks/8353-co-up-and-inatr_jobh9tr5'
REQUEST='3b0bf10a-8766-4f45-8f79-553113dc76d6'
CAP_NAME='.support-ansible-check-af32a1d0-3b0bf10a'
BASE='.support-ansible-git-af32a1d0-a0adb361'
BASE_SHA='09d992140fce6dff3ea1a4b5b7598cbc98020ea1a963be2dbadd362ac67d8186'
GUARD_SHA='021ff796c523a14234dc8aeb8cb24e1475208243d71b82c91199973409bc51bf'
TASK='8096dddf-62d8-4418-b0e2-6be6229942d9'
SESSION='af32a1d0-da84-453d-94ab-cb9769725719'
WORKSPACE='25f53734-5aea-490e-b7ba-d5da6fe821dd'

def sha(data):return hashlib.sha256(data).hexdigest()
def encoded(data,mode):return {'bytes':len(data),'sha256':sha(data),'base64':base64.b64encode(data).decode(),'mode':mode}
def git(repo,args):
 # Existing task worktree backlink uses its container spelling. Translate only
 # this pinned registered repository metadata prefix, never rewrite .git/source.
 pointer=(repo/'.git').read_text().strip()
 prefix='/data/home/Code/'+repo.name+'/.git/'
 if not pointer.startswith('gitdir: '+prefix):raise RuntimeError('registered Git backlink differs')
 relative=pointer.removeprefix('gitdir: /data/home/Code/')
 if '..' in Path(relative).parts:raise RuntimeError('registered Git metadata containment differs')
 directory=REPOSITORY.parent/relative
 if directory.resolve(strict=True)!=directory:raise RuntimeError('registered Git metadata containment differs')
 p=subprocess.run(['/usr/bin/git','--no-optional-locks','--no-replace-objects','-c','protocol.allow=never','-c','core.fsmonitor=false','-c',
    'core.hooksPath=/dev/null','-c','core.pager=cat','--git-dir='+str(directory),'--work-tree='+str(repo),*args],
    env={'PATH':'/usr/bin:/bin','HOME':'/nonexistent','GIT_CONFIG_NOSYSTEM':'1',
         'GIT_CONFIG_GLOBAL':'/dev/null','GIT_OPTIONAL_LOCKS':'0','GIT_TERMINAL_PROMPT':'0','GIT_NO_LAZY_FETCH':'1'},
    stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
 if p.returncode:raise RuntimeError('bounded registered-repository custody check failed')
 return p.stdout

def inventory(raw,target):
 values={};groups=[];current='';matches=0
 for line in raw.decode().splitlines():
  parts=shlex.split(line,comments=True)
  if not parts:continue
  if parts[0].startswith('['):current=parts[0].strip('[]');continue
  if parts[0]!=target or ':' in current:continue
  matches+=1;groups.append(current)
  for field in parts[1:]:
   if '=' not in field:raise RuntimeError('inventory target grammar is not qualified')
   key,value=field.split('=',1)
   if key!='ansible_host' or (key in values and values[key]!=value):raise RuntimeError('inventory target configuration is not qualified')
   values[key]=value
 if not matches or set(values)!={'ansible_host'} or not re.fullmatch(r'[A-Za-z0-9_.-]+',values['ansible_host']):
  raise RuntimeError('inventory target binding is not qualified')
 return values['ansible_host'],sorted(set(groups))

def known_hosts(host):
 p=subprocess.run(['/usr/bin/ssh-keygen','-F',host,'-f','/home/ayattara/.ssh/known_hosts'],
    env={'PATH':'/usr/bin:/bin','HOME':'/nonexistent','LANG':'C'},stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
 if p.returncode:raise RuntimeError('existing fixed-target SSH trust record unavailable')
 records=[];fingerprints=[]
 for line in p.stdout.decode().splitlines():
  if not line or line.startswith('#'):continue
  fields=line.split()
  if len(fields)!=3 or fields[0].startswith('@'):raise RuntimeError('SSH trust record needs explicit operator qualification')
  blob=base64.b64decode(fields[2],validate=True)
  salt=secrets.token_bytes(20)
  hashed='|1|'+base64.b64encode(salt).decode()+'|'+base64.b64encode(hmac.new(salt,host.encode(),'sha1').digest()).decode()
  records.append(hashed+' '+fields[1]+' '+fields[2]+'\n')
  fingerprints.append('SHA256:'+base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip('='))
 if not records:raise RuntimeError('existing fixed-target SSH trust record unavailable')
 return ''.join(records).encode(),sorted(set(fingerprints))

def required_names(entry,document,source_data):
 kind=entry.rsplit('/',1)[1].split('-staging')[0].split('-prod')[0]
 names=set()
 if kind!='inatrace-ingress':
  names|={'deployment_repo_url','deployment_revision','co_up_inatrace_network_name'}
  refs=str(document[0].get('vars',{}))
  names|=set(re.findall(r'\{\{\s*([a-z][a-z0-9_]*)\s*\}\}',refs))
  names-={'deployment_image','deployment_source_directory'}
 if kind!='coup-docker':names.add('inatrace_browser_origin')
 if kind=='inatrace-ingress':
  repo=entry.split('/')[0]
  for path in ('tasks/inatrace-origin-preflight.yml','tasks/inatrace-ingress-preflight.yml'):
   names|=set(re.findall(r'\binatrace_[a-z0-9_]+\b',source_data[repo+'/'+path].decode()))
 derived=set()
 def collect(value):
  if isinstance(value,list):
   for item in value:collect(item)
  elif isinstance(value,dict):
   if isinstance(value.get('register'),str):derived.add(value['register'])
   if isinstance(value.get('vars'),dict):derived.update(value['vars'])
   for item in value.values():collect(item)
 for name,data in source_data.items():
  if name.endswith('.yml') and '/vars/' not in name:collect(yaml.safe_load(data))
 return sorted(names-derived)

def stage():
 spec=importlib.util.spec_from_file_location('ansible_checked_guard',REPOSITORY/'scripts/kandev-ansible-check.py')
 guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
 raw=guard.regular(HOST_ROOT/BASE,'admission.json');assert sha(raw)==BASE_SHA
 admission=json.loads(raw);assert admission['task_id']==TASK and admission['session_id']==SESSION and admission['task_root']==TASK_ROOT
 assert admission['workspace_id']==WORKSPACE and admission['heads']==guard.HEADS
 for name,pin in admission['git_backlinks'].items():assert sha(guard.regular(HOST_ROOT,name))==pin
 source_data={name:guard.regular(HOST_ROOT,name) for name in admission['files']}
 for name,data in source_data.items():
  assert sha(data)==admission['files'][name]
  repo,relative=name.split('/',1)
  assert git(HOST_ROOT/repo,['rev-parse','HEAD']).decode().strip()==guard.HEADS[repo]
  assert data==git(HOST_ROOT/repo,['show',':'+relative])
  if name.endswith('.yml') and '/vars/' not in name:guard.safety(yaml.safe_load(data))
 before={}
 for repo in guard.HEADS:
  pointer=(HOST_ROOT/repo/'.git').read_text().strip()
  directory=REPOSITORY.parent/pointer.removeprefix('gitdir: /data/home/Code/')
  index=directory/'index'
  info=index.lstat();assert stat.S_ISREG(info.st_mode) and not index.is_symlink() and info.st_size<=16*1024*1024
  before[repo]={'head':guard.HEADS[repo],'index_sha256':sha(index.read_bytes()),
                'index_bytes':info.st_size,'selected_public_files_pinned':True,
                'source_write_operations':0,'untracked_paths_modified':False}
 files={};cap=TASK_ROOT+'/'+CAP_NAME
 def put(name,data,mode=0o400):files[name]=encoded(data,mode)
 put('guard.py',(REPOSITORY/'scripts/kandev-ansible-check.py').read_bytes())
 put('bin/ansible-playbook',('#!/bin/sh\nexec "'+TASK_ROOT+'/.support-ansible-af32a1d0-80b089ff/venv/bin/python" -I -B "'+cap+'/guard.py" "$@"\n').encode(),0o500)
 config='''[defaults]
host_key_checking = True
ask_pass = False
vars_plugins_enabled =
vars_plugins = {cap}/empty
roles_path = {cap}/empty
collections_path = {cap}/empty
collections_scan_sys_path = False
display_args_to_stdout = False
fact_caching = memory
[inventory]
enable_plugins = ini
[ssh_connection]
ssh_executable = /usr/bin/ssh
ssh_args = -F {cap}/ssh_config
[privilege_escalation]
become_ask_pass = False
'''.format(cap=cap).encode()
 put('ansible.cfg',config)
 ssh=('Host *\n  BatchMode yes\n  StrictHostKeyChecking yes\n  UserKnownHostsFile '+cap+'/known_hosts\n  GlobalKnownHostsFile /dev/null\n  IdentityFile /data/home/.ssh/id_rsa\n  IdentitiesOnly yes\n  IdentityAgent none\n  ForwardAgent no\n  ForwardX11 no\n  PermitLocalCommand no\n  ProxyCommand none\n  ControlMaster no\n  ControlPath none\n  ControlPersist no\n').encode()
 put('ssh_config',ssh)
 profiles={};invpins={};hostkeys={};known=b''
 for repo,target in (('inno-staging','staging10'),('inno-prod','prod17')):
  raw=guard.regular(HOST_ROOT,repo+'/inventory');invpins[repo]=sha(raw)
  host,groups=inventory(raw,target);keys,fps=known_hosts(host);known+=keys;hostkeys[target]=fps
  put('inventory-'+repo+'.ini',(target+' ansible_host='+host+'\n').encode())
 for name,data in source_data.items():put('view/'+name,data)
 for entry in admission['entries']:
  doc=yaml.safe_load(source_data[entry]);required=required_names(entry,doc,source_data)
  suffix=entry.split('/')[0].removeprefix('inno-')
  kind=entry.rsplit('/',1)[1].removesuffix('-'+suffix+'.yml')
  ref='.kandev/ansible-check-inputs/'+suffix+'-'+kind+'.json'
  # No operator-reviewed input-profile acceptance was supplied. Never activate
  # host dispatch from mere file presence or caller-authored JSON.
  profiles[entry]={'state':'INPUTS_REQUIRED','required_names':required,'allowed_names':required,
       'missing_names':required,'input_ref':ref,'sha256':None}
 put('known_hosts',known)
 doc='''# Exact current-graph host-check surface

This new public entry admits only the eight pinned current playbooks, with
`-i inventory -l staging10|prod17 <exact-playbook> --check`, from its exact
registered repository. Existing syntax/metadata runners are preserved.

Current host dispatch is NOT ACTIVATED: existing target variables lack required
new-graph inputs. Profiles require owner-reviewed static JSON data at the exact
references reported by `--contract`, pinned by canonical operator publication.
This is a technical configuration gate, not a new Human permission requirement.
No legacy group_vars/host_vars, caller HOME/settings or controller lookups are
loaded by the new private view. Existing SSH identity is referenced, never copied;
only existing fixed-target host keys are selected. Host authentication and become
availability remain untested until original-owner acceptance.

Run `bin/ansible-playbook --contract` from registered inno-staging/inno-prod to
read current profile requirements with no host contact. Then use the exact
current --check argv. With the delivered inactive profiles this returns78
CHECK_INPUTS_UNQUALIFIED before any host dispatch. Do not bypass via the venv.

This preflight-only revision rejects READY/host-dispatch policies. A later
execution-enabled revision requires exact input hashes, semantic input review,
preserving operator publication and independent review. A policy edit alone
cannot enable host execution in this delivered revision.
No public caller flag enables activation. Existing approval remains valid.

Source safety: state-changing tasks must remain inside the exact false-in-check
block; forced check_mode:false, local execution/delegation, controller lookups,
unqualified actions and secret slurp/comparisons without no_log are rejected.
Public source/view/runtime, inventory and policy pins are rechecked. Per-run
private input snapshots prevent a later original-input swap from changing input
bytes after validation. Unknown dispatch/recheck effects are never retried.

Provisioning and controlled fixtures are not original-caller or host acceptance.
Root owns the original MAIN handoff. No syntax repetition or deployment is needed.
'''
 put('PUBLIC-CONTRACT.md',doc.encode())
 policy={'schema':'ansible-exact-host-check-v1','request_id':REQUEST,'task_id':TASK,'session_id':SESSION,
  'workspace_id':WORKSPACE,'heads':guard.HEADS,'base_admission_sha256':BASE_SHA,'base_guard_sha256':GUARD_SHA,
  'inventory_sha256':invpins,'host_keys':hostkeys,'profiles':profiles,'host_dispatch_authorized':False,
  'capability_files':{name:item['sha256'] for name,item in files.items()}}
 put('policy.json',(json.dumps(policy,indent=2,sort_keys=True)+'\n').encode())
 directory=Path(tempfile.mkdtemp(prefix='kandev-ansible-check-3b0bf10a-',dir='/tmp'))
 payload={'request_id':REQUEST,'task_id':TASK,'session_id':SESSION,'target_root':TASK_ROOT,
          'target_name':CAP_NAME,'base_admission_sha256':BASE_SHA,'files':files}
 path=directory/'payload.json'
 with path.open('x') as f:json.dump(payload,f);f.flush();os.fsync(f.fileno())
 path.chmod(0o600)
 receipt={'schema':'ansible-check-staging-v1','request_id':REQUEST,'private_staging':str(directory),
  'payload_sha256':sha(path.read_bytes()),'files':{name:{k:v[k] for k in ('bytes','sha256','mode')} for name,v in files.items()},
  'source_and_index_custody_before':before,'host_keys':hostkeys,'private_key_contents_read_or_copied':False,
  'host_contact':False,'host_dispatch_authorized':False,'profiles':{name:{k:v[k] for k in ('state','required_names','input_ref')} for name,v in profiles.items()}}
 print(json.dumps({'staging_path':str(directory),'file_count':len(files),'payload_bytes':sum(x['bytes'] for x in files.values()),'host_dispatch_authorized':False},sort_keys=True))
 return receipt

# Reviewed provisioning is a closed fixed-target filesystem operation, never an
# arbitrary host command or task-message interface. It does not activate hosts.
PROVISION = r"""
import base64,hashlib,json,os,pathlib,stat,sys
root=pathlib.Path('/data/tasks/8353-co-up-and-inatr_jobh9tr5')
name='.support-ansible-check-af32a1d0-3b0bf10a'
data=json.load(sys.stdin)
def require(v):
 if not v:raise RuntimeError('closed host-check provision precondition failed')
require(data['request_id']=='3b0bf10a-8766-4f45-8f79-553113dc76d6'
 and data['task_id']=='8096dddf-62d8-4418-b0e2-6be6229942d9'
 and data['session_id']=='af32a1d0-da84-453d-94ab-cb9769725719'
 and data['target_root']==str(root) and data['target_name']==name and os.getuid()==1000)
require(root.resolve(strict=True)==root and root.lstat().st_uid==1000)
rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
anchor=os.fstat(rootfd)
admission=root/'.support-ansible-git-af32a1d0-a0adb361/admission.json'
fd=os.open(admission,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,'rb') as f:
 info=os.fstat(f.fileno());require(stat.S_ISREG(info.st_mode) and info.st_nlink==1
  and info.st_uid==1000 and info.st_size<=4*1024*1024)
 raw=f.read(4*1024*1024+1)
 require(len(raw)==info.st_size and hashlib.sha256(raw).hexdigest()==
  '09d992140fce6dff3ea1a4b5b7598cbc98020ea1a963be2dbadd362ac67d8186')
 bound=json.loads(raw)
 require(bound['task_id']==data['task_id'] and bound['session_id']==data['session_id']
  and bound['task_root']==str(root))
files=data['files'];require(1<=len(files)<=64 and sum(x['bytes'] for x in files.values())<=1024*1024)
require(set(files)=={'guard.py','bin/ansible-playbook','ansible.cfg','ssh_config','known_hosts',
 'inventory-inno-staging.ini','inventory-inno-prod.ini','policy.json','PUBLIC-CONTRACT.md'}
 | {'view/'+x for x in bound['files']})
decoded={}
for relative,item in files.items():
 rel=pathlib.PurePosixPath(relative)
 require(str(rel)==relative and not rel.is_absolute() and '..' not in rel.parts and item['mode'] in (0o400,0o500))
 raw=base64.b64decode(item['base64'],validate=True)
 require(len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256'])
 decoded[relative]=raw
policy=json.loads(decoded['policy.json'])
require(policy['host_dispatch_authorized'] is False and len(policy['profiles'])==8
 and all(x['state']=='INPUTS_REQUIRED' for x in policy['profiles'].values()))
# No overwrite or permission/ownership normalization of any existing file.
os.mkdir(name,0o700,dir_fd=rootfd)
capfd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=rootfd)
dirs={'':capfd};written={};created={}
try:
 for relative,raw in sorted(decoded.items()):
  parts=pathlib.PurePosixPath(relative).parts;parent=''
  for part in parts[:-1]:
   key=parent+'/'+part if parent else part
   if key not in dirs:
    os.mkdir(part,0o700,dir_fd=dirs[parent]);dirs[key]=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=dirs[parent])
   parent=key
  fd=os.open(parts[-1],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,files[relative]['mode'],dir_fd=dirs[parent])
  with os.fdopen(fd,'w+b') as f:
   f.write(raw);f.flush();os.fsync(f.fileno());f.seek(0);require(f.read()==raw)
   st=os.fstat(f.fileno());require(stat.S_ISREG(st.st_mode) and st.st_nlink==1
       and st.st_uid==1000 and stat.S_IMODE(st.st_mode)==files[relative]['mode'])
  created[(dirs[parent],parts[-1])]=(st,raw)
  written[relative]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
    'mode':oct(stat.S_IMODE(st.st_mode)),'uid':st.st_uid,'gid':st.st_gid}
 for sub in ('empty','runs'):
  os.mkdir(sub,0o700,dir_fd=capfd);dirs[sub]=os.open(sub,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=capfd)
 record={'request_id':data['request_id'],'files':written,'host_dispatch_authorized':False,
   'original_caller_acceptance':'NOT_RUN','existing_files_modified':False}
 raw=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode()
 fd=os.open('provision.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400,dir_fd=capfd)
 with os.fdopen(fd,'wb') as f:
  f.write(raw);f.flush();os.fsync(f.fileno());created[(capfd,'provision.json')]=(os.fstat(f.fileno()),raw)
 for sub,fd in sorted(dirs.items(),key=lambda x:x[0].count('/'),reverse=True):
  if sub not in ('','runs'):os.fchmod(fd,0o500) # Only new private-view directories.
  os.fsync(fd)
 os.fsync(rootfd)
 def fingerprint(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 for (parent,leaf),(before,contents) in created.items():
  fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
  with os.fdopen(fd,'rb') as f:
   info=os.fstat(f.fileno());require(stat.S_ISREG(info.st_mode) and fingerprint(info)==fingerprint(before))
   require(f.read(len(contents)+1)==contents)
   require(fingerprint(os.fstat(f.fileno()))==fingerprint(before)==fingerprint(os.stat(leaf,dir_fd=parent,follow_symlinks=False)))
 for sub,fd in dirs.items():
  parent,_,leaf=sub.rpartition('/')
  named=os.stat(leaf or name,dir_fd=dirs[parent] if sub else rootfd,follow_symlinks=False)
  require((named.st_dev,named.st_ino)==(os.fstat(fd).st_dev,os.fstat(fd).st_ino))
 require(root.resolve(strict=True)==root)
 namedroot=root.lstat();require((namedroot.st_dev,namedroot.st_ino)==(anchor.st_dev,anchor.st_ino))
 current=os.stat(name,dir_fd=rootfd,follow_symlinks=False)
 require((current.st_dev,current.st_ino)==(os.fstat(capfd).st_dev,os.fstat(capfd).st_ino))
 require((anchor.st_dev,anchor.st_ino)==(os.fstat(rootfd).st_dev,os.fstat(rootfd).st_ino))
 print(json.dumps({'request_id':data['request_id'],'target':str(root/name),'files':len(written),
   'bytes':sum(x['bytes'] for x in written.values()),'manifest_sha256':hashlib.sha256(raw).hexdigest(),
   'host_dispatch_authorized':False,'original_caller_acceptance':'NOT_RUN',
   'same_supplied_task_session_and_existing_admission_bound':True,
   'native_incarnation_or_namespace_attestation_created':False,'existing_files_modified':False},sort_keys=True))
finally:
 for fd in dirs.values():os.close(fd)
 os.close(rootfd)
"""

def install():
 out=REPOSITORY/'docs/ansible-check-3b0bf10a'
 staging=json.loads((out/'staging.json').read_bytes())
 review=json.loads((out/'review.json').read_bytes())
 if review.get('request_id')!=REQUEST or review.get('provision_go') is not True or review.get('host_dispatch_go') is not False:
  raise RuntimeError('independent exact provision-only review is required')
 for name,pin in review['reviewed_files'].items():
  raw=(REPOSITORY/name).read_bytes()
  if len(raw)!=pin['bytes'] or sha(raw)!=pin['sha256']:raise RuntimeError('reviewed Source changed')
 path=Path(staging['private_staging'])/'payload.json'
 if path.parent.resolve()!=path.parent or not path.parent.name.startswith('kandev-ansible-check-3b0bf10a-'):
  raise RuntimeError('private staging containment differs')
 payload=path.read_bytes()
 if sha(payload)!=staging['payload_sha256'] or review.get('payload_sha256')!=sha(payload):
  raise RuntimeError('reviewed payload differs')
 evidence=out/'installation.json'
 record={'request_id':REQUEST,'state':'PROVISION_REQUESTED_OUTCOME_UNKNOWN',
         'payload_sha256':sha(payload),'host_dispatch_authorized':False,'automatic_retry':False}
 with evidence.open('x') as f:f.write(json.dumps(record,indent=2,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
 completed=subprocess.run(['docker','exec','--user','kandev','-i','kandev','/usr/bin/python3','-I','-B','-c',PROVISION],
   input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 if completed.returncode:raise RuntimeError('provision failed or unknown; preserve partial evidence; do not retry')
 record.update(state='PROVISIONED_PREFLIGHT_ONLY_NOT_HOST_ACTIVATED',receipt=json.loads(completed.stdout))
 temporary=evidence.with_name('.installation-confirmed.json')
 with temporary.open('x') as f:f.write(json.dumps(record,indent=2,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
 os.replace(temporary,evidence)
 print(json.dumps(record,sort_keys=True))

if __name__=='__main__':
 if sys.argv[1:]==['--stage']:
  receipt=stage()
  out=REPOSITORY/'docs/ansible-check-3b0bf10a';out.mkdir(mode=0o700,exist_ok=True)
  with (out/'staging.json').open('x') as f:f.write(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
 elif sys.argv[1:]==['--install']:install()
 else:raise SystemExit('Only reviewed host --stage or --install is supported; neither contacts project hosts')
