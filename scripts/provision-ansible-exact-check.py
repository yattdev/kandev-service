"""Reviewed fixed new execution capability; no project host invocation."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REPO=Path(__file__).resolve().parents[1]
DOC=REPO/'docs/ansible-check-3b0bf10a-exec'
REQUEST='3b0bf10a-8766-4f45-8f79-553113dc76d6'
ROOT='/data/tasks/8353-co-up-and-inatr_jobh9tr5'
NAME='.support-ansible-check-exec-af32a1d0-3b0bf10a'
DEPENDENCY='.support-ansible-check-af32a1d0-3b0bf10a'
LIB_SHA='202ce20fc90c0252591eb3fc6d856dbd7d75fc8b7d90d49d80dc19675d6644ae'
POLICY_SHA='a5e544b05e838b98ed3e396ccb2fead8df3aef48ad501aa88d82c4130cad5707'
def sha(raw):return hashlib.sha256(raw).hexdigest()
PLUGINS=('action_plugins','become_plugins','cache_plugins','callback_plugins','cliconf_plugins',
      'connection_plugins','filter_plugins','httpapi_plugins','inventory_plugins','lookup_plugins',
      'netconf_plugins','strategy_plugins','terminal_plugins','test_plugins','vars_plugins',
      'doc_fragment_plugins','library','module_utils','roles_path','collections_path')
def configuration():
    empty=ROOT+'/'+NAME+'/empty'
    config='[defaults]\ngathering = explicit\nstdout_callback = default\nvars_plugins_enabled =\ncollections_scan_sys_path = False\ndisplay_args_to_stdout = False\nhost_key_checking = True\nask_pass = False\nfact_caching = memory\n'
    config+=''.join(name+' = '+empty+'\n' for name in PLUGINS)
    config+='[inventory]\nenable_plugins = ini\n[ssh_connection]\nssh_executable = /usr/bin/ssh\nssh_args = -F '+ROOT+'/'+DEPENDENCY+'/ssh_config\n[privilege_escalation]\nbecome_ask_pass = False\n'
    return config.encode()
def previous():
    path=REPO/'scripts/provision-ansible-check.py'
    assert sha(path.read_bytes())=='d780e1cd63ace4b90998eb7c19232c755837acae03ee17696b79312b055d47eb'
    spec=importlib.util.spec_from_file_location('verified_previous_provision',path)
    p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
    return p

def writer(p):
    code=p.PROVISION.replace(DEPENDENCY,NAME)
    old="require(set(files)=={'guard.py','bin/ansible-playbook','ansible.cfg','ssh_config','known_hosts',\n 'inventory-inno-staging.ini','inventory-inno-prod.ini','policy.json','PUBLIC-CONTRACT.md'}\n | {'view/'+x for x in bound['files']})"
    new="require(set(files)=={'guard.py','bin/ansible-playbook','ansible.cfg','policy.json','PUBLIC-CONTRACT.md'})"
    assert code.count(old)==1;code=code.replace(old,new)
    old="require(policy['host_dispatch_authorized'] is False and len(policy['profiles'])==8\n and all(x['state']=='INPUTS_REQUIRED' for x in policy['profiles'].values()))"
    new="""require(policy['schema']=='ansible-exact-check-execution-v1' and policy['mode']=='NO_EXTRA_INPUTS_EXACT_CHECK_V1')
for leaf,pin in [('guard.py','202ce20fc90c0252591eb3fc6d856dbd7d75fc8b7d90d49d80dc19675d6644ae'),('policy.json','a5e544b05e838b98ed3e396ccb2fead8df3aef48ad501aa88d82c4130cad5707')]:
 dependency=root/'.support-ansible-check-af32a1d0-3b0bf10a'/leaf
 require(dependency.resolve(strict=True)==dependency)
 fd=os.open(dependency,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  info=os.fstat(f.fileno());require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==1000 and info.st_size<=65536)
  require(hashlib.sha256(f.read(65537)).hexdigest()==pin)
"""
    assert code.count(old)==1;code=code.replace(old,new)
    code=code.replace("'host_dispatch_authorized':False","'host_dispatch_authorized':True")
    return code

def stage():
    p=previous()
    prior=json.loads((REPO/'docs/ansible-check-3b0bf10a/staging.json').read_bytes())
    # Read only the exact previously created public capability, no product data.
    cap=p.HOST_ROOT/DEPENDENCY
    for name,pin in prior['files'].items():
        path=cap/name
        assert path.resolve(strict=True)==path and sha(path.read_bytes())==pin['sha256']
    old=json.loads((cap/'policy.json').read_bytes())
    files={}
    def put(name,raw,mode=0o400):files[name]=p.encoded(raw,mode)
    put('guard.py',(REPO/'scripts/kandev-ansible-exact-check.py').read_bytes())
    put('bin/ansible-playbook',('#!/bin/sh\nexec "'+ROOT+'/.support-ansible-af32a1d0-80b089ff/venv/bin/python" -I -B "'+ROOT+'/'+NAME+'/guard.py" "$@"\n').encode(),0o500)
    put('ansible.cfg',configuration())
    public='''# Exact current-graph executable check route

From registered inno-staging/inno-prod, this NEW public entry accepts only
`-i inventory -l staging10|prod17 <one of four exact current playbooks> --check`.
`--contract` is a read-only native acceptance step. Old runners are preserved.

No extra-vars, private profile, legacy group/host vars, ambient HOME configuration
or controller lookup is supplied. Current deployment data is incomplete; the
real Ansible command may fail its own input assertions. Such failure is not
parser rejection, host success, deployment readiness or retry authority.

Implicit fact gathering is explicitly disabled: current plays do not request
facts. This avoids executing remote local-fact scripts during check mode.
All external plugin paths point to a verified empty directory; core builtins
remain available. State-changing tasks must remain in false-in-check blocks;
forced check_mode:false, unqualified actions/lookups and unsafe secret logging
deny. Exact source/index/runtime/view/inventory/config pins are checked before
and after dispatch. Inventory is restricted to the existing fixed target.

Strict existing host keys and the existing /data/home/.ssh/id_rsa reference are
used without copying key contents, accepting new trust or issuing credentials.
Missing native key readability returns78. Server authentication, become and
remote reference availability remain actual owner outcomes, not asserted here.

Per-invocation private journals are under this directory's runs/: prepared,
requested, completed or unknown. Unknown effects are not replayed. Original
MAIN alone runs actual checks under Root's existing grants. Support does not
run project checks, impersonate MAIN, or repeat the eight syntax checks.

Example from inno-staging after Root handoff:
`../.support-ansible-check-exec-af32a1d0-3b0bf10a/bin/ansible-playbook --contract`
then the exact `-i inventory -l staging10 coup-docker-staging.yml --check` vector
through this same public entry. Other current names are inatrace-backend,
inatrace-frontend and inatrace-ingress with the matching staging/prod suffix.
Ingress also requires coup_domain_name; requirements are informational, never
fabricated default data. No new Human permission is requested.
'''
    put('PUBLIC-CONTRACT.md',public.encode())
    policy={'schema':'ansible-exact-check-execution-v1','task_id':p.TASK,'session_id':p.SESSION,
       'workspace_id':p.WORKSPACE,'heads':old['heads'],'mode':'NO_EXTRA_INPUTS_EXACT_CHECK_V1',
       'files':{name:x['sha256'] for name,x in files.items()}}
    put('policy.json',(json.dumps(policy,indent=2,sort_keys=True)+'\n').encode())
    directory=Path(tempfile.mkdtemp(prefix='kandev-ansible-exact-check-3b0bf10a-',dir='/tmp'))
    payload={'request_id':REQUEST,'task_id':p.TASK,'session_id':p.SESSION,'target_root':ROOT,'target_name':NAME,'files':files}
    path=directory/'payload.json'
    with path.open('x') as f:json.dump(payload,f);f.flush();os.fsync(f.fileno())
    path.chmod(0o600)
    receipt={'request_id':REQUEST,'private_staging':str(directory),'payload_sha256':sha(path.read_bytes()),
       'files':{name:{k:x[k] for k in ('bytes','mode','sha256')} for name,x in files.items()},
       'dependency_guard_sha256':LIB_SHA,'dependency_policy_sha256':POLICY_SHA,
       'project_host_contact':False,'native_acceptance':'NOT_RUN','mode':'NO_EXTRA_INPUTS_EXACT_CHECK_V1'}
    DOC.mkdir(mode=0o700,exist_ok=True)
    with (DOC/'staging.json').open('x') as f:f.write(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'files':len(files),'bytes':sum(x['bytes'] for x in files.values()),'payload_sha256':receipt['payload_sha256']}))

def install():
    p=previous();stage=json.loads((DOC/'staging.json').read_bytes());review=json.loads((DOC/'review.json').read_bytes())
    assert review['request_id']==REQUEST and review['execution_surface_provision_go'] is True
    assert review['support_project_host_execution_go'] is False
    for name,pin in review['files'].items():
        raw=(REPO/name).read_bytes();assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256']
    path=Path(stage['private_staging'])/'payload.json';assert path.resolve(strict=True)==path
    raw=path.read_bytes();assert sha(raw)==stage['payload_sha256']==review['payload_sha256']
    record={'request_id':REQUEST,'state':'PROVISION_REQUESTED_OUTCOME_UNKNOWN','payload_sha256':sha(raw),'automatic_retry':False}
    with (DOC/'installation.json').open('x') as f:f.write(json.dumps(record,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
    done=subprocess.run(['docker','exec','--user','kandev','-i','kandev','/usr/bin/python3','-I','-B','-c',writer(p)],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    if done.returncode:raise RuntimeError('unknown provision outcome: preserve evidence and do not replay')
    record.update(state='EXACT_NO_EXTRA_INPUTS_EXECUTION_ENTRY_PROVISIONED',receipt=json.loads(done.stdout),project_host_contact=False)
    temp=DOC/'.installation-confirmed.json'
    with temp.open('x') as f:f.write(json.dumps(record,indent=2,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
    os.replace(temp,DOC/'installation.json')
    print(json.dumps(record,sort_keys=True))

if __name__=='__main__':
    if sys.argv[1:]==['--stage']:stage()
    elif sys.argv[1:]==['--install']:install()
    else:raise SystemExit('Reviewed fixed host --stage/--install only; neither runs project checks')
