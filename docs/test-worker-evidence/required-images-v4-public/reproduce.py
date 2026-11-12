#!/usr/bin/env python3
"""Operator-only public-fixture reproducer. Preparation is the default; --run uses Docker/KVM."""
import argparse,hashlib,importlib.util,json,shutil,stat,tempfile,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD_SHA='29e55aba79a6675e1bf869932790ba41d6e9bbf841702f2a05c00a3811630498'
CACHE_SHA='81e51ba87939e877d218fda4279c14184979ed18898438eb41f2c12ed72f59fd'
def load(name,path,expected):
 raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==expected,'control hash differs'
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--original-control',required=True,type=Path)
 p.add_argument('--public-cache',required=True,type=Path,help='Only the retained public fixture cache matching CACHE_SHA')
 p.add_argument('--extension-control',type=Path)
 p.add_argument('--extension-sha256')
 p.add_argument('--selected',action='store_true')
 p.add_argument('--run',action='store_true',help='Explicitly dispatch one new contained public worker job')
 a=p.parse_args()
 if a.selected and (not a.extension_control or not a.extension_sha256):p.error('--selected requires both extension control and its reviewed hash')
 cache=a.public_cache.resolve();assert '.m2' not in cache.parts,'global cache forbidden'
 inventory={}
 for f in sorted(cache.rglob('*')):
  i=f.lstat();assert not stat.S_ISLNK(i.st_mode),'cache symlink forbidden'
  if stat.S_ISDIR(i.st_mode):continue
  assert stat.S_ISREG(i.st_mode) and i.st_nlink==1,'cache custody differs'
  inventory[str(f.relative_to(cache))]={'bytes':i.st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 assert hashlib.sha256(json.dumps(inventory,sort_keys=True).encode()).hexdigest()==CACHE_SHA,'public cache hash differs'
 original=load('public_qa_original',a.original_control,OLD_SHA)
 extension=load('public_qa_extension',a.extension_control,a.extension_sha256) if a.selected else original
 base=Path(tempfile.mkdtemp(prefix='kandev-required-images-reproduce-'));source=base/'public-source'
 shutil.copytree(HERE/'fixture',source)
 target=source/'.kandev-test-worker/maven-repository';target.parent.mkdir();shutil.copytree(cache,target)
 policy=json.loads((HERE/'synthetic-policy.json').read_text());(base/'policy.json').write_text(json.dumps(policy,sort_keys=True))
 owner={key:str(uuid.uuid4()) for key in ('task_id','workspace_id','session_id','incarnation','environment_id','execution_id')};owner['ownership_generation']=1
 argv=['mvn','-B','--no-transfer-progress','test'];selection=None
 if a.selected:
  with (source/'omitted-large-synthetic-fixture.bin').open('xb') as f:f.truncate(1024**3+1)
  provenance={'control_sha256':a.extension_sha256,'policy_sha256':hashlib.sha256((base/'policy.json').read_bytes()).hexdigest()}
  document=extension.build_source_manifest(source,source,owner,argv,['pom.xml','src','.kandev-test-worker/maven-repository'],provenance)
  (source/'selection.json').write_text(json.dumps(document,sort_keys=True,separators=(',',':')))
  selection=extension.load_source_manifest(source,'selection.json',source,owner,argv,provenance)
 print(json.dumps({'prepared':str(base),'run_authorized_by_explicit_flag':a.run,'selected':a.selected}),flush=True)
 if not a.run:return
 runner=original.Runner(base/'ledger',policy)
 mysql='mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d'
 images=(['mysql:8.4.11',mysql] if a.selected else [mysql])+['testcontainers/ryuk:0.12.0','alpine:3.17']
 # Same original Runner object, ledger, resource methods, locks and cleanup.
 kw={'selection':selection} if a.selected else {}
 guest_root='/data/tasks/required-images-public-reproduction'
 assert guest_root.startswith('/data/tasks/') and len(Path(guest_root).parts)==4
 result=extension.Runner.run(runner,owner,source,cwd=guest_root,guest_root=guest_root,argv=argv,valid=lambda:None,images=images,prepare=lambda *args:extension.Runner.prepare(runner,*args),**kw)
 (base/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 print(result['stdout']);print(result['stderr'])
 assert result['returncode']==0 and result['worker_receipt']['cleanup_verified']
 assert 'Tests run: 3, Failures: 0, Errors: 0, Skipped: 0' in result['stdout']
 assert 'RYUK_CRASH_CLEANUP_PASS exact_container_network_volume' in result['stdout']
 if a.selected:
  receipt=result['worker_receipt'];assert receipt['whole_task_metadata_unchanged'] and receipt['selected_bytes_verified']
  assert receipt['candidate_coverage_qualified'] is False
  assert 'SELECTED_SOURCE_PASS omitted_large_absent untracked_fixture_present' in result['stdout']
 for kind in ('container','volume'):
  assert not runner.docker.command([kind,'ls','-q','--filter','label=com.kandev.test-worker.instance='+runner.ledger.instance]).strip()
 print('PASS public fixture only; native caller/product qualification remains separate')
if __name__=='__main__':main()
