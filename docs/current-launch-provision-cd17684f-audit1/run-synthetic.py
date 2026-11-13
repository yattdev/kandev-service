"""Owned synthetic fixtures only; deliberately block live effects."""
import contextlib
import datetime
import hashlib
import io
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import threading
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
attempts = []
def forbidden(*args, **kwargs):
    attempts.append(True)
    raise AssertionError('live effect prohibited in synthetic qualification')

suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'), pattern='test_current_launch_provision.py')
log = io.StringIO()
with contextlib.ExitStack() as stack:
    for target in ('subprocess.Popen', 'subprocess.run', 'socket.socket', 'sqlite3.connect', 'threading.Thread.start'):
        stack.enter_context(mock.patch(target, side_effect=forbidden))
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
HERE.joinpath('tests.log').write_text(log.getvalue())
receipt = {
    'recorded_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'suite': 'test_current_launch_provision.py', 'tests': result.testsRun,
    'failures': len(result.failures), 'errors': len(result.errors), 'skips': len(result.skipped),
    'success': result.wasSuccessful(), 'forbidden_live_effect_attempts': len(attempts),
    'fixture_roots_removed': result.testsRun if result.wasSuccessful() else 'UNKNOWN',
    'cleanup_verification': 'Every test tearDown asserts its own TemporaryDirectory no longer exists',
    'timers': 'FakeTimer only; real Thread.start blocked',
    'scope': 'Own synthetic peer pipes/root fixtures; canonical source loaded with internal helpers mocked. No actual task/registrar/database/SSH/network/process query.',
    'source_pins': {str(f.relative_to(ROOT)): {'bytes': len(f.read_bytes()), 'sha256': hashlib.sha256(f.read_bytes()).hexdigest()}
                    for f in (ROOT/'scripts/kandev-current-launch.py', ROOT/'tests/test_current_launch_provision.py', HERE/'operations-candidate.py.txt')}
}
HERE.joinpath('test-receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
print(json.dumps(receipt, sort_keys=True))
raise SystemExit(0 if result.wasSuccessful() and not attempts else 1)
