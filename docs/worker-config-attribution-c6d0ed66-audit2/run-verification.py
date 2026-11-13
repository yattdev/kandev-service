"""Only new summary-wrapper regressions in owned temporary roots."""
import builtins
import contextlib
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
paths=[];attempts=[]
real_temp=tempfile.TemporaryDirectory
real_builtin_open=builtins.open
real_io_open=io.open

def owned_temp(*args,**kwargs):
    result=real_temp(*args,**kwargs);paths.append(Path(result.name));return result

def forbidden(*args,**kwargs):
    attempts.append('forbidden live operation')
    raise AssertionError('live operation forbidden in synthetic qualification')

def guarded_open(real):
    def checked(file,*args,**kwargs):
        if isinstance(file,(str,bytes,os.PathLike)):
            path=os.fsdecode(file)
            if path.startswith(('/data/tasks/','/proc/')):
                attempts.append('forbidden private/runtime read')
                raise AssertionError('private/runtime path forbidden')
        return real(file,*args,**kwargs)
    return checked

log=io.StringIO()
with contextlib.ExitStack() as stack:
    for name in ('subprocess.Popen','subprocess.run','socket.socket','sqlite3.connect','threading.Thread.start','os.system'):
        stack.enter_context(mock.patch(name,side_effect=forbidden))
    stack.enter_context(mock.patch('tempfile.TemporaryDirectory',side_effect=owned_temp))
    stack.enter_context(mock.patch('builtins.open',side_effect=guarded_open(real_builtin_open)))
    stack.enter_context(mock.patch('io.open',side_effect=guarded_open(real_io_open)))
    suite=unittest.defaultTestLoader.discover(str(HERE),pattern='test_existing_summary.py')
    result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
assert not any(p.exists() for p in paths)
legacy=ROOT/'scripts/kandev-worker-job-evidence.py';raw=legacy.read_bytes()
assert len(raw)==12716 and hashlib.sha256(raw).hexdigest()=='a99cb2f670afaba54d744c21af9db558863fb235e79bcb5bdee6fb8cb4d09e31'
(HERE/'tests.log').write_text(log.getvalue())
receipt={'recorded_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'tests':result.testsRun,
 'failures':len(result.failures),'errors':len(result.errors),'skips':len(result.skipped),
 'forbidden_live_or_private_read_attempts':len(attempts),'own_fixture_roots_created':len(paths),
 'own_fixture_roots_removed':len(paths),'canonical_V2_helper_unchanged':True,
 'old_15_or_40_suites_repeated':False,'actual_owner_acceptance':'NOT_RUN',
 'canonical_runtime_worker_or_service_changes':False,
 'source_pins':{p.name:{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in (HERE/'owner-existing-summary-candidate.py.txt',HERE/'test_existing_summary.py')}}
(HERE/'verification.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
print(json.dumps(receipt,sort_keys=True))
raise SystemExit(0 if result.wasSuccessful() and not attempts else 1)
