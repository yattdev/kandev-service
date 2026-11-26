"""Finite exec-based source-copy parent; no Python work after threaded fork.

Popen uses a fixed executable/helper, no preexec_fn and three explicit pass_fds.
The original peer verifier remains in this parent and is never delegated.
"""
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import time

WORKER = "/usr/local/bin/kandev-test-worker.py"
HELPER_SHA256 = "fb3284769653e19345758c5f6848dc0ae6fe3db884823846c0a6f4d69b8d9770"


class Unsettled(RuntimeError):
    pass


class SourceCopy:
    def __init__(self, worker, root, archive, selection, clock=time.monotonic_ns):
        self.worker, self.root, self.archive, self.selection, self.clock = worker, root, archive, selection, clock
        self.pid, self.pidfd, self.pipe, self.process = None, None, None, None
        self.lifetime, self.reaped, self.cancelled_at = None, False, None

    def start(self, guard):
        helper = Path(__file__).with_name("seal_exec.py")
        adapter = helper.with_name("adapter.py")
        if self.worker["__file__"] != WORKER or self.worker["native_file_hash"](helper) != HELPER_SHA256:
            raise Unsettled("copy_helper_custody")
        payload = {"worker": WORKER, "worker_sha256": self.worker["native_file_hash"](WORKER),
                   "adapter_sha256": self.worker["native_file_hash"](adapter),
                   "root": str(self.root), "archive": str(self.archive), "selection": self.selection,
                   "apk_member": self.worker["android_apk_member"],
                   "deadline_ns": self.worker["android_prepare_deadline_ns"]}
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        if len(raw) > 131072 or not self.clock() < payload["deadline_ns"] <= self.clock() + 90 * 10**9:
            raise Unsettled("copy_config")
        descriptors = set()
        try:
            def pipe():
                pair = os.pipe2(os.O_CLOEXEC)
                descriptors.update(pair)
                return pair
            config_r, config_w = pipe()
            output_r, output_w = pipe()
            lifetime_r, lifetime_w = pipe()
            guard()
            self.process = subprocess.Popen(["/usr/bin/python3", "-I", "-B", str(helper), str(config_r), str(output_w), str(lifetime_r)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True, pass_fds=(config_r, output_w, lifetime_r), start_new_session=True,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
            self.pid = self.process.pid
            self.pipe, self.lifetime = output_r, lifetime_w
            descriptors.difference_update((output_r, lifetime_w))
            self.pidfd = os.pidfd_open(self.pid)
            for fd in (config_r, output_w, lifetime_r):
                os.close(fd)
                descriptors.remove(fd)
            os.set_blocking(output_r, False)
            os.set_blocking(config_w, False)
            poll = select.poll()
            poll.register(config_w, select.POLLOUT | select.POLLERR | select.POLLHUP)
            view = memoryview(raw)
            while view:
                guard()
                if poll.poll(50):
                    try:
                        count = os.write(config_w, view[:65536])
                    except BlockingIOError:
                        continue
                    if count <= 0:
                        raise Unsettled("copy_config_pipe")
                    view = view[count:]
            guard()
        finally:
            for fd in descriptors:
                os.close(fd)

    def stopped(self):
        if self.pid is None or self.reaped:
            return True
        result = self.process.poll()
        if result is not None:
            self.reaped, self.status = True, result
        return self.reaped

    def abort(self):
        self.cancelled_at = self.clock()
        if self.lifetime is not None:
            os.close(self.lifetime)
            self.lifetime = None
        if not self.stopped():
            try:
                if self.pidfd is not None and hasattr(signal, "pidfd_send_signal"):
                    signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)
                else:
                    self.process.kill()
            except ProcessLookupError:
                pass
            end = self.clock() + 5 * 10**9
            poll = select.poll()
            if self.pidfd is not None:
                poll.register(self.pidfd, select.POLLIN)
            while not self.stopped() and self.clock() < end:
                poll.poll(10)
        return self.stopped()

    def run(self, guard):
        raw = bytearray()
        try:
            guard()
            self.start(guard)
            eof = False
            poll = select.poll()
            poll.register(self.pipe, select.POLLIN | select.POLLHUP | select.POLLERR)
            while not (self.stopped() and eof):
                guard()
                if poll.poll(50):
                    data = os.read(self.pipe, 65536)
                    raw.extend(data)
                    if not data:
                        eof = True
                    if len(raw) > 256 * 1024**2 + 65536 or (b"\n" not in raw and len(raw) > 65536):
                        raise Unsettled("source_receipt_limit")
            guard()
            if self.status != 0:
                raise Unsettled("source_copy_failed")
            head, separator, body = raw.partition(b"\n")
            if not separator or len(head) > 65536:
                raise Unsettled("source_receipt_framing")
            receipt = self.worker["decode"](bytes(head))
            if (type(receipt) is not dict or set(receipt) != {"custody", "apk_bytes"}
                    or type(receipt["apk_bytes"]) is not int
                    or not 0 < receipt["apk_bytes"] == len(body) <= 256 * 1024**2):
                raise Unsettled("source_receipt_framing")
            return {"custody": receipt["custody"], "apk": bytes(body)}
        except BaseException:
            self.abort()
            raise
        finally:
            for name in ("pipe", "lifetime"):
                fd = getattr(self, name)
                if fd is not None:
                    os.close(fd)
                    setattr(self, name, None)
            if self.reaped and self.pidfd is not None:
                os.close(self.pidfd)
                self.pidfd = None


if __name__ == "__main__":
    raise SystemExit("SOURCE_ONLY: no caller or collection interface")
