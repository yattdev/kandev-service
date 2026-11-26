from pathlib import Path
import subprocess,json,hashlib,tempfile
p=Path('/tmp/kandev-70dc3e3d');q=p/'pass1';source=Path('/home/ayattara/Code/kandev-source/.support-worktrees/glab-exact-read-70dc3e3d');go=str(p/'sdk/go/bin/go');modfile=str(q/'native-build-input-v2/candidate.mod')
h=q/'final-home';h.mkdir(exist_ok=True)
env={'PATH':'/usr/bin:/bin','HOME':str(h),'XDG_CONFIG_HOME':str(h/'xdg'),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0','GOENV':'off','GOTOOLCHAIN':'local','GOWORK':'off','GOPROXY':'off','GOSUMDB':'off','GOMODCACHE':str(p/'modules'),'GOCACHE':str(p/'go-cache'),'GOPATH':str(p/'gopath'),'GOMAXPROCS':'2','LANG':'C.UTF-8','TZ':'UTC'}
results=[]
def run(name,argv,cwd=source,localenv=None):
 print('START',name,flush=True)
 r=subprocess.run(argv,cwd=cwd,env=localenv or env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
 (q/(name+'.txt')).write_bytes(r.stdout);results.append({'name':name,'argv':argv,'exit':r.returncode,'bytes':len(r.stdout),'sha256':hashlib.sha256(r.stdout).hexdigest()});(q/'final-checks.json').write_text(json.dumps(results,indent=2)+'\n');print('DONE',name,r.returncode,flush=True)
 if r.returncode:print(r.stdout.decode()[-1500:],flush=True);raise SystemExit(r.returncode)
run('comments', [go,'run','-modfile',modfile,'-mod=readonly','./scripts/comment-overlap','-max-findings','0','internal/nativeexact/entry.go','internal/nativeexact/entry_test.go'])
repro=dict(env,GOCACHE=str(q/'fresh-rebuild-cache'))
run('second-offline-build',[go,'build','-modfile',modfile,'-mod=readonly','-trimpath','-buildvcs=false','-o',str(p/'bin/glab-reproduced-pass1'),'./cmd/glab'],localenv=repro)
assert (p/'bin/glab-reproduced-pass1').read_bytes()==(p/'bin/glab-candidate-pass1').read_bytes()
fixture=q/'xdg-base-fixture';fixture.mkdir(exist_ok=True)
main=fixture/'main.go';main.write_text('''package main
import("encoding/json";"os";"github.com/adrg/xdg")
func main(){before:=xdg.ConfigHome;if len(os.Args)>2&&os.Args[2]=="reload"{xdg.Reload()};json.NewEncoder(os.Stdout).Encode(map[string]string{"before":before,"after":xdg.ConfigHome,"documents":xdg.UserDirs.Documents})}
''')
run('xdg-helper-build',[go,'build','-modfile',modfile,'-mod=readonly','-trimpath','-buildvcs=false','-o',str(fixture/'fixture'),str(main)])
xdg=fixture/'xdg';xdg.mkdir(exist_ok=True);documents=str(fixture/'public-synthetic-documents');(xdg/'user-dirs.dirs').write_text('XDG_DOCUMENTS_DIR="'+documents+'"\n')
child={'PATH':'/usr/bin:/bin','HOME':str(fixture/'home'),'XDG_CONFIG_HOME':str(xdg),'LANG':'C.UTF-8'}
cases=[]
for args,expected in [(['normal'],{'before':str(xdg),'after':str(xdg),'documents':documents}),(['kandev-exact-read'],{'before':'','after':'','documents':''}),(['kandev-exact-read','reload'],{'before':'','after':str(xdg),'documents':''}),(['kandev-exact-read-bad'],{'before':str(xdg),'after':str(xdg),'documents':documents}),(['normal','kandev-exact-read'],{'before':str(xdg),'after':str(xdg),'documents':documents})]:
 r=subprocess.run([str(fixture/'fixture'),*args],env=child,cwd=fixture,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=5);passed=r.returncode==0 and json.loads(r.stdout)==expected;assert passed,args;cases.append({'argv':args,'exit':r.returncode,'passed':passed,'stdout_sha256':hashlib.sha256(r.stdout).hexdigest(),'scope':'XDG dependency initialization fixture, not native authenticated LOCAL/READ'})
(q/'xdg-base-cases.json').write_text(json.dumps(cases,indent=2)+'\n')
run('original-module-postverify',[go,'mod','verify'])
run('build-info',[go,'version','-m',str(p/'bin/glab-candidate-pass1')])
legacy=dict(env,GOCACHE='/tmp/kandev-exactread-87746-gocache')
run('prior-native-functions',['/usr/bin/python3','docs/provider-exact-read-87746b5f/pass2/run-native-resolver-fixture.py',str(p/'baseline-source/internal/api/client.go')],cwd=Path('/home/ayattara/Code/kandev'),localenv=dict(legacy,PATH='/usr/local/go/bin:/usr/bin:/bin'))
run('prior-transport-edge',['/usr/bin/python3','docs/provider-exact-read-87746b5f/pass1/run-candidate-edge-tests.py'],cwd=Path('/home/ayattara/Code/kandev'),localenv=dict(legacy,PATH='/usr/local/go/bin:/usr/bin:/bin'))
print('all final source checks passed; same-machine second binary identical',flush=True)
