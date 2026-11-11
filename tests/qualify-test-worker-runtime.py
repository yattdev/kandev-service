#!/usr/bin/env python3
"""Operator-only live qualification with synthetic identities and public files.

Usage: python3 -B tests/qualify-test-worker-runtime.py <reviewed-runner-directory>
Requires host Docker and /dev/kvm. Never reads native task metadata or source.
"""
import concurrent.futures, hashlib, importlib.util, json, sys, time, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('runtime_worker',ROOT/'scripts/kandev-test-worker.py'); w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
def owner():
 result={k:str(uuid.uuid4()) for k in ('task_id','workspace_id','session_id','incarnation','environment_id','execution_id')};result['ownership_generation']=1;return result
base=Path('/tmp')/('kandev-worker-runtime-'+uuid.uuid4().hex);base.mkdir(mode=0o700)
runner_directory=Path(sys.argv[1])
image=(runner_directory/'image-id').read_text().strip()
manifest_sha256=hashlib.sha256((runner_directory/'manifest.json').read_bytes()).hexdigest()
policy={'runner_image':image,'max_workers':2,'timeout_seconds':120,'retention_seconds':60,'artifact_fetch_enabled':False,'runner_manifest_sha256':manifest_sha256}
source=base/'public-source';source.mkdir();(source/'untracked.txt').write_text('Public synthetic candidate; no private source.\n')
foreign=base/'outside-host-marker';foreign.write_text('Host-only synthetic marker.\n')
runner=w.Runner(base/'ledger',policy)
checks=[]
def run_job(n):
 principal=owner()
 command=['sh','-ceu','test ! -e "$1"; test ! -e /sys/class/net/eth0; test -z "$(ip route show default)"; test -e /sys/class/net/lo; docker info --format "{{.ServerVersion}}"; sleep 3; echo synthetic-worker-complete','sh',str(foreign)]
 return runner.run(principal,source,'/data/tasks/runtime-qa',command,lambda:None,guest_root='/data/tasks/runtime-qa')
start=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 futures=[pool.submit(run_job,n) for n in range(2)]
 results=[f.result() for f in futures]
assert all(r['returncode']==0 and r['worker_receipt']['cleanup_verified'] and r['worker_receipt']['candidate_unchanged'] for r in results),results
checks.append({'case':'concurrent-isolated-lifecycle','count':2,'exit':0,'elapsed':round(time.monotonic()-start,3),'results':results})
# Revoke a synthetic lease after actual worker entry has started.
started=time.monotonic()
def valid():
 if time.monotonic()-started>4:raise w.WorkerError('synthetic revocation')
try:
 runner.run(owner(),source,'/data/tasks/runtime-qa',['sleep','90'],valid,guest_root='/data/tasks/runtime-qa')
 raise AssertionError('revocation was ignored')
except w.WorkerError as error:
 assert str(error)=='synthetic revocation',str(error)
assert any(j['state']=='UNKNOWN' and j['cleaned'] for j in runner.ledger.jobs())
checks.append({'case':'revocation-unknown-no-replay','exit':0,'elapsed':round(time.monotonic()-started,3)})
# Recovery of an actual reserved, labelled private container/volume. No command replay.
job=runner.reserve(owner());volume=runner.new_volume(job,'work');runner.initialize(job,'work',volume)
helper=runner.create(job,'recovery-fixture',['--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','1000:1000','--log-driver','none','--memory','67108864','--memory-swap','67108864','--cpus','1','--pids-limit','16','--entrypoint','/bin/sleep',image,'90'])
runner.docker.command(['container','start',helper]); runner.save(job,'RUNNING')
w.Runner(base/'ledger',policy).recover()
recovered=next(j for j in runner.ledger.jobs() if j['id']==job['id']);assert recovered['state']=='UNKNOWN' and recovered['cleaned']
assert all(not runner.docker.command([kind,'ls','-q','--filter','label=com.kandev.test-worker.instance='+runner.ledger.instance]).strip() for kind in ('container','volume'))
checks.append({'case':'restart-recovery-exact-resource-cleanup','exit':0,'state':'UNKNOWN','replayed':False,'cleanup_verified':True})
receipt={'version':1,'base':str(base),'source_sha256':hashlib.sha256((ROOT/'scripts/kandev-test-worker.py').read_bytes()).hexdigest(),'runner_image':image,'synthetic_only':True,'native_caller_qualified':False,'checks':checks}
(base/'qualification.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(json.dumps(receipt,sort_keys=True),flush=True)
