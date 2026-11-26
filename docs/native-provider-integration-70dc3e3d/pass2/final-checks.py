from pathlib import Path
import subprocess,json,hashlib,tempfile
p=Path('/tmp/kandev-70dc3e3d');q=p/'pass2';source=Path('/home/ayattara/Code/kandev-source/.support-worktrees/glab-exact-read-70dc3e3d');go=str(p/'sdk/go/bin/go');modfile=str(p/'pass1/native-build-input-v2/candidate.mod')
h=q/'final-home';h.mkdir(exist_ok=True)
env={'PATH':'/usr/bin:/bin','HOME':str(h),'XDG_CONFIG_HOME':str(h/'xdg'),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0','GOENV':'off','GOTOOLCHAIN':'local','GOWORK':'off','GOPROXY':'off','GOSUMDB':'off','GOMODCACHE':str(p/'modules'),'GOCACHE':str(p/'go-cache'),'GOPATH':str(p/'gopath'),'GOMAXPROCS':'2','LANG':'C.UTF-8','TZ':'UTC'}
results=[]
def run(name,argv,cwd=source,localenv=None):
 print('START',name,flush=True)
 r=subprocess.run(argv,cwd=cwd,env=localenv or env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
 (q/(name+'.txt')).write_bytes(r.stdout);results.append({'name':name,'argv':argv,'exit':r.returncode,'bytes':len(r.stdout),'sha256':hashlib.sha256(r.stdout).hexdigest()});(q/'final-checks.json').write_text(json.dumps(results,indent=2)+'\n');print('DONE',name,r.returncode,flush=True)
 if r.returncode:print(r.stdout.decode()[-1500:],flush=True);raise SystemExit(r.returncode)
run('comments', [go,'run','-modfile',modfile,'-mod=readonly','./scripts/comment-overlap','-max-findings','0','internal/nativeexact/issuer_kernel_linux_test.go'])
normal=[go,'test','-modfile',modfile,'-mod=readonly','-trimpath','-race','-count=1','-json','-run','^(Test_(parseConfig|Get_configReadSequence|ParseConfigFilePermissions|SearchConfigFile|ConfigFile|ConfigDir|checkForDuplicateConfigs)|TestHasSafeSharedPerms|TestParseConfigFile_Permissions)','./internal/config']
run('normal-native-config',normal)
run('prepare-tests',['/usr/bin/python3','compat/exactread-xdg/test_prepare.py'])
legacy=dict(env,GOCACHE='/tmp/kandev-exactread-87746-gocache')
run('prior-native-functions',['/usr/bin/python3','docs/provider-exact-read-87746b5f/pass2/run-native-resolver-fixture.py',str(p/'baseline-source/internal/api/client.go')],cwd=Path('/home/ayattara/Code/kandev'),localenv=dict(legacy,PATH='/usr/local/go/bin:/usr/bin:/bin'))
run('prior-transport-edge',['/usr/bin/python3','docs/provider-exact-read-87746b5f/pass1/run-candidate-edge-tests.py'],cwd=Path('/home/ayattara/Code/kandev'),localenv=dict(legacy,PATH='/usr/local/go/bin:/usr/bin:/bin'))
assert (p/'bin/glab-reproduced-pass2').read_bytes()==(p/'bin/glab-candidate-pass1').read_bytes()
print('all focused preservation checks passed; binary identical',flush=True)
