#!/usr/bin/env python3
import argparse,hashlib,json,os,re,signal,subprocess,tempfile
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--binary',type=Path,required=True);parser.add_argument('--sha256',required=True);parser.add_argument('--expect',choices=['old-gap','closed'],required=True);args=parser.parse_args()
root=Path('/tmp/kandev-70dc3e3d').resolve();binary=args.binary.resolve(strict=True)
assert binary.is_relative_to(root) and binary.is_file()
assert hashlib.sha256(binary.read_bytes()).hexdigest()==args.sha256
os.umask(0o077);work=Path(tempfile.mkdtemp(prefix='pre-main-fixtures-',dir=root/'pass1'));results=[]
for kind in ['regular','auth-alias','fifo']:
 for phase in ['local','read']:
  case=work/(kind+'-'+phase);case.mkdir();home=case/'home';home.mkdir();xdg=case/'xdg';xdg.mkdir();auth=case/'glab';auth.mkdir()
  canary=b'hosts:\n  gitlab.savoirfairelinux.com:\n    user: public-fixture-account\n    token: public-fixture-not-a-secret\n'
  target=auth/'config.yml';target.write_bytes(canary);target.chmod(0o600)
  named=xdg/'user-dirs.dirs'
  if kind=='regular':named.write_bytes(b'XDG_DOCUMENTS_DIR="$HOME/FixtureDocuments"\n')
  elif kind=='auth-alias':named.symlink_to(target)
  else:os.mkfifo(named,0o600)
  env={'PATH':'/usr/bin:/bin','HOME':str(home),'XDG_CONFIG_HOME':str(xdg),'XDG_CACHE_HOME':str(case/'cache'),'XDG_DATA_HOME':str(case/'data'),'XDG_STATE_HOME':str(case/'state'),'XDG_RUNTIME_DIR':str(case/'runtime'),'GLAB_CONFIG_DIR':str(auth),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC'}
  trace=case/'syscalls'
  command=['/usr/bin/strace','-ff','-qq','-ttt','-s','4096','-e','trace=openat,openat2,read,close,%network','-e','raw=read,%network','-o',str(trace),str(binary),'kandev-exact-read',phase]
  process=subprocess.Popen(command,cwd=case,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  timed_out=False
  try:stdout,stderr=process.communicate(timeout=12)
  except subprocess.TimeoutExpired:
   timed_out=True;os.killpg(process.pid,signal.SIGKILL);stdout,stderr=process.communicate()
  calls=[];reads=[];traces=[]
  for f in sorted(case.glob('syscalls.*')):
   raw=f.read_bytes();traces.append({'file':f.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()});lines=raw.decode(errors='replace').splitlines();fd=None
   for line in lines:
    call=re.match(r'^\d+\.\d+\s+([a-zA-Z0-9_]+)\(',line)
    if call:calls.append((call.group(1),line))
    if str(named) in line and 'openat' in line:
     opened=re.search(r'= (\d+)(?: |$)',line)
     if opened:fd=int(opened.group(1))
    if fd is not None and re.search(r'read\((?:'+str(fd)+'|'+hex(fd)+r'),',line):
     amount=re.search(r'= (0x[0-9a-f]+|\d+)(?: |$)',line)
     if amount and int(amount.group(1),0)>0:reads.append(int(amount.group(1),0))
    if fd is not None and re.search(r'close\('+str(fd)+r'\)',line):fd=None
  opens=[line for name,line in calls if name in {'openat','openat2'}]
  network=[name for name,_ in calls if name not in {'openat','openat2','read','close'}]
  xdg_opens=[line for line in opens if str(named) in line];auth_opens=[line for line in opens if str(auth) in line]
  expected=(not timed_out and process.returncode==78 and not stdout and stderr==b'EXACT_READ_UNQUALIFIED\n' and not network and not auth_opens and not xdg_opens)
  result={'case':kind,'phase':phase,'exit':process.returncode,'external_supervisor_timeout_seconds':12,'timed_out':timed_out,'stdout_bytes':len(stdout),'stdout_sha256':hashlib.sha256(stdout).hexdigest(),'stderr_bytes':len(stderr),'stderr_sha256':hashlib.sha256(stderr).hexdigest(),'network_syscalls':len(network),'glab_auth_path_opens':len(auth_opens),'xdg_path_opens':len(xdg_opens),'xdg_fd_read_bytes':reads,'fixture_auth_sha256':hashlib.sha256(canary).hexdigest(),'fixture_alias_same_inode':kind=='auth-alias' and named.stat().st_ino==target.stat().st_ino,'trace_files':traces,'closed_before_any_fixture_config':expected}
  results.append(result);print(kind,phase,'timeout',timed_out,'xdg_opens',len(xdg_opens),'read_bytes',reads,'closed',expected,flush=True)
report={'scope':'PRIVATE WHOLE BUILT BINARY FIXTURES ONLY; no actual account, endpoint or owner access','binary':str(binary),'binary_sha256':args.sha256,'source_mode':args.expect,'private_directory':str(work),'results':results}
(work/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print('REPORT',work/'report.json',flush=True)
if args.expect=='closed':assert all(r['closed_before_any_fixture_config'] for r in results)
else:
 assert all(r['timed_out'] for r in results if r['case']=='fifo')
 assert all(r['xdg_fd_read_bytes'] and r['fixture_alias_same_inode'] for r in results if r['case']=='auth-alias')
