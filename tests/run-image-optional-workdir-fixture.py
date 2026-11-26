#!/usr/bin/env python3
"""Private actual-wrapper/client/native formatter qualification, no live engine."""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('mode', choices=['baseline', 'candidate', 'installed'])
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
payload = {'test': (root / 'tests/test-image-optional-workdir.py').read_text()}
if args.mode == 'candidate':
    payload['candidate'] = (root / 'scripts/kandev-agent-docker-operations.py').read_text()
helper = r'''
import json,pathlib,subprocess,sys
data=json.load(sys.stdin)
platform={name:pathlib.Path('/usr/local/bin',name).read_text() for name in
 ('kandev-agent-docker-broker','kandev-agent-docker-operations.py','docker','kandev-agent-docker-client')}
if sys.argv[1]=='candidate':platform['kandev-agent-docker-operations.py']=data['candidate']
bootstrap=r"""import json,pathlib,os,sys
data,platform=json.load(sys.stdin)
for name,source in platform.items():
 path=pathlib.Path('/usr/local/bin',name);path.write_text(source);path.chmod(0o555)
test=pathlib.Path('/tmp/optional-workdir.py');test.write_text(data['test'])
selection=['OptionalWorkdirTests.test_omitted_workdir_tag_and_exact_id_are_curated'] if sys.argv[1]=='baseline' else []
os.execv('/usr/bin/python3',['python3','-I',str(test),*selection])
"""
argv=['bwrap','--unshare-user','--uid','0','--gid','0','--unshare-net','--tmpfs','/',
 '--ro-bind','/usr','/usr','--tmpfs','/usr/local/bin','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
 '--ro-bind','/bin','/bin','--ro-bind','/proc','/proc','--dev','/dev','--dir','/etc',
 '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--dir','/run','--dir','/tmp',
 '--die-with-parent','--clearenv','--setenv','PATH','/usr/local/bin:/usr/bin:/bin','--chdir','/tmp',
 '/usr/bin/python3','-I','-c',bootstrap,sys.argv[1]]
raise SystemExit(subprocess.run(argv,input=json.dumps([data,platform]).encode()).returncode)
'''
raise SystemExit(subprocess.run(['docker','exec','-i','kandev','/usr/bin/python3','-I','-c',helper,args.mode],
                               input=json.dumps(payload).encode()).returncode)
