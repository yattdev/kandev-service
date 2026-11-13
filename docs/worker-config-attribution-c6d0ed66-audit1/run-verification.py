"""Public/static checks and synthetic bytes only; no owner/runtime operations."""
import ast
import contextlib
import datetime
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
source=json.loads((HERE/'public-sources.json').read_text())
for name,pin in source.items():
    raw=(HERE/name).read_bytes()
    assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
worker=ROOT/'scripts/kandev-test-worker.py';guest=ROOT/'scripts/kandev-test-worker-guest.py'
tree=ast.parse(worker.read_bytes())
run=next(m for c in tree.body if isinstance(c,ast.ClassDef) and c.name=='Runner'
           for m in c.body if isinstance(m,ast.FunctionDef) and m.name=='run')
header=next(n.value for n in ast.walk(run) if isinstance(n,ast.Assign)
            and any(isinstance(t,ast.Name) and t.id=='header' for t in n.targets))
assert isinstance(header,ast.Dict)
keys={n.value for n in header.keys}
assert keys=={'version','argv','root','cwd','source_bytes','source_sha256','timeout_seconds'}
guest_tree=ast.parse(guest.read_bytes())
command=next(n for n in guest_tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_command')
process=next(n for n in ast.walk(command) if isinstance(n,ast.Call)
             and isinstance(n.func,ast.Attribute) and n.func.attr=='Popen')
assert isinstance(process.args[0],ast.Name) and process.args[0].id=='argv'
assert {n.arg for n in process.keywords}>={'cwd','env'}
legacy=ROOT/'scripts/kandev-worker-job-evidence.py'
assert len(legacy.read_bytes())==12716
assert hashlib.sha256(legacy.read_bytes()).hexdigest()=='a99cb2f670afaba54d744c21af9db558863fb235e79bcb5bdee6fb8cb4d09e31'
attempts=[]
def denied(*args,**kwargs):
    attempts.append(True)
    raise AssertionError('live operation forbidden in owned synthetic verification')
log=io.StringIO()
with contextlib.ExitStack() as stack:
    for name in ('subprocess.Popen','subprocess.run','socket.socket','sqlite3.connect','threading.Thread.start','os.system'):
        stack.enter_context(mock.patch(name,side_effect=denied))
    suite=unittest.defaultTestLoader.discover(str(HERE),pattern='test_banner_parser.py')
    result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
(HERE/'tests.log').write_text(log.getvalue())
pins={str(p.relative_to(ROOT)):{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
      for p in (worker,guest,legacy,HERE/'banner-parser-candidate.py.txt',HERE/'test_banner_parser.py')}
receipt={'recorded_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'synthetic_tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skips':len(result.skipped),
 'forbidden_live_attempts':len(attempts),'fixtures':'owned in-memory synthetic bytes only; no temporary roots/resources created',
 'public_primary_sources_pinned':len(source),'header_environment_field_present':False,'guest_argv_forwarding_static_check':True,
 'accepted_V2_source_unchanged':True,'historical_runtime_causality_proven':False,'canonical_pins':pins,
 'application_worker_or_Maven_execution':0,'private_owner_files_read':False,'old_test_suites_repeated':False}
(HERE/'verification.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
print(json.dumps(receipt,sort_keys=True))
raise SystemExit(0 if result.wasSuccessful() and not attempts else 1)
