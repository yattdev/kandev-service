import subprocess,pathlib,json,hashlib,time
p=pathlib.Path('/tmp/kandev-8aedd7c7-pass2');h=p/'test-home';h.mkdir(exist_ok=True)
cwd='/home/ayattara/Code/kandev-source/.support-worktrees/terminal-reconcile-c120266e/apps/backend'
env={'PATH':'/usr/local/go/bin:/usr/bin:/bin','HOME':str(h),'XDG_CONFIG_HOME':str(h/'xdg'),'GOENV':'off','GOTOOLCHAIN':'local','GOWORK':'off','GOPROXY':'off','GOSUMDB':'off','GOCACHE':'/tmp/kandev-c120266e-gocache','GOMODCACHE':'/home/ayattara/go/pkg/mod','GOMAXPROCS':'2','LANG':'C.UTF-8'}
test=['/usr/local/go/bin/go','test','-trimpath','-race','-count=1','-json']
checks=[('admission-final',test+['-run','^(TestMaintenanceFence|TestTerminalMaintenance|TestCreateTurn|TestAgentDeliverySubmissionTransitions)','./internal/task/repository/sqlite']),('core-final',test+['./internal/orchestrator/terminalmaintenance']),('queue-final',test+['-run','^(TestQueueMaintenance|TestExactHeadTransaction|TestManagedInput|TestSQLiteQueueDispatchClaimMigratesLegacyAttemptID|TestSQLiteTransferSessionMovesOrdinaryDispatchClaim)','./internal/orchestrator/messagequeue']),('background-final',test+['-run','^(TestLegacyBackground|TestCodexBackgroundPaginationAndPartialFailure|TestCodexBackgroundSnapshotGeneration)','./internal/agentctl/server/adapter/transport/codexappserver']),('probe-final',test+['-run','^(TestOrphanScan_EnvironmentReadError_NeverUnknown|TestOrphanScan_NoEnvironmentCapability_DescendantOnlyResult|TestProbeWithReader_AllDescendantsPreTurn_Settled|TestProbeWithReader_RootAbsentYieldsUnknown)$','./internal/agentctl/server/process/probe']),('conformance-final',test+['./internal/persistence/storeconformance']),('vet-final',['/usr/local/go/bin/go','vet','./internal/orchestrator/terminalmaintenance','./internal/task/repository/sqlite','./internal/orchestrator/messagequeue','./internal/agentctl/server/adapter/transport/codexappserver','./internal/persistence/requiredstores']),('sqlguard-final',['/usr/local/go/bin/go','run','./cmd/sqlguard','./internal'])]
results=[]
for name,argv in checks:
 print('START',name,flush=True);start=time.monotonic()
 r=subprocess.run(argv,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
 (p/(name+'.txt')).write_bytes(r.stdout)
 results.append({'name':name,'argv':argv,'exit':r.returncode,'seconds':round(time.monotonic()-start,3),'log_sha256':hashlib.sha256(r.stdout).hexdigest(),'log_bytes':len(r.stdout)})
 (p/'final-checks.json').write_text(json.dumps(results,indent=2)+'\n')
 print('DONE',name,'exit',r.returncode,'bytes',len(r.stdout),flush=True)
 if r.returncode:
  print(r.stdout.decode()[-2500:],flush=True);break
