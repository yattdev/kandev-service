"""Finite trusted source-copy child; no SDK, shell, listener or registration.

The existing synchronous selected-source sealer runs in an owned child so a
blocked source filesystem cannot stall the broker's absolute preparation timer.
The child inherits no broker descriptors and receives no new caller authority.
"""
import ctypes
import json
import os
import resource
import select
import signal
import time


class Unsettled(RuntimeError):
    pass


class SourceCopy:
    def __init__(self, worker, root, archive, selection, clock=time.monotonic_ns):
        self.worker, self.root, self.archive, self.selection, self.clock = worker, root, archive, selection, clock
        self.pid, self.pidfd, self.pipe, self.reaped, self.cancelled_at = None, None, None, False, None

    def start(self):
        read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
        parent = os.getpid()
        self.pid = os.fork()
        if self.pid == 0:
            try:
                # This is a finite broker-owned child, never an agent executable.
                libc = ctypes.CDLL(None, use_errno=True)
                if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
                    os._exit(78)
                os.close(read_fd)
                soft, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
                os.closerange(0, write_fd)
                os.closerange(write_fd + 1, soft)
                result = self.worker["seal_selected_source"](self.root, self.archive, self.selection)
                apk = self.worker["android_read_apk"](self.archive)
                raw = json.dumps({"custody": result, "apk_bytes": len(apk)}, sort_keys=True,
                                 separators=(",", ":")).encode() + b"\n"
                if len(raw) > 65536:
                    os._exit(78)
                for data in (raw, apk):
                    view = memoryview(data)
                    while view:
                        count = os.write(write_fd, view[:65536])
                        if count <= 0:
                            os._exit(78)
                        view = view[count:]
                os._exit(0)
            except BaseException:
                os._exit(78)
        os.close(write_fd)
        self.pipe = read_fd
        self.pidfd = os.pidfd_open(self.pid)
        os.set_blocking(read_fd, False)

    def stopped(self):
        if self.pid is None or self.reaped:
            return True
        found, status = os.waitpid(self.pid, os.WNOHANG)
        if found:
            self.reaped, self.status = True, status
        return self.reaped

    def abort(self):
        self.cancelled_at = self.clock()
        if not self.stopped():
            # An unreaped direct child cannot have its PID reused. The pidfd is
            # retained until exit is verified; never reconstruct from a PID alone.
            os.kill(self.pid, signal.SIGKILL)
            end = self.clock() + 5 * 10**9
            while not self.stopped() and self.clock() < end:
                select.select([self.pidfd], [], [], 0.01)
        return self.stopped()

    def run(self, guard):
        raw = bytearray()
        try:
            guard()
            self.start()
            eof = False
            while not (self.stopped() and eof):
                guard()
                if select.select([self.pipe], [], [], 0.05)[0]:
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
            if self.pipe is not None:
                os.close(self.pipe)
                self.pipe = None
            if self.reaped and self.pidfd is not None:
                os.close(self.pidfd)
                self.pidfd = None


if __name__ == "__main__":
    raise SystemExit("SOURCE_ONLY: no caller or collection interface")
