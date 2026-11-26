#!/usr/bin/env python3
"""Existing glab parser only, in a private filesystem/network namespace.

No owner context, task mounts, configuration, auth source, sockets or provider.
The cleared environment is synthetic isolation, never a real caller workaround.
"""
import json
import subprocess
import sys

helper = r'''
import hashlib,json,pathlib,subprocess
prefix=['bwrap','--unshare-user','--uid','0','--gid','0','--unshare-net','--tmpfs','/',
 '--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
 '--ro-bind','/bin','/bin','--ro-bind','/proc','/proc','--dev','/dev','--dir','/etc',
 '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--dir','/tmp','--dir','/run',
 '--clearenv','--setenv','PATH','/usr/bin:/bin','--setenv','HOME','/tmp',
 '--setenv','GLAB_CONFIG_DIR','/tmp/config',
 '--setenv','GLAB_CHECK_UPDATE','false','--setenv','GLAB_SEND_TELEMETRY','false',
 '--setenv','GLAB_NO_PROMPT','true','--chdir','/tmp','--die-with-parent','/usr/bin/glab']
results=[]
for args in [['api','--help'],['api','--no-redirect'],['api','--no-retry']]:
 r=subprocess.run(prefix+args,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=10)
 if args==['api','--help']:
  assert r.returncode==0 and '--no-redirect' not in r.stdout and '--no-retry' not in r.stdout
 else:
  assert r.returncode!=0 and 'unknown flag' in r.stderr.lower()
 results.append({'argv':args,'returncode':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
print(json.dumps({'installed_glab_sha256':hashlib.sha256(pathlib.Path('/usr/bin/glab').read_bytes()).hexdigest(),
 'synthetic_isolation':True,'synthetic_auxiliary_controls_only':True,'real_owner_environment_changed':False,'owner_operations':0,'real_provider_requests':0,'results':results}))
'''
result = subprocess.run(['docker', 'exec', '-i', 'kandev', '/usr/bin/python3', '-I', '-c', helper],
                        capture_output=True, text=True, timeout=45)
if result.returncode:
    # This stream contains only private namespace fixture diagnostics, with no
    # live HOME/config/task mounts or inherited credential environment.
    sys.stderr.write(result.stderr[-8000:])
    raise SystemExit('Private installed-parser fixture failed; preserve captured diagnosis.')
payload = json.loads(result.stdout)
assert payload['installed_glab_sha256'] == '70dd1dd931a8de955098c9e27cc26d346275e8b04f8ae314b746f234409becca'
print(json.dumps(payload, indent=2))
