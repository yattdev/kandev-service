#!/usr/bin/env python3
"""Stage source candidate only in a private namespace, never the live loader."""
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
payload = {'candidate': (root / 'scripts/kandev-agent-docker-operations.py').read_text(),
           'legacy': (root / 'docs/container-capacity-e642c159/pass2/fixture.py').read_text(),
           'tests': (root / 'tests/test-clone-container-metadata.py').read_text()}
helper = r'''
import json,pathlib,subprocess,sys
p=json.load(sys.stdin)
public={n:pathlib.Path('/usr/local/bin',n).read_text() for n in ('docker','kandev-agent-docker-client','kandev-agent-docker-broker')}
public['kandev-agent-docker-operations.py']=p['candidate']
bootstrap=r"""import json,pathlib,os
p,public=json.load(__import__('sys').stdin)
for n,s in public.items():
 f=pathlib.Path('/usr/local/bin',n);f.write_text(s);f.chmod(0o555)
pathlib.Path('/tmp/legacy-capacity.py').write_text(p['legacy'])
pathlib.Path('/tmp/strict-capacity.py').write_text(p['tests'])
os.execv('/usr/bin/python3',['python3','-I','/tmp/strict-capacity.py'])
"""
argv=['bwrap','--unshare-user','--uid','0','--gid','0','--unshare-net','--tmpfs','/',
 '--ro-bind','/usr','/usr','--tmpfs','/usr/local/bin','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
 '--ro-bind','/bin','/bin','--ro-bind','/proc','/proc','--dev','/dev','--dir','/etc',
 '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--dir','/run','--dir','/tmp','--die-with-parent',
 '--clearenv','--setenv','PATH','/usr/local/bin:/usr/bin:/bin','--chdir','/tmp','/usr/bin/python3','-I','-c',bootstrap]
raise SystemExit(subprocess.run(argv,input=json.dumps([p,public]).encode()).returncode)
'''
raise SystemExit(subprocess.run(['docker','exec','-i','kandev','/usr/bin/python3','-I','-c',helper],
                               input=json.dumps(payload).encode()).returncode)
