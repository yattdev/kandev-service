import subprocess,json,hashlib
from pathlib import Path
p=Path('/tmp/kandev-70dc3e3d');q=p/'pass2';h=q/'test-home';h.mkdir(exist_ok=True)
source=Path('/home/ayattara/Code/kandev-source/.support-worktrees/glab-exact-read-70dc3e3d')
go=str(p/'sdk/go/bin/go');modfile=str(p/'pass1/native-build-input-v2/candidate.mod')
env={'PATH':'/usr/bin:/bin','HOME':str(h),'XDG_CONFIG_HOME':str(h/'xdg'),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0','GOENV':'off','GOTOOLCHAIN':'local','GOWORK':'off','GOPROXY':'off','GOSUMDB':'off','GOMODCACHE':str(p/'modules'),'GOCACHE':str(p/'go-cache'),'GOPATH':str(p/'gopath'),'GOMAXPROCS':'2','LANG':'C.UTF-8','TZ':'UTC'}
checks=[('original-modules',[go,'mod','verify']),('native-race',[go,'test','-modfile',modfile,'-mod=readonly','-trimpath','-race','-count=1','-json','-run','^(TestExact|TestAuthentication|TestNewClientFromConfig|TestParseConfig|TestLocalConfig|TestBinding|TestExclusive|TestIssuer|TestConditional|TestUnambiguous)','./internal/api','./internal/config','./internal/nativeexact','./internal/jsonstrict']),('xdg-normal-race',[go,'test','-modfile',modfile,'-mod=readonly','-trimpath','-race','-count=1','-json','github.com/adrg/xdg/...']),('native-build',[go,'build','-modfile',modfile,'-mod=readonly','-trimpath','-buildvcs=false','-o',str(p/'bin/glab-reproduced-pass2'),'./cmd/glab']),('native-vet',[go,'vet','-modfile',modfile,'-mod=readonly','./internal/api','./internal/config','./internal/nativeexact','./internal/jsonstrict','./cmd/glab'])]
results=[]
for name,argv in checks:
 print('START',name,flush=True)
 r=subprocess.run(argv,cwd=source,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
 (q/(name+'.txt')).write_bytes(r.stdout)
 results.append({'name':name,'argv':argv,'exit':r.returncode,'bytes':len(r.stdout),'sha256':hashlib.sha256(r.stdout).hexdigest()});(q/'checks.json').write_text(json.dumps(results,indent=2)+'\n')
 print('DONE',name,r.returncode,flush=True)
 if r.returncode:print(r.stdout.decode()[-2200:],flush=True);break
