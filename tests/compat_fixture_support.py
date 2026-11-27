"""Own authored-child fixture supervisor. Never a runtime/SDK/admission API."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import itertools

EVENTS = []
JOURNAL_ERRORS = []
OWNERS = []
HANDLES = itertools.count(1)
_JOURNAL = os.environ.get("N473_FIXTURE_JOURNAL_FD")


def event(value):
    value = dict(value, monotonic_ns=time.monotonic_ns())
    EVENTS.append(value)
    if _JOURNAL is not None:
        try:
            raw = (json.dumps(value, sort_keys=True) + "\n").encode()
            view = memoryview(raw)
            while view:
                written = os.write(int(_JOURNAL), view)
                if written <= 0:
                    raise RuntimeError("fixture_journal_write")
                view = view[written:]
        except BaseException as exc:
            JOURNAL_ERRORS.append(type(exc).__name__)
            return False
    return True


class Fixtures:
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.children, self.callbacks = [], []
        self.closed = False
        self.handles = {}
        OWNERS.append(self)

    def register(self, callback):
        self.callbacks.append(callback)

    def _spawn(self, argv, kind, capture):
        self.pipeline["require_pidfd_capability"]()
        child = subprocess.Popen(argv, stdin=subprocess.PIPE if kind == "waiting-stdin" else subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.PIPE if capture else subprocess.DEVNULL,
            close_fds=True, start_new_session=True)
        # First operation after allocation registers the ORIGINAL own Popen.
        self.children.append(child)
        self.handles[child] = "fixture-" + str(next(HANDLES))
        try:
            pgid = os.getpgid(child.pid)
            event({"event": "created", "pid": child.pid, "pgid": pgid,
                   "kind": kind, "handle": self.handles[child], "argv": list(argv), "start_new_session": True,
                   "argv_kind": kind, "executable": sys.executable})
        except BaseException:
            self.close()
            raise
        return child

    def spawn_waiter(self):
        return self._spawn([sys.executable, "-I", "-B", "-c",
                            "import sys; sys.stdin.buffer.read(1)"], "waiting-stdin", False)

    def run_refusal_cli(self, module):
        if module not in ("contract.py", "accounting.py", "pipeline.py", "candidate.py"):
            raise ValueError("fixture_cli_module")
        path = Path(__file__).resolve().parents[1] / "candidates/android-compat-n471" / module
        child = self._spawn([sys.executable, "-I", "-B", str(path)], "refusal-cli:" + module, True)
        try:
            out, err = child.communicate(timeout=3)
            event({"event": "wait", "pid": child.pid, "handle": self.handles[child], "returncode": child.returncode,
                   "observed_via": "original_Popen.communicate"})
            return child.returncode, out, err
        except BaseException:
            self.close()
            raise

    def producer(self, child):
        return self.pipeline["Producer"](child, self.register)

    def archive(self, directory, digest):
        return self.pipeline["SealedArchive"](directory, digest, self.register)

    def close(self):
        if self.closed:
            return
        errors = []
        # Child wait is independent of pidfd initialization/FD-close failures.
        for child in self.children:
            try:
                if child.stdin is not None and not child.stdin.closed:
                    try:
                        child.stdin.close()  # Own waiter exits on EOF.
                    except BaseException as exc:
                        errors.append("stdin:" + type(exc).__name__)
                try:
                    code = child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    child.terminate()  # Only original unreaped own Popen.
                    try:
                        code = child.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        code = child.wait(timeout=1)
                event({"event": "wait", "pid": child.pid, "handle": self.handles[child], "returncode": code,
                       "observed_via": "original_Popen.wait", "custody_grant": False})
            except BaseException as exc:
                errors.append("wait:" + type(exc).__name__)
                event({"event": "wait_unsettled", "pid": child.pid, "handle": self.handles.get(child), "error": type(exc).__name__})
            finally:
                for name in ("stdin", "stdout", "stderr"):
                    stream = getattr(child, name, None)
                    if stream is not None and not stream.closed:
                        try:
                            stream.close()
                        except BaseException as exc:
                            errors.append(name + ":" + type(exc).__name__)
        for callback in reversed(self.callbacks):
            try:
                callback()
            except BaseException as exc:
                errors.append("resource:" + type(exc).__name__)
        self.closed = True
        event({"event": "fixture_cleanup", "children": [c.pid for c in self.children],
               "errors": errors, "settled": not errors})
        if errors:
            raise RuntimeError("fixture_cleanup_unsettled:" + repr(errors))


def settle_all():
    errors = []
    for owner in OWNERS:
        try:
            owner.close()
        except BaseException as exc:
            errors.append(type(exc).__name__)
    return errors + ["journal:" + e for e in JOURNAL_ERRORS]
