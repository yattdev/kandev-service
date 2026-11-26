#!/usr/bin/env python3
"""Read installed public scripts, then run fixtures in a socket-free namespace."""
import json
from pathlib import Path
import subprocess
import sys

assert sys.argv[1:] in ([], ['--require-exact-clone'])
payload = {'test': Path(__file__).with_name('fixture.py').read_text(), 'strict': bool(sys.argv[1:])}
helper = r'''
import json,pathlib,subprocess,sys
data=json.load(sys.stdin)
platform={name:pathlib.Path('/usr/local/bin',name).read_text() for name in
 ('kandev-agent-docker-broker','kandev-agent-docker-operations.py','docker','kandev-agent-docker-client')}
bootstrap=r"""import json,pathlib,os,sys
data,platform=json.load(sys.stdin)
for name,source in platform.items():
 path=pathlib.Path('/usr/local/bin',name);path.write_text(source);path.chmod(0o555)
test=pathlib.Path('/tmp/capacity-fixture.py');test.write_text(data['test'])
selection=['--require-exact-clone','CapacityTests.test_same_task_registered_sibling_clone_is_currently_admitted'] if data['strict'] else []
os.execv('/usr/bin/python3',['python3','-I',str(test),*selection])
"""
argv=['bwrap','--unshare-user','--uid','0','--gid','0','--unshare-net','--tmpfs','/',
 '--ro-bind','/usr','/usr','--tmpfs','/usr/local/bin',
 '--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/bin','/bin',
 '--ro-bind','/proc','/proc','--dev','/dev','--dir','/etc',
 '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--dir','/run','--dir','/tmp',
 '--die-with-parent','--clearenv','--setenv','PATH','/usr/local/bin:/usr/bin:/bin',
 '--chdir','/tmp','/usr/bin/python3','-I','-c',bootstrap]
raise SystemExit(subprocess.run(argv,input=json.dumps([data,platform]).encode()).returncode)
'''
raise SystemExit(subprocess.run(['docker', 'exec', '-i', 'kandev', '/usr/bin/python3', '-I', '-c',
                                helper], input=json.dumps(payload).encode()).returncode)
