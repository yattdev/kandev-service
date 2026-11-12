"""Closed current-graph Ansible --check admission; no general Ansible/SSH CLI.

Installed into a NEW capability directory. Existing metadata and syntax runners
remain unchanged. The caller's outer filesystem/identity guard is authoritative;
this adds exact argv, source/configuration and check-safety admission. It does not
mint a session/credential or assert historical namespace provenance.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import time
import yaml

ROOT=Path('/data/tasks/8353-co-up-and-inatr_jobh9tr5')
CAP_NAME='.support-ansible-check-af32a1d0-3b0bf10a'
TASK='8096dddf-62d8-4418-b0e2-6be6229942d9'
SESSION='af32a1d0-da84-453d-94ab-cb9769725719'
WORKSPACE='25f53734-5aea-490e-b7ba-d5da6fe821dd'
OLD_NAME='.support-ansible-af32a1d0-80b089ff'
SYNTAX_NAME='.support-ansible-git-af32a1d0-a0adb361'
BASE_ADMISSION='09d992140fce6dff3ea1a4b5b7598cbc98020ea1a963be2dbadd362ac67d8186'
BASE_GUARD='021ff796c523a14234dc8aeb8cb24e1475208243d71b82c91199973409bc51bf'
HEADS={'inno-staging':'a5274a6e4fd70fff061dc9092acd89b423ad7c40',
       'inno-prod':'d073a5998cd577d1444506ebdaa671d45b217288'}
PLAYS={'coup-docker':'co-up','inatrace-backend':'backend','inatrace-frontend':'frontend','inatrace-ingress':'ingress'}
IGNORED_NAMES={'GH_TOKEN','GITLAB_TOKEN','KANDEV_AGENT_DOCKER_TOKEN','GIT_ASKPASS',
 'GIT_CONFIG_COUNT','GIT_OPTIONAL_LOCKS','GIT_TERMINAL_PROMPT',
 *(f'GIT_CONFIG_KEY_{i}' for i in range(5)),*(f'GIT_CONFIG_VALUE_{i}' for i in range(5))}
IDENTITY_NAMES=('KANDEV_TASK_ID','KANDEV_SESSION_ID','KANDEV_WORKSPACE_ID')
META={'name','when','vars','register','changed_when','failed_when','no_log','loop','loop_control',
 'become','become_user','become_method','notify','tags','ignore_errors','run_once','args',
 'block','rescue','always','until','retries','delay','environment','check_mode','delegate_to',
 'local_action','connection','collections','throttle','any_errors_fatal'}
READ_ACTIONS={'ansible.builtin.assert','ansible.builtin.stat','ansible.builtin.slurp'}
GATED_ACTIONS=READ_ACTIONS|{'ansible.builtin.command','ansible.builtin.file','ansible.builtin.git',
 'ansible.builtin.template','ansible.builtin.service'}

class Denied(RuntimeError):
    def __init__(self,code,details=None):self.code=code;self.details=details or {};super().__init__(code)
def require(ok,code):
    if not ok:raise Denied(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def regular(base,name,limit=4*1024*1024,private=False):
    rel=PurePosixPath(name)
    require(name==str(rel) and not rel.is_absolute() and '..' not in rel.parts and bool(rel.parts),'PATH_REJECTED')
    directory=os.open(base,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        root_uid=os.fstat(directory).st_uid
        for part in rel.parts[:-1]:
            following=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=following
        fd=os.open(rel.parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        with os.fdopen(fd,'rb') as stream:
            before=os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_uid==root_uid
                    and before.st_size<=limit,'REGULAR_FILE_CUSTODY_REJECTED')
            if private:require(not before.st_mode&0o077,'PRIVATE_INPUT_MODE_REJECTED')
            raw=stream.read(limit+1)
            require(len(raw)==before.st_size and fingerprint(before)==fingerprint(os.fstat(stream.fileno()))
                    ==fingerprint(os.stat(rel.parts[-1],dir_fd=directory,follow_symlinks=False)),
                    'FILE_CHANGED_DURING_READ')
            return raw
    finally:os.close(directory)

def caller(env,cwd,root=ROOT):
    require(env.get('KANDEV_TASK_ID')==TASK and env.get('KANDEV_SESSION_ID')==SESSION,
            'CALLER_IDENTITY_REJECTED')
    require(env.get('KANDEV_WORKSPACE_ID',WORKSPACE)==WORKSPACE,'CALLER_WORKSPACE_REJECTED')
    require(not root.is_symlink() and root.resolve()==root,'REGISTERED_ROOT_CHANGED')
    names=set(env)-IGNORED_NAMES
    forbidden=[k for k in names if k.startswith(('ANSIBLE_','PYTHON','GIT_'))]
    forbidden += [k for k in names if re.search(r'(^|_)(SSH_AUTH_SOCK|PASSWORD|PASSWD|TOKEN|SECRET|CREDENTIAL|PRIVATE_KEY|VAULT|APP_KEY)($|_)',k)]
    require(not forbidden,'AMBIENT_CONFIGURATION_REJECTED')
    require(cwd in (root/'inno-staging',root/'inno-prod'),'CALLER_CWD_REJECTED')

def request(cwd,argv,root=ROOT):
    repo=cwd.name;require(cwd==root/repo and repo in HEADS,'CALLER_CWD_REJECTED')
    env='staging' if repo=='inno-staging' else 'prod';target='staging10' if env=='staging' else 'prod17'
    if argv==['--contract']:return {'mode':'contract','repo':repo,'target':target}
    require(len(argv)==6 and argv[:4]==['-i','inventory','-l',target] and argv[-1]=='--check',
            'CHECK_ARGV_REJECTED')
    choices={prefix+'-'+env+'.yml':kind for prefix,kind in PLAYS.items()}
    require(argv[4] in choices,'CHECK_PLAYBOOK_REJECTED')
    return {'mode':'check','repo':repo,'target':target,'entry':repo+'/'+argv[4],
            'kind':choices[argv[4]],'argv':list(argv)}

def safety(doc):
    """No evaluated lookups, local execution or check_mode:false, even in skipped blocks."""
    require(not re.search(r'\b(?:lookup|query|q)\s*\(',json.dumps(doc)),'CONTROLLER_LOOKUP_REJECTED')
    def walk(value,gated=False,no_log=False):
        if isinstance(value,list):
            for child in value:walk(child,gated,no_log)
        elif isinstance(value,dict):
            require(value.get('check_mode',True) is True,'CHECK_MODE_OVERRIDE_REJECTED')
            require(not any(k in value for k in ('local_action','delegate_to','connection','environment')),
                    'CONTROLLER_OVERRIDE_REJECTED')
            require(not any(str(k).startswith('ansible_') for k in value.get('vars',{})),
                    'MAGIC_VARIABLE_OVERRIDE_REJECTED')
            gated=gated or value.get('when')=='not ansible_check_mode'
            if 'no_log' in value:
                require(type(value['no_log']) is bool,'NO_LOG_EXPRESSION_REJECTED')
                no_log=value['no_log']
            if any(k in value for k in ('hosts','tasks','pre_tasks','post_tasks','handlers')):
                require(not value.get('roles') and not value.get('collections'),'EXTENSION_REJECTED')
            else:
                actions=[k for k in value if k not in META]
                require(len(actions)<=1,'TASK_SCHEMA_REJECTED')
                for action in actions:
                    if action=='ansible.builtin.import_tasks':
                        require(isinstance(value[action],str) and '{{' not in value[action],
                                'DYNAMIC_IMPORT_REJECTED')
                    else:
                        require(action in (GATED_ACTIONS if gated else READ_ACTIONS),
                                'UNSAFE_CHECK_ACTION_REJECTED')
                        if action=='ansible.builtin.slurp' or (action=='ansible.builtin.assert'
                                and ('b64decode' in str(value[action]) or '.content' in str(value))):
                            require(no_log,'SECRET_NO_LOG_REQUIRED')
            for key in ('tasks','pre_tasks','post_tasks','handlers','block','rescue','always'):
                if key in value:walk(value[key],gated,no_log)
    walk(doc)

def read_policy(cap):
    raw=regular(cap,'policy.json',256*1024);p=json.loads(raw)
    require(p['schema']=='ansible-exact-host-check-v1' and p['task_id']==TASK
            and p['session_id']==SESSION and p['workspace_id']==WORKSPACE and p['heads']==HEADS,
            'POLICY_BINDING_REJECTED')
    require(p['host_dispatch_authorized'] is False and len(p['profiles'])==8
            and all(v['state']=='INPUTS_REQUIRED' for v in p['profiles'].values()),
            'HOST_EXECUTION_NOT_ADMITTED_IN_THIS_REVISION')
    require(p['base_admission_sha256']==BASE_ADMISSION and p['base_guard_sha256']==BASE_GUARD,
            'POLICY_BASE_REJECTED')
    observed=set()
    for parent,dirs,files in os.walk(cap/'view',followlinks=False):
        require(len(observed)+len(files)<=128,'CHECK_VIEW_LIMIT')
        require(all(not (Path(parent)/name).is_symlink() for name in dirs+files),'CHECK_VIEW_LINK_REJECTED')
        observed.update('view/'+str((Path(parent)/name).relative_to(cap/'view')) for name in files)
    require(observed=={name for name in p['capability_files'] if name.startswith('view/')},'CHECK_VIEW_MEMBERSHIP_DRIFT')
    for name,pin in p['capability_files'].items():
        require(sha(regular(cap,name))==pin,'CHECK_CAPABILITY_DRIFT')
    return p,sha(raw)

def source_and_runtime(policy,root,cap):
    syntax=root/SYNTAX_NAME;old=root/OLD_NAME
    admission_raw=regular(syntax,'admission.json');require(sha(admission_raw)==BASE_ADMISSION,'SYNTAX_ADMISSION_DRIFT')
    guard_raw=regular(syntax,'guard.py');require(sha(guard_raw)==BASE_GUARD,'SYNTAX_GUARD_DRIFT')
    admission=json.loads(admission_raw)
    # Only exact previously reviewed public code is loaded; no engine/parser or
    # old main/CLI is invoked and no identity environment is fabricated.
    module={'__file__':str(syntax/'guard.py'),'__name__':'reviewed_syntax_integrity'}
    exec(compile(guard_raw,str(syntax/'guard.py'),'exec'),module)
    module['integrity'](syntax,admission);module['runtime'](old,admission)
    module['sources'](root,admission)
    for name,pin in admission['files'].items():
        data=regular(root,name);require(sha(data)==pin,'PUBLIC_SOURCE_DRIFT')
        if name.endswith('.yml') and '/vars/' not in name:safety(yaml.safe_load(data))
        require(sha(regular(cap,'view/'+name))==pin,'CHECK_VIEW_DRIFT')
    for repo,pin in policy['inventory_sha256'].items():
        require(sha(regular(root,repo+'/inventory'))==pin,'INVENTORY_DRIFT')
    return admission

def inputs(policy,selection,root):
    profile=policy['profiles'][selection['entry']]
    if profile['state']!='READY':
        raise Denied('CHECK_INPUTS_UNQUALIFIED',{'missing_names':profile['missing_names'],
                    'required_private_reference':profile['input_ref']})
    raw=regular(root,profile['input_ref'],65536,private=True)
    require(sha(raw)==profile['sha256'],'CHECK_INPUT_DRIFT')
    data=json.loads(raw)
    require(isinstance(data,dict) and all(isinstance(k,str) and re.fullmatch('[a-z][a-z0-9_]*',k)
            and not k.startswith('ansible_') for k in data),'CHECK_INPUT_SCHEMA_REJECTED')
    require(set(profile['required_names']).issubset(data),'CHECK_INPUTS_MISSING')
    require(set(data).issubset(profile.get('allowed_names',profile['required_names'])),
            'CHECK_INPUT_NAME_REJECTED')
    for value in data.values():
        require(type(value) in (str,int,bool) and not (isinstance(value,str)
                and any(token in value for token in ('{{','{%','lookup(','query('))),
                'CHECK_INPUT_EXPRESSION_REJECTED')
    if selection['kind']!='ingress':
        require(isinstance(data['deployment_revision'],str) and re.fullmatch('[0-9a-f]{40}',data['deployment_revision']),
                'CHECK_REVISION_REJECTED')
        require(isinstance(data['deployment_repo_url'],str) and bool(data['deployment_repo_url'].strip())
                and not re.search(r'://[^/]*@',data['deployment_repo_url']),'CHECK_REPOSITORY_REFERENCE_REJECTED')
    return profile,raw

def environment(run,cap,root):
    return {'HOME':str(run/'home'),'PATH':str(root/OLD_NAME/'venv/bin')+':/usr/bin:/bin',
       'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TMPDIR':str(run/'tmp'),'PYTHONNOUSERSITE':'1',
       'PYTHONDONTWRITEBYTECODE':'1','ANSIBLE_HOME':str(run/'state'),
       'ANSIBLE_CONFIG':str(cap/'ansible.cfg'),'ANSIBLE_LOCAL_TEMP':str(run/'tmp'),
       'ANSIBLE_COLLECTIONS_PATH':str(cap/'empty'),'ANSIBLE_COLLECTIONS_SCAN_SYS_PATH':'false',
       'ANSIBLE_SSH_ARGS':'-F '+str(cap/'ssh_config'),'ANSIBLE_HOST_KEY_CHECKING':'true'}

def ssh_reference(policy,identity=Path('/data/home/.ssh/id_rsa')):
    try:
        info=identity.lstat()
        readable=(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
                  and not info.st_mode&0o077 and os.access(identity,os.R_OK))
    except OSError:readable=False
    return {'existing_identity_reference_readable':bool(readable),
            'identity_contents_read':False,'fixed_host_key_fingerprints':policy['host_keys'],
            'host_authentication_or_become_tested':False}

def dispatch(policy,selection,profile,input_bytes,root,cap,executor=subprocess.run):
    require(policy['host_dispatch_authorized'] is True,'HOST_PROFILE_NOT_ACTIVATED')
    identity=Path('/data/home/.ssh/id_rsa')
    info=identity.lstat();require(stat.S_ISREG(info.st_mode) and info.st_nlink==1
        and info.st_uid==os.getuid() and not info.st_mode&0o077 and os.access(identity,os.R_OK),
        'EXISTING_SSH_IDENTITY_UNAVAILABLE')
    run=Path(tempfile.mkdtemp(prefix='check-',dir=cap/'runs'))
    for name in ('home','tmp','state'):(run/name).mkdir(mode=0o700)
    snapshot=run/'inputs.json'
    with snapshot.open('xb') as stream:stream.write(input_bytes);stream.flush();os.fsync(stream.fileno())
    snapshot.chmod(0o400)
    engine=root/OLD_NAME/'venv/bin/ansible-playbook'
    command=[str(engine),'-i',str(cap/('inventory-'+selection['repo']+'.ini')),
             '-l',selection['target'],str(cap/'view'/selection['entry']),'--check',
             '--extra-vars','@'+str(snapshot)]
    before=sha(regular(root,profile['input_ref'],65536,private=True))
    requested={'schema':'ansible-host-check-dispatch-v1','entry':selection['entry'],'state':'DISPATCH_REQUESTED_OUTCOME_UNKNOWN','input_sha256':before}
    with (run/'dispatch.json').open('x') as f:
        json.dump(requested,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    result=executor(command,cwd=cap/'view'/selection['repo'],env=environment(run,cap,root),
                    stdin=subprocess.DEVNULL,close_fds=True,check=False,timeout=1800)
    require(before==sha(regular(root,profile['input_ref'],65536,private=True)),'CHECK_INPUT_CHANGED_DURING_RUN')
    receipt={'schema':'ansible-exact-host-check-exit-v1','entry':selection['entry'],
       'target':selection['target'],'exit':result.returncode,'control_sha256':sha(Path(__file__).read_bytes()),
       'input_sha256':before,'host_check_only':True,'deployment':False,'source_recheck':'required by caller',
       'finished_unix':int(time.time())}
    with (run/'receipt.json').open('x') as f:json.dump(receipt,f,sort_keys=True);f.write('\n')
    return result.returncode

def main(argv):
    cap=ROOT/CAP_NAME
    require(Path(__file__).resolve()==cap/'guard.py','CHECK_CAPABILITY_RELOCATED')
    cwd=Path.cwd().resolve();caller(os.environ,cwd)
    selection=request(cwd,argv);policy,pin=read_policy(cap)
    source_and_runtime(policy,ROOT,cap)
    if selection['mode']=='contract':
        print(json.dumps({'schema':policy['schema'],'control_sha256':sha(Path(__file__).read_bytes()),
          'policy_sha256':pin,'task_id':TASK,'session_id':SESSION,'cwd':str(cwd),
          'ssh_reference':ssh_reference(policy),'checks':list(policy['profiles']),'profiles':{k:{x:v[x] for x in ('state','missing_names','input_ref')}
          for k,v in policy['profiles'].items()},'host_dispatch':False,
          'original_caller_acceptance':'contract read only; host authentication and checks not proved'},sort_keys=True))
        return 0
    profile,input_bytes=inputs(policy,selection,ROOT)
    require(policy['host_dispatch_authorized'] is True,'HOST_PROFILE_NOT_ACTIVATED')
    identity=Path('/data/home/.ssh/id_rsa')
    info=identity.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
            and not info.st_mode&0o077 and os.access(identity,os.R_OK),'EXISTING_SSH_IDENTITY_UNAVAILABLE')
    try:
        code=dispatch(policy,selection,profile,input_bytes,ROOT,cap)
        source_and_runtime(policy,ROOT,cap)
    except Exception:
        raise Denied('CHECK_DISPATCH_OR_RECHECK_UNKNOWN',{'host_dispatch':'POSSIBLY_REQUESTED','automatic_retry':False}) from None
    return code

if __name__=='__main__':
    try:raise SystemExit(main(sys.argv[1:]))
    except Denied as e:
        print(json.dumps({'component':'ansible-exact-host-check-v1','code':e.code,
              'control_sha256':sha(Path(__file__).read_bytes()),'details':e.details,
              'host_dispatch':e.details.get('host_dispatch',False),'acceptance':False},sort_keys=True),file=sys.stderr)
        raise SystemExit(64 if e.code.startswith(('CALLER_','CHECK_ARGV','CHECK_PLAYBOOK')) else 78)
    except (OSError,ValueError,yaml.YAMLError,subprocess.SubprocessError):
        print('Ansible host-check capability: precondition failed; no automatic retry; preserve any run receipt',file=sys.stderr)
        raise SystemExit(78)
