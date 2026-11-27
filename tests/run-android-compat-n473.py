"""Finite supervisor for the authored stdlib suite; no SDK/runtime operation.

Run with an evidence directory and attempt label. Raw handle journal stays in a
private temp directory; public settlement retains identities, waits and argv
hashes, without source-copy/private path values. Missing pidfd => no suite child.
"""
import argparse
import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import selectors
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
P = runpy.run_path(str(ROOT / "candidates/android-compat-n471/pipeline.py"))


def main():
    args = argparse.ArgumentParser()
    args.add_argument("evidence_directory")
    args.add_argument("attempt", choices=("01", "02", "03"))
    args.add_argument("--reason", required=True)
    opt = args.parse_args()
    out = Path(opt.evidence_directory);out.mkdir(parents=True, exist_ok=True)
    prefix = "attempt-" + opt.attempt
    for suffix in ("json", "stdout.txt", "stderr.txt", "settlement.json"):
        if (out / (prefix + "." + suffix)).exists():raise SystemExit("no overwrite/retry")
    start = time.monotonic_ns();utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    receipt = {"attempt": int(opt.attempt), "reason": opt.reason, "started_utc": utc,
        "deadline_seconds": 60, "combined_output_limit": 262144,
        "interpreter": sys.version, "pidfd_open_present": callable(getattr(os,"pidfd_open",None)),
        "pidfd_send_signal_present": callable(getattr(signal,"pidfd_send_signal",None)),
        "native_execution": "UNADMITTED", "suite_child_created": False}
    journal_path = None;child = None;producer = None;observed_wait = None
    try:
        P["require_pidfd_capability"]()  # BEFORE even the suite Popen.
        private = Path(tempfile.mkdtemp(prefix="n473-own-replay-"));os.chmod(private,0o700)
        journal_path = private / "handles.jsonl"
        with contextlib.ExitStack() as cleanup:
            fd = os.open(journal_path,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600)
            cleanup.callback(os.close,fd)
            env = dict(os.environ,N473_FIXTURE_JOURNAL_FD=str(fd))
            argv = [sys.executable,"-I","-B",str(ROOT/"tests/test-android-compat-n471.py")]
            child = subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                close_fds=True,pass_fds=(fd,),start_new_session=True,env=env)
            # Original Popen is held/cleanup registered before Producer/FD work.
            def settle_suite():
                nonlocal observed_wait
                cleanup_errors=[]
                def left():return max(0,(59*10**9-(time.monotonic_ns()-start))/10**9)
                try:
                    if child.poll() is None:
                        child.terminate()  # Own original Popen, not pidfd proof.
                        try:child.wait(timeout=min(1,left()))
                        except subprocess.TimeoutExpired:
                            child.kill();child.wait(timeout=min(1,left()))
                    observed_wait = child.wait(timeout=0)
                finally:
                    for stream in (child.stdout,child.stderr):
                        if stream and not stream.closed:
                            try:stream.close()
                            except BaseException as exc:cleanup_errors.append(type(exc).__name__)
                    if cleanup_errors:
                        receipt["suite_pipe_cleanup_errors"]=cleanup_errors
                        raise RuntimeError("suite_pipe_cleanup_unsettled")
            cleanup.callback(settle_suite)
            receipt.update(suite_child_created=True,suite_pid=child.pid,suite_pgid=os.getpgid(child.pid))
            producer = P["Producer"](child,cleanup.callback)
            selector = selectors.DefaultSelector();cleanup.callback(selector.close)
            for stream,name in ((child.stdout,"stdout"),(child.stderr,"stderr")):
                os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ,name)
            termination = None;term_at = None
            while selector.get_map() or child.poll() is None:
                now = time.monotonic_ns()
                if now-start >= 50*10**9 and term_at is None:
                    termination="suite_deadline";term_at=now
                    signal.pidfd_send_signal(producer.pidfd,signal.SIGTERM)
                if term_at is not None and now-term_at >= 3*10**9 and child.poll() is None:
                    signal.pidfd_send_signal(producer.pidfd,signal.SIGKILL)
                if now-start >= 55*10**9:
                    termination=termination or "pipe_or_child_unsettled"
                    if child.poll() is None:signal.pidfd_send_signal(producer.pidfd,signal.SIGKILL)
                    break
                for key,_ in selector.select(.05):
                    data=os.read(key.fd,4096)
                    if not data:selector.unregister(key.fileobj);continue
                    left=262144-sum(len(v) for v in buffers.values())
                    if len(data)>left:
                        termination="output_limit";data=data[:max(left,0)]
                        if term_at is None:
                            term_at=now;signal.pidfd_send_signal(producer.pidfd,signal.SIGTERM)
                    buffers[key.data].extend(data)
            code=child.wait(timeout=max(0,min(1,(56*10**9-(time.monotonic_ns()-start))/10**9)))
            observed_wait=code
            receipt.update(exit_code=code,termination_reason=termination,status="INCOMPLETE_PREREQUISITE" if code==78 else "SUITE_FINISHED")
    except BaseException as exc:
        receipt.update(status="INCOMPLETE_PREREQUISITE" if child is None else "SUPERVISION_FAILED",
                       error_type=type(exc).__name__,error=str(exc),exit_code=78)
    records=[];journal_error=None
    if journal_path is not None:
        try:
            for line in journal_path.read_bytes().splitlines():records.append(json.loads(line))
        except BaseException as exc:journal_error=type(exc).__name__
    created={e["handle"]:e for e in records if e.get("event")=="created"}
    waits={e["handle"]:e for e in records if e.get("event")=="wait"}
    unknown=set(created)-set(waits)
    # Do not infer descendant settlement solely from parent return/exit0.
    settled=not unknown and journal_error is None and (child is None or observed_wait is not None)
    if child is not None and not records:settled=False
    safe_events=[]
    for e in records:
        e=dict(e)
        if "argv" in e:e["argv_sha256"]=hashlib.sha256(json.dumps(e.pop("argv"),separators=(",",":")).encode()).hexdigest()
        if "executable" in e:e["executable_name"]=Path(e.pop("executable")).name
        safe_events.append(e)
    settlement={"scope":"EXACT_NEW_AUTHORED_FIXTURES_ONLY","source_receipt_prior_root_children":"UNSETTLED_NOT_QUERIED",
        "suite_original_Popen_observed_wait":observed_wait,"created_handles":len(created),"handles_with_observed_wait":len(set(created)&set(waits)),
        "unsettled_handles":sorted(unknown),"journal_error":journal_error,"children_settlement":("NOT_ALLOCATED_PREREQUISITE_REFUSAL" if child is None else "OBSERVED_WAITS_COMPLETE" if settled else "UNSETTLED"),
        "events":safe_events,"raw_journal_sha256":hashlib.sha256(journal_path.read_bytes()).hexdigest() if journal_path and journal_path.exists() else None,
        "raw_journal_retained_privately":journal_path is not None,"pidfd_custody_replaced_by_Popen_cleanup":False,"runtime_attested":False}
    receipt["elapsed_ns"]=time.monotonic_ns()-start
    for name,data in buffers.items():
        (out/(prefix+"."+name+".txt")).write_bytes(data)
        receipt[name+"_bytes"]=len(data);receipt[name+"_sha256"]=hashlib.sha256(data).hexdigest()
    (out/(prefix+".settlement.json")).write_text(json.dumps(settlement,indent=2,sort_keys=True)+"\n")
    receipt["settlement_sha256"]=hashlib.sha256((out/(prefix+".settlement.json")).read_bytes()).hexdigest()
    (out/(prefix+".json")).write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:receipt[k] for k in ("status","exit_code","elapsed_ns","stdout_bytes","stderr_bytes")},sort_keys=True))
    print("new_fixture_settlement="+settlement["children_settlement"])
    return 0 if receipt.get("exit_code")==0 and settled and not receipt.get("termination_reason") else 1


if __name__=="__main__":raise SystemExit(main())
