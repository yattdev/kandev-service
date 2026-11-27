"""Bounded v2 serialized copy/transport mechanics; no CLI or native binding."""
import hashlib
import errno
import json
import os
from pathlib import Path
import runpy
import select
import signal
import stat
import subprocess
import tarfile
import time

C = runpy.run_path(str(Path(__file__).with_name("contract.py")))
LEGACY = runpy.run_path(str(Path(__file__).parents[1] / "android-n452/seal_exec.py"))
require, MAX_APK = C["require"], C["MAX_APK"]


def selection_limit(selection, owner, digest, member):
    C["pin"](digest)
    require(type(selection) is dict and type(selection.get("document")) is dict, "selection_schema")
    d = selection["document"]
    require(d.get("owner") == owner and type(d.get("version")) is int and d["version"] == 2, "selection_owner")
    require(type(d.get("files")) is list and len(d["files"]) == 1, "exact_one_apk")
    e = d["files"][0]
    require(type(e) is dict and type(member) is str and 0 < len(member) <= 1024
            and e.get("path") == member and e.get("sha256") == digest, "apk_binding")
    require(type(e.get("bytes")) is int and 0 < e["bytes"] <= MAX_APK, "apk_32MiB")


def encode_copy(selection, owner, digest, member):
    selection_limit(selection, owner, digest, member)
    raw = C["canonical"]({"version": 2, "action": C["ACTION"], "owner": owner,
        "selection": selection, "apk_sha256": digest, "member": member})
    require(len(raw) <= C["MAX_RECORD"], "copy_record_size")
    return raw


def decode_copy(raw, owner, digest):
    record = C["decode"](raw)
    require(type(record) is dict and set(record) == {
        "version", "action", "owner", "selection", "apk_sha256", "member"}, "copy_schema")
    require(type(record["version"]) is int and record["version"] == 2
            and record["action"] == C["ACTION"] and record["owner"] == owner
            and record["apk_sha256"] == digest, "copy_binding")
    selection_limit(record["selection"], owner, digest, record["member"])
    return record


def read_apk(archive, member, digest):
    value = None
    with tarfile.open(archive, "r:") as bundle:
        for n, entry in enumerate(bundle):
            require(n < 100 and not entry.issym() and not entry.islnk(), "archive_scope")
            if entry.isdir():
                continue
            require(entry.isreg() and entry.name == member and value is None
                    and 0 < entry.size <= MAX_APK, "archive_apk_32MiB")
            with bundle.extractfile(entry) as source:
                value = source.read(MAX_APK + 1)
            require(len(value) == entry.size, "archive_truncation")
    require(value is not None and hashlib.sha256(value).hexdigest() == digest, "archive_hash")
    return value


def copy_selected(worker, root, archive, raw, authenticated_owner, approved_digest):
    """Actual existing worker admission and copier on owned files, capped first.

    authenticated_owner/digest must come from the existing parent verifier, not
    this record. The live dispatcher cannot reach this function without the
    missing trusted-boundary integration. Unit fixtures use only own temp roots.
    """
    record = decode_copy(raw, authenticated_owner, approved_digest)
    adapter = {"ACTION": (C["ACTION"],), "INPUT": authenticated_owner}
    selected = LEGACY["decoded_selection"](worker, adapter, root, record["selection"])
    selection_limit(selected, authenticated_owner, approved_digest, record["member"])
    custody = worker["seal_selected_source"](root, archive, selected)
    require(archive.stat().st_size <= 64 * C["MIB"], "compat_archive_cap")
    apk = read_apk(archive, record["member"], approved_digest)
    return custody, apk


def header(raw, owner, digest):
    h = C["decode"](raw)
    require(type(h) is dict and set(h) == {"version", "action", "generation", "owner", "apk_bytes", "apk_sha256"}, "header_schema")
    require(type(h["version"]) is int and h["version"] == 2 and h["action"] == C["ACTION"]
            and h["generation"] == C["PROFILE"]["generation"] and h["owner"] == owner
            and h["apk_sha256"] == digest, "header_binding")
    require(type(h["apk_bytes"]) is int and 0 < h["apk_bytes"] <= MAX_APK, "header_apk_32MiB")
    return h


def receive_chunks(raw_header, chunks, sink, owner, digest, guard):
    h = header(raw_header, owner, digest)
    seen, hashed = 0, hashlib.sha256()
    for chunk in chunks:
        guard()
        require(type(chunk) is bytes and 0 < len(chunk) <= 65536, "stream_chunk")
        require(seen + len(chunk) <= h["apk_bytes"] <= MAX_APK, "stream_apk_32MiB")
        count = sink.write(chunk)
        require(type(count) is int and count == len(chunk), "stream_short_write")
        hashed.update(chunk); seen += len(chunk)
    guard()
    require(seen == h["apk_bytes"], "stream_eof")
    require(hashed.hexdigest() == digest, "stream_hash")
    return {"review_only": True, "launch_authorized": False, "bytes": seen}


def identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_nlink, info.st_uid, info.st_gid)


def require_pidfd_apis():
    for obj, name in ((os, "pidfd_open"), (signal, "pidfd_send_signal"),
                      (os, "set_inheritable"), (select, "poll")):
        if not callable(getattr(obj, name, None)):
            raise C["MissingBoundary"]("PIDFD_PREREQUISITE_MISSING_API:" + name)


def require_pidfd_capability():
    """Own-process probe BEFORE any fixture child; never repair/expose an API."""
    require_pidfd_apis()
    fd = None
    problem = None
    try:
        fd = os.pidfd_open(os.getpid())
        os.set_inheritable(fd, False)
        signal.pidfd_send_signal(fd, 0)
    except OSError as exc:
        problem = "PIDFD_PREREQUISITE_ERRNO:" + str(exc.errno)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError as exc:
                problem = "PIDFD_PREREQUISITE_CLOSE_UNSETTLED:" + str(exc.errno)
    if problem:
        raise C["MissingBoundary"](problem)
    return None  # This is a prerequisite, never native admission evidence.


class Producer:
    """Exact Popen+pidfd mechanics; cleanup owner registered before FD open."""
    def __init__(self, process, register_cleanup):
        require(type(process) is subprocess.Popen and callable(register_cleanup), "producer_object")
        self.process, self.pidfd = process, None
        register_cleanup(self.close)
        require_pidfd_apis()
        try:
            self.pidfd = os.pidfd_open(process.pid)
            os.set_inheritable(self.pidfd, False)
        except BaseException as exc:
            try:
                self.close()
            except BaseException as cleanup_exc:
                exc.add_note("producer close unsettled: " + type(cleanup_exc).__name__)
            if isinstance(exc, OSError):
                raise C["MissingBoundary"]("PIDFD_CHILD_INITIALIZATION_ERRNO:" + str(exc.errno)) from exc
            raise

    def stopped(self):
        require(self.pidfd is not None, "producer_uninitialized")
        poll = select.poll(); poll.register(self.pidfd, select.POLLIN)
        return bool(poll.poll(0)) and self.process.poll() == 0

    def cancel(self, end_ns):
        require(type(end_ns) is int and self.pidfd is not None, "cancel_deadline_or_handle")
        if not self.stopped():
            try:
                signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)
            except ProcessLookupError:
                pass
            left = max(0, (end_ns - time.monotonic_ns()) / 10**9)
            try:
                self.process.wait(timeout=left)
            except subprocess.TimeoutExpired:
                return False
        return self.process.poll() is not None and time.monotonic_ns() <= end_ns

    def close(self):
        if self.pidfd is not None:
            fd, self.pidfd = self.pidfd, None
            # Never blindly retry close after an OS error: fd reuse may have
            # occurred. Report uncertainty; the independent owner still waits.
            os.close(fd)


class SealedArchive:
    """Nofollow FD/inode disposition mechanics, not a kernel ownership grant.

    An exclusive broker-owned job-directory/producer binding is still required
    before live use. Python arguments and hashes cannot establish that boundary.
    The dispatcher refuses all live use; fixtures own their private directories.
    """
    def __init__(self, directory, expected_digest, register_cleanup):
        require(callable(register_cleanup), "archive_cleanup_owner")
        self.dirfd, self.fd = None, None
        register_cleanup(self.close)
        C["pin"](expected_digest)
        try:
            self.dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            parent = os.fstat(self.dirfd)
            require(parent.st_uid == os.getuid() and stat.S_IMODE(parent.st_mode) == 0o700, "archive_parent")
            self.parent = (parent.st_dev, parent.st_ino, parent.st_uid, parent.st_mode)
            self.fd = os.open("source.tar", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=self.dirfd)
            info = os.fstat(self.fd)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
                    and stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= 64 * C["MIB"], "archive_identity")
            self.expected = identity(info)
            h = hashlib.sha256()
            while True:
                b = os.read(self.fd, 65536)
                if not b: break
                h.update(b)
            require(h.hexdigest() == expected_digest and identity(os.fstat(self.fd)) == self.expected, "archive_digest_drift")
        except BaseException as exc:
            try:
                self.close()
            except BaseException as cleanup_exc:
                exc.add_note("archive close unsettled: " + type(cleanup_exc).__name__)
            raise

    def dispose_mechanical(self, producer):
        require(type(producer) is Producer and producer.stopped(), "producer_not_stopped")
        p = os.fstat(self.dirfd)
        require((p.st_dev, p.st_ino, p.st_uid, p.st_mode) == self.parent, "archive_parent_drift")
        require(identity(os.fstat(self.fd)) == self.expected
                and identity(os.stat("source.tar", dir_fd=self.dirfd, follow_symlinks=False)) == self.expected,
                "archive_inode_drift")
        # Runtime use requires exclusive-directory custody. This is not an
        # atomic compare-and-unlink against an adversarial concurrent writer.
        os.unlink("source.tar", dir_fd=self.dirfd)
        require(os.fstat(self.fd).st_nlink == 0, "archive_unlink_unsettled")
        try:
            os.stat("source.tar", dir_fd=self.dirfd, follow_symlinks=False)
        except FileNotFoundError:
            return {"review_only": True, "launch_authorized": False, "disposed_inode": self.expected[:2]}
        raise C["Rejected"]("archive_replaced_unsettled")

    def close(self):
        errors = []
        for name in ("fd", "dirfd"):
            fd = getattr(self, name, None)
            if fd is not None:
                setattr(self, name, None)
                try:
                    os.close(fd)
                except OSError as exc:
                    errors.append((name, exc.errno))
        if errors:
            raise C["Rejected"]("archive_close_unsettled:" + repr(errors))


if __name__ == "__main__":
    raise SystemExit("DRAFT_UNADMITTED: no helper or execution interface")
