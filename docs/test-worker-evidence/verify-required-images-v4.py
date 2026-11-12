import json,subprocess
from pathlib import Path
code=r'''import base64,hashlib,json,pathlib,subprocess
p=pathlib.Path('/tmp/anonymous.json');p.write_text('{"auths":{}}')
refs=['docker.io/library/mysql@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d','docker.io/testcontainers/ryuk@sha256:dd3f023a6ed7015b3f95a49ccd65a2daf0c56e681422c12952b19a810dfa6298']
def read(ref,config=False):
 flags=['--raw','--config'] if config else ['--raw']
 r=subprocess.run(['/usr/bin/skopeo','inspect',*flags,'--no-creds','--authfile',str(p),'docker://'+ref],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
 if r.returncode or len(r.stdout)>1048576:raise SystemExit('immutable public metadata verification failed')
 return r.stdout
out=[]
for ref in refs:
 raw=read(ref);digest='sha256:'+hashlib.sha256(raw).hexdigest()
 if digest!=ref.split('@')[1]:raise SystemExit('immutable index digest mismatch')
 index=json.loads(raw);matches=[m for m in index['manifests'] if m.get('platform',{}).get('os')=='linux' and m.get('platform',{}).get('architecture')=='amd64']
 if len(matches)!=1:raise SystemExit('ambiguous platform')
 child=matches[0]['digest'];repository=ref.split('@')[0];childraw=read(repository+'@'+child)
 if 'sha256:'+hashlib.sha256(childraw).hexdigest()!=child:raise SystemExit('platform digest mismatch')
 manifest=json.loads(childraw);configraw=read(repository+'@'+child,True);config=json.loads(configraw)
 if 'sha256:'+hashlib.sha256(configraw).hexdigest()!=manifest['config']['digest']:raise SystemExit('config digest mismatch')
 if config.get('os')!='linux' or config.get('architecture')!='amd64':raise SystemExit('config platform mismatch')
 out.append({'raw_index_b64':base64.b64encode(raw).decode(),'raw_manifest_b64':base64.b64encode(childraw).decode(),'raw_config_b64':base64.b64encode(configraw).decode(),'reference':ref,'index_digest':digest,'platform_digest':child,'config_digest':manifest['config']['digest'],'config_digest_verified':True,'os':config['os'],'architecture':config['architecture'],'layers':len(manifest['layers']),'declared_compressed_bytes':sum(m['size'] for m in manifest['layers'])})
print(json.dumps(out,sort_keys=True))'''
args=['docker','run','--rm','--network','bridge','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','1000:1000','--memory','268435456','--pids-limit','32','--cpus','1','--log-driver','none','--tmpfs','/tmp:rw,nosuid,nodev,size=33554432','--entrypoint','/usr/bin/python3','sha256:9fd22b5b94371c2f7ea0346bf4ce51e4c1b5d8581b98e3e963d889190e5039ba','-I','-c',code]
r=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
if r.returncode:print(json.dumps({'exit':r.returncode,'diagnostic':r.stderr.decode()}));raise SystemExit(r.returncode)
data=json.loads(r.stdout)
Path('/tmp/kandev-required-image-raw-packet.json').write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
summary=[{k:v for k,v in entry.items() if not k.startswith('raw_')} for entry in data]
Path('/tmp/kandev-required-image-provenance.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print(json.dumps(summary,sort_keys=True))
