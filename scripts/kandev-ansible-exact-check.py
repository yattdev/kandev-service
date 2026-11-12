"""Exact current-graph --check execution. No extra vars or private profiles.

Each public invocation loads this file afresh. Existing runners are dependencies,
never edited or enabled by policy mutation. Original MAIN owns actual checks.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys
import time

ROOT=Path('/data/tasks/8353-co-up-and-inatr_jobh9tr5')
CAP_NAME='.support-ansible-check-exec-af32a1d0-3b0bf10a'
DEPENDENCY='.support-ansible-check-af32a1d0-3b0bf10a'
LIB_SHA='202ce20fc90c0252591eb3fc6d856dbd7d75fc8b7d90d49d80dc19675d6644ae'
POLICY_SHA='a5e544b05e838b98ed3e396ccb2fead8df3aef48ad501aa88d82c4130cad5707'
MODE='NO_EXTRA_INPUTS_EXACT_CHECK_V1'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def library(root=ROOT):
    path=root/DEPENDENCY/'guard.py'
    if path.resolve(strict=True)!=path:raise RuntimeError('dependency path changed')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        if not (stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==17040 and s.st_uid==root.stat().st_uid):
            raise RuntimeError('dependency custody changed')
        raw=f.read(17041)
        if sha(raw)!=LIB_SHA:raise RuntimeError('dependency bytes changed')
    module={'__name__':'verified_check_admission_library','__file__':str(path)}
    exec(compile(raw,str(path),'exec'),module)
    return type('Admission',(),module)

def empty_directory(path,require_):
    require_(path.resolve(strict=True)==path,'PLUGIN_DIRECTORY_LINK_REJECTED')
    s=path.lstat()
    require_(stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid()
             and stat.S_IMODE(s.st_mode)==0o500,'PLUGIN_DIRECTORY_CUSTODY_REJECTED')
    with os.scandir(path) as children:
        require_(next(children,None) is None,'PLUGIN_DIRECTORY_NOT_EMPTY')

def validate(g,root,cap):
    raw=g.regular(cap,'policy.json',65536);policy=json.loads(raw)
    g.require(set(policy)=={'schema','task_id','session_id','workspace_id','heads','mode','files'},'EXEC_POLICY_SCHEMA_REJECTED')
    g.require(policy['schema']=='ansible-exact-check-execution-v1' and policy['task_id']==g.TASK
              and policy['session_id']==g.SESSION and policy['workspace_id']==g.WORKSPACE
              and policy['heads']==g.HEADS and policy['mode']==MODE,'EXEC_POLICY_BINDING_REJECTED')
    g.require(set(policy['files'])=={'guard.py','bin/ansible-playbook','ansible.cfg','PUBLIC-CONTRACT.md'},'EXEC_FILE_SET_REJECTED')
    for name,pin in policy['files'].items():g.require(sha(g.regular(cap,name))==pin,'EXEC_CONTROL_DRIFT')
    dependency=root/DEPENDENCY
    g.require(sha(g.regular(dependency,'policy.json'))==POLICY_SHA,'DEPENDENCY_POLICY_DRIFT')
    old,oldpin=g.read_policy(dependency)
    g.require(oldpin==POLICY_SHA,'DEPENDENCY_POLICY_DRIFT')
    admission=g.source_and_runtime(old,root,dependency)
    # Close directory membership before Ansible plugin/variable discovery.
    expected={'.'}
    for name in old['capability_files']:
        if name.startswith('view/'):
            parent=Path(name[5:]).parent
            while str(parent)!='.':expected.add(str(parent));parent=parent.parent
    seen=set()
    for parent,children,files in os.walk(dependency/'view',followlinks=False):
        rel=str(Path(parent).relative_to(dependency/'view'))
        g.require(rel in expected and len(seen)<len(expected),'VIEW_DIRECTORY_DRIFT')
        seen.add(rel)
        for child in children:
            path=Path(parent)/child
            g.require(not path.is_symlink() and str(path.relative_to(dependency/'view')) in expected,'VIEW_DIRECTORY_DRIFT')
    g.require(seen==expected,'VIEW_DIRECTORY_DRIFT')
    empty_directory(cap/'empty',g.require)
    empty_directory(dependency/'empty',g.require)
    for entry in admission['entries']:
        for play in g.yaml.safe_load(g.regular(dependency,'view/'+entry)):
            g.require(play.get('gather_facts') is None or play.get('gather_facts') is False,'FACT_GATHERING_OVERRIDE_REJECTED')
    return old,sha(raw)

def command(g,selection,root=ROOT):
    dependency=root/DEPENDENCY
    return [str(root/g.OLD_NAME/'venv/bin/ansible-playbook'),'-i',
       str(dependency/('inventory-'+selection['repo']+'.ini')),'-l',selection['target'],
       str(dependency/'view'/selection['entry']),'--check']

def environment(g,run,root,cap):
    env=g.environment(run,root/DEPENDENCY,root)
    env.update(ANSIBLE_CONFIG=str(cap/'ansible.cfg'),ANSIBLE_GATHERING='explicit',
               ANSIBLE_STDOUT_CALLBACK='default',ANSIBLE_VERBOSITY='0',ANSIBLE_DEBUG='false',
               ANSIBLE_DISPLAY_ARGS_TO_STDOUT='false',ANSIBLE_NOCOLOR='1')
    return env

def append(run,name,value,directory_fd=None):
    raw=(json.dumps(value,sort_keys=True)+'\n').encode()
    fd=os.open(name if directory_fd is not None else run/name,
               os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400,dir_fd=directory_fd)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if directory_fd is not None:os.fsync(directory_fd)
    else:
        fd=os.open(run,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)

def private_run(cap,require_):
    require_(cap.resolve(strict=True)==cap,'OUTPUT_CAPABILITY_LINK_REJECTED')
    capfd=os.open(cap,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    parentfd=runfd=None
    try:
        parentfd=os.open('runs',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=capfd)
        parent=os.fstat(parentfd)
        require_(parent.st_uid==os.getuid() and stat.S_IMODE(parent.st_mode)==0o700,'OUTPUT_DIRECTORY_CUSTODY_REJECTED')
        name='check-'+secrets.token_hex(12)
        os.mkdir(name,0o700,dir_fd=parentfd)
        runfd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parentfd)
        anchor=os.fstat(runfd);cap_anchor=os.fstat(capfd)
        run=cap/'runs'/name
        def verify():
            require_(cap.resolve(strict=True)==cap and run.resolve(strict=True)==run,'OUTPUT_DIRECTORY_LINK_REJECTED')
            for named,retained in ((cap.lstat(),cap_anchor),
                (os.stat('runs',dir_fd=capfd,follow_symlinks=False),parent),
                (os.stat(name,dir_fd=parentfd,follow_symlinks=False),anchor)):
                require_((named.st_dev,named.st_ino)==(retained.st_dev,retained.st_ino)
                    and stat.S_ISDIR(named.st_mode) and named.st_uid==os.getuid()
                    and stat.S_IMODE(named.st_mode)==0o700,'OUTPUT_DIRECTORY_REPLACED')
        verify()
        for sub in ('home','tmp','state'):os.mkdir(sub,0o700,dir_fd=runfd)
        verify()
        return run,runfd,parentfd,capfd,verify
    except BaseException:
        for fd in (runfd,parentfd,capfd):
            if fd is not None:os.close(fd)
        raise

def dispatch(g,selection,root,cap,policy_pin,recheck,executor=subprocess.run):
    run,runfd,parentfd,capfd,verify=private_run(cap,g.require)
    record={'schema':'ansible-exact-check-operation-v1','task_id':g.TASK,'session_id':g.SESSION,
       'entry':selection['entry'],'target':selection['target'],'public_argv':selection['argv'],
       'policy_sha256':policy_pin,'mode':MODE,'profile_or_extra_variables':False,
       'automatic_retry':False,'created_unix':int(time.time())}
    try:
        append(run,'prepared.json',dict(record,state='PREPARED'),runfd)
        recheck()
        verify()
        append(run,'requested.json',dict(record,state='DISPATCH_REQUESTED_OUTCOME_UNKNOWN'),runfd)
        try:
            result=executor(command(g,selection,root),cwd=root/DEPENDENCY/'view'/selection['repo'],
              env=environment(g,run,root,cap),stdin=subprocess.DEVNULL,close_fds=True,check=False,timeout=1800)
            recheck();verify()
        except BaseException:
            append(run,'unknown.json',dict(record,state='UNKNOWN_NO_REPLAY'),runfd)
            raise
        append(run,'completed.json',dict(record,state='COMPLETED',exit=result.returncode,
                                         control_rechecked=True,finished_unix=int(time.time())),runfd)
        return result.returncode
    finally:
        for fd in (runfd,parentfd,capfd):os.close(fd)

def main(argv):
    cap=ROOT/CAP_NAME
    if Path(__file__).resolve()!=cap/'guard.py':raise RuntimeError('public entry relocated')
    g=library();g.caller(os.environ,Path.cwd().resolve())
    selection=g.request(Path.cwd().resolve(),argv)
    policy,pin=validate(g,ROOT,cap)
    if selection['mode']=='contract':
        requirements={name:list(value['required_names']) for name,value in policy['profiles'].items()}
        for name,names in requirements.items():
            if 'ingress-' in name and 'coup_domain_name' not in names:names.append('coup_domain_name')
        print(json.dumps({'schema':'ansible-exact-check-execution-v1','mode':MODE,
          'control_sha256':sha(g.regular(cap,'guard.py')),'policy_sha256':pin,
          'task_id':g.TASK,'session_id':g.SESSION,'check_route':'ACTIVE',
          'deployment_data':'NOT_SUPPLIED; Ansible may fail its own input assertions',
          'requirements_informational_not_dispatch_gate':requirements,
          'implicit_fact_gathering':False,'profile_or_extra_variables':False,
          'ssh_reference':g.ssh_reference(policy),'host_dispatch':False,
          'native_host_check_acceptance':'NOT_RUN'},sort_keys=True))
        return 0
    g.require(g.ssh_reference(policy)['existing_identity_reference_readable'],'EXISTING_SSH_IDENTITY_UNAVAILABLE')
    return dispatch(g,selection,ROOT,cap,pin,lambda:validate(g,ROOT,cap))

if __name__=='__main__':
    try:raise SystemExit(main(sys.argv[1:]))
    except Exception as e:
        code=getattr(e,'code','CHECK_PRECONDITION_OR_OPERATION_UNKNOWN')
        print(json.dumps({'component':'ansible-exact-check-execution-v1','mode':MODE,'code':code,
          'control_sha256':sha(Path(__file__).read_bytes()),'automatic_retry':False,
          'host_effect':'consult any requested/unknown/completed journal; no replay'},sort_keys=True),file=sys.stderr)
        raise SystemExit(64 if code.startswith(('CALLER_','CHECK_ARGV','CHECK_PLAYBOOK')) else 78)
