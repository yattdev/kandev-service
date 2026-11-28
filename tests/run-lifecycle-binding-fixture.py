#!/usr/bin/env python3
"""Exact public installed controls in a private root/network, no live task data."""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('mode', choices=['baseline', 'candidate', 'installed'])
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
payload = {'test': (root/'tests/test-task-lifecycle.py').read_text()}
if args.mode == 'candidate':
    payload['candidate'] = (root/'docs/lifecycle-access-4672962b/operations.py.txt').read_text()
helper = r'''
import hashlib,json,pathlib,subprocess,sys
data=json.load(sys.stdin)
names=('kandev-agent-docker-broker','kandev-agent-docker-operations.py','kandev-test-worker.py',
       'kandev-agent-guard','docker','kandev-agent-docker-client')
platform={name:pathlib.Path('/usr/local/bin',name).read_text() for name in names}
if sys.argv[1]=='candidate':platform['kandev-agent-docker-operations.py']=data['candidate']
print(json.dumps({'mode':sys.argv[1], 'public_code_sha256':{n:hashlib.sha256(s.encode()).hexdigest() for n,s in platform.items()},
 'synthetic_backend_controller':'copied public Python interpreter', 'guard':'actual installed public script',
 'live_lifecycle_reads':0,'engine_calls':0,'authorization_function_mocks':0}),flush=True)
bootstrap=r"""import json,pathlib,os,shutil,sys
data,platform=json.load(sys.stdin)
for name,source in platform.items():
 p=pathlib.Path('/usr/local/bin',name);p.write_text(source);p.chmod(0o555)
for target in ('/app/apps/backend/bin/kandev','/usr/local/bin/agentctl'):
 shutil.copyfile('/usr/bin/python3',target);pathlib.Path(target).chmod(0o555)
test=pathlib.Path('/tmp/lifecycle.py');test.write_text(data['test'])
selection=['LifecycleTests.test_native_shared_controller_uses_original_exact_guard'] if sys.argv[1]=='baseline' else []
os.execv('/app/apps/backend/bin/kandev',['__backend','-I',str(test),'--isolated','--installed',*selection])
"""
argv=['bwrap','--unshare-user','--uid','0','--gid','0','--unshare-net','--tmpfs','/',
 '--ro-bind','/usr','/usr','--tmpfs','/usr/local/bin','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
 '--ro-bind','/bin','/bin','--proc','/proc','--dev','/dev','--dir','/etc',
 '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--dir','/run','--dir','/tmp',
 '--dir','/data/tasks','--dir','/app/apps/backend/bin',
 '--die-with-parent','--clearenv','--setenv','PATH','/usr/local/bin:/usr/bin:/bin','--chdir','/tmp',
 '/usr/bin/python3','-I','-c',bootstrap,sys.argv[1]]
raise SystemExit(subprocess.run(argv,input=json.dumps([data,platform]).encode(),timeout=100).returncode)
'''
raise SystemExit(subprocess.run(['docker','exec','-i','kandev','/usr/bin/python3','-I','-B','-c',helper,args.mode],
                               input=json.dumps(payload).encode(),timeout=110).returncode)
