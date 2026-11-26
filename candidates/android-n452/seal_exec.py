"""Fixed source-copy exec helper; never entered through a network listener.

Python/tar work starts in a fresh interpreter, with no preexec_fn or inherited
Python locks. A private lifetime pipe and absolute watchdog fence parent loss.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import select
import stat
import sys
import threading
import time

WORKER = "/usr/local/bin/kandev-test-worker.py"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def trusted(path, expected):
    require(type(expected) is str and re.fullmatch(r"[0-9a-f]{64}", expected), "source_pin")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
                and info.st_nlink == 1 and info.st_size <= 1024**2, "source_custody")
        data = stream.read(1024**2 + 1)
    require(len(data) == info.st_size and hashlib.sha256(data).hexdigest() == expected, "source_changed")


def watchdog(lifetime_fd, deadline, now=time.monotonic_ns, terminate=os._exit):
    poll = select.poll()
    poll.register(lifetime_fd, select.POLLIN | select.POLLHUP | select.POLLERR)
    while True:
        left = deadline[0] - now()
        if left <= 0 or poll.poll(max(1, min(50, left // 10**6))):
            terminate(78)
            return


def copy(config, write_fd):
    require(type(config) is dict and set(config) == {"worker", "worker_sha256", "adapter_sha256", "root", "archive",
            "selection", "apk_member", "deadline_ns"}, "copy_schema")
    now = time.monotonic_ns()
    require(type(config["deadline_ns"]) is int and now < config["deadline_ns"] <= now + 90 * 10**9, "copy_deadline")
    require(config["worker"] == WORKER, "worker_path")
    adapter_path = Path(__file__).with_name("adapter.py")
    trusted(WORKER, config["worker_sha256"])
    trusted(adapter_path, config["adapter_sha256"])
    worker = runpy.run_path(WORKER)
    adapter = runpy.run_path(str(adapter_path))
    root, archive = Path(config["root"]), Path(config["archive"])
    require(str(root) == config["root"] and root.parent == Path("/data/tasks")
            and root.resolve() == root, "copy_root")
    require(archive.name == "source.tar" and archive.parent.parent == Path(worker["STATE"])
            and worker["ID"].fullmatch(archive.parent.name)
            and not archive.parent.is_symlink() and archive.parent.resolve() == archive.parent, "copy_archive")
    info = archive.parent.stat()
    require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700, "copy_directory")
    selection = config["selection"]
    require(selection["document"]["version"] == 2 and selection["document"]["root"] == str(root)
            and len(selection["document"]["files"]) == 1
            and selection["document"]["files"][0]["path"] == config["apk_member"]
            and selection["document"]["files"][0]["sha256"] == adapter["INPUT"]["apk_sha256"], "copy_selection")
    custody = worker["seal_selected_source"](root, archive, selection)
    apk = adapter["read_apk"](archive, config["apk_member"])
    header = json.dumps({"custody": custody, "apk_bytes": len(apk)}, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    require(len(header) <= 65536, "copy_header")
    for data in (header, apk):
        view = memoryview(data)
        while view:
            require(time.monotonic_ns() < config["deadline_ns"], "copy_deadline")
            count = os.write(write_fd, view[:65536])
            require(count > 0, "copy_output")
            view = view[count:]


def main():
    require(len(sys.argv) == 4 and all(value.isdecimal() for value in sys.argv[1:]), "copy_fds")
    config_fd, write_fd, lifetime_fd = map(int, sys.argv[1:])
    require(len({config_fd, write_fd, lifetime_fd}) == 3 and min(config_fd, write_fd, lifetime_fd) > 2, "copy_fds")
    for fd in (config_fd, write_fd, lifetime_fd):
        require(stat.S_ISFIFO(os.fstat(fd).st_mode), "copy_fd_type")
        os.set_inheritable(fd, False)
    deadline = [time.monotonic_ns() + 5 * 10**9]
    threading.Thread(target=watchdog, args=(lifetime_fd, deadline), daemon=True).start()
    raw = bytearray()
    while True:
        data = os.read(config_fd, min(65536, 131073 - len(raw)))
        if not data:
            break
        raw.extend(data)
        require(len(raw) <= 131072, "copy_config_size")
    os.close(config_fd)
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "copy_duplicate_key")
            result[key] = value
        return result
    config = json.loads(raw, object_pairs_hook=unique)
    now = time.monotonic_ns()
    require(type(config.get("deadline_ns")) is int and now < config["deadline_ns"] <= now + 90 * 10**9, "copy_deadline")
    deadline[0] = config["deadline_ns"]
    copy(config, write_fd)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        os._exit(78)
    os._exit(0)
