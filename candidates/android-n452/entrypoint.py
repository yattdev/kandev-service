"""Finite offline-screen entrypoint. Uninstalled; tests inject a synthetic runtime.

No caller command, shell script, endpoint, serial or environment is accepted.
The local implementation is used only by a future reviewed immutable payload.
"""
import hashlib
import json
import os
from pathlib import Path
import runpy
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

MAX_CAPTURE = 8 * 1024**2  # Six capture/transport/encoding copies fit under 50 MiB.
MAX_APK = 256 * 1024**2
ADB = "/opt/android/platform-tools/adb"
EMU = "/opt/android/emulator/emulator"
SERIAL = "emulator-5580"
PACKAGE = "com.socodevi.coup"
ADB_PREFIX = (ADB, "-H", "127.0.0.1", "-P", "5037", "-s", SERIAL)
COMMANDS = {
    "adb": (ADB, "-L", "tcp:127.0.0.1:5037", "server", "nodaemon"),
    "emulator": (EMU, "-avd", "N452_Offline", "-port", "5580", "-memory", "2048", "-cores", "2",
                 "-read-only", "-wipe-data", "-no-snapshot", "-no-snapstorage", "-no-window",
                 "-no-audio", "-no-boot-anim", "-no-metrics", "-gpu", "swiftshader_indirect"),
    "wait": (*ADB_PREFIX, "wait-for-device"),
    "boot": (*ADB_PREFIX, "shell", "getprop", "sys.boot_completed"),
    "install": (*ADB_PREFIX, "install", "-t", "/scratch/candidate.apk"),
    "launch": (*ADB_PREFIX, "shell", "monkey", "-p", PACKAGE, "-c", "android.intent.category.LAUNCHER", "1"),
    "screenshot": (*ADB_PREFIX, "exec-out", "screencap", "-p"),
}


class Rejected(RuntimeError):
    pass


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def header_check(header, policy, runtime_pins, now):
    keys = {"version", "action", "owner", "job_id", "image", "payload_sha256", "policy_sha256",
            *policy["INPUT"], "apk_bytes", "origin_ns", "startup_ns"}
    require(type(header) is dict and set(header) == keys, "header_fields")
    require(type(header["version"]) is int and header["version"] == 1
            and header["action"] == "android-offline-screen-v1", "action")
    require(all(header[k] == v for k, v in policy["INPUT"].items()), "input_custody")
    require(type(header["owner"]) is dict and all(header["owner"].get(k) == header[k]
            for k in ("task_id", "session_id")), "owner")
    require(type(header["job_id"]) is str and policy["UUID"].fullmatch(header["job_id"]), "job_id")
    require(all(header[k] == runtime_pins[k] for k in ("payload_sha256", "policy_sha256")), "payload_changed")
    require(type(header["image"]) is str and header["image"].startswith("sha256:")
            and policy["SHA"].fullmatch(header["image"][7:]), "image")
    require(type(header["apk_bytes"]) is int and 0 < header["apk_bytes"] <= MAX_APK, "apk_size")
    for key in ("origin_ns", "startup_ns"):
        require(type(header[key]) is int and 0 <= header[key] <= now, "clock")
    require(header["origin_ns"] <= header["startup_ns"] <= now, "clock_order")
    policy["remaining_ms"]("startup", header["origin_ns"] // 10**6,
                           header["startup_ns"] // 10**6, now // 10**6)


def supervise(runtime, header, policy, runtime_pins):
    """Finite sequence and independent watchdog; no API for arbitrary commands."""
    header_check(header, policy, runtime_pins, runtime.now())
    origin, startup = header["origin_ns"], header["startup_ns"]
    phase, phase_start = "startup", startup
    def tick():
        return policy["remaining_ms"](phase, origin // 10**6, phase_start // 10**6, runtime.now() // 10**6)
    runtime.tick = tick
    result, cleaned = None, False
    try:
        runtime.gate(policy)  # Kernel no-egress/resources BEFORE ADB or guest boot.
        runtime.receive_apk(header["apk_bytes"], header["apk_sha256"])
        runtime.spawn("adb")
        runtime.spawn("emulator")
        runtime.command("wait")
        while runtime.command("boot").strip() != b"1":
            runtime.pause()
        runtime.gate(policy)  # Recheck before any app installation/initialization.
        tick()
        phase, phase_start = "run", runtime.now()
        runtime.command("install")
        runtime.command("launch")
        result = runtime.command("screenshot")
        require(result.startswith(b"\x89PNG\r\n\x1a\n"), "screenshot_format")
        tick()
    finally:
        phase, phase_start = "cleanup", runtime.now()
        cleaned = runtime.cleanup()  # EOF/caller death never prevents owned cleanup.
    require(cleaned, "cleanup_unsettled")
    require(result is not None, "screen_missing")
    tick()
    receipt = {"returncode": 0, "stdout_bytes": len(result), "stderr_bytes": len(runtime.logs),
               "job_id": header["job_id"], "owner": header["owner"], "apk_sha256": header["apk_sha256"],
               "boundary": runtime.boundary, "captured_bytes": runtime.captured}
    runtime.send(receipt, result, bytes(runtime.logs))
    return {"native_execution": "UNADMITTED", "launch_authorized": False, "cleaned": True}


class LocalRuntime:
    """PID-1 only, exact owned child handles, nonblocking pipes, finite operations."""
    def __init__(self, now=time.monotonic_ns):
        self.now, self.tick = now, lambda: 1
        self.children, self.logs, self.captured = {}, bytearray(), 0
        self.selector = None
        self.cancelled = False
        self.control_fd = 0
        self.env = {
            "PATH": "/usr/bin:/bin", "HOME": "/scratch/home", "TMPDIR": "/scratch/tmp", "LANG": "C.UTF-8",
            "ANDROID_SDK_ROOT": "/opt/android", "ANDROID_HOME": "/opt/android",
            "ANDROID_AVD_HOME": "/scratch/avd", "ANDROID_USER_HOME": "/scratch/android",
            "ANDROID_EMULATOR_HOME": "/scratch/android",
        }

    def gate(self, policy):
        self.tick()
        require(os.getpid() == 1 and os.getuid() == 1000 and os.getgid() == 1000, "pid_identity")
        values = dict(row.split(":", 1) for row in Path("/proc/self/status").read_text().splitlines() if ":" in row)
        require(values["NoNewPrivs"].strip() == "1" and values["Seccomp"].strip() == "2"
                and all(int(values[k].strip(), 16) == 0 for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")), "security")
        require(Path("/proc/self/attr/current").read_text().strip() == "docker-default (enforce)", "apparmor")
        require(resource.getrlimit(resource.RLIMIT_CORE) == (0, 0), "core_dump_output")
        kernel = {k: (Path("/sys/fs/cgroup") / k).read_text().strip()
                  for k in ("cpu.max", "memory.max", "memory.swap.max", "pids.max")}
        policy["check_kernel"](kernel)
        require(not os.access("/sys/fs/cgroup", os.W_OK), "writable_cgroups")
        require({p.name for p in Path("/sys/class/net").iterdir()} == {"lo"}, "external_interface")
        allowed_fds = {0, 1, 2}
        if self.selector is not None:
            allowed_fds.add(self.selector.fileno())
        for child in self.children.values():
            allowed_fds.update(s.fileno() for s in (child.stdout, child.stderr) if not s.closed)
            allowed_fds.add(child.pidfd)
        for name in os.listdir("/proc/self/fd"):
            fd = int(name)
            try:
                mode = os.fstat(fd).st_mode
            except OSError:  # The now-closed directory enumeration FD.
                continue
            require(fd in allowed_fds and not stat.S_ISSOCK(mode), "inherited_descriptor")
        data_mounts = {}
        for row in Path("/proc/self/mountinfo").read_text().splitlines():
            fields = row.split()
            point, options = fields[4], fields[5].split(",")
            if point in ("/scratch", "/dev/shm"):
                require("rw" in options and " - tmpfs " in row, "scratch_type")
                fs = os.statvfs(point)
                data_mounts[point] = fs.f_blocks * fs.f_frsize
            elif point == "/dev/mqueue":
                require(resource.getrlimit(resource.RLIMIT_MSGQUEUE) == (0, 0), "message_queue_storage")
            elif os.access(point, os.W_OK):
                require(not stat.S_ISREG(os.stat(point).st_mode)
                        and point in ("/dev/null", "/proc/interrupts", "/proc/kcore", "/proc/keys", "/proc/timer_list"), "extra_writable_mount")
            if point == "/":
                require("ro" in options, "writable_root")
        policy["check_writable_mounts"](data_mounts)
        for name in ("/tmp", "/run"):
            require(Path(name).is_symlink() and str(Path(name).resolve()).startswith("/scratch/"), "writable_alias")
        children = {}
        for role, child in self.children.items():
            row = Path("/proc", str(child.pid), "stat").read_text()
            fields = row[row.rfind(") ") + 2:].split()
            children[role] = {"pid": child.pid, "pidfd": child.pidfd, "start_ticks": fields[19]}
        self.boundary = {"kernel": kernel, "writable_caps": data_mounts, "interfaces": ["lo"],
                         "namespaces": {k: os.readlink("/proc/self/ns/" + k) for k in ("net", "pid", "mnt", "user", "cgroup")},
                         "children": children}

    def setup(self):
        require(not list(Path("/scratch").iterdir()), "scratch_not_fresh")
        for name in ("home", "tmp", "run", "android", "avd", "avd/N452_Offline.avd"):
            (Path("/scratch") / name).mkdir(mode=0o700, exist_ok=False)
        template = Path("/opt/kandev/android/avd-config.ini").read_bytes()
        (Path("/scratch/avd/N452_Offline.avd/config.ini")).write_bytes(template)
        Path("/scratch/avd/N452_Offline.ini").write_text(
            "avd.ini.encoding=UTF-8\npath=/scratch/avd/N452_Offline.avd\ntarget=android-35\n")

    def _open_selector(self):
        if self.selector is None:
            self.selector = selectors.DefaultSelector()
            os.set_blocking(0, False)
            self.selector.register(0, selectors.EVENT_READ, "control")

    def _capture(self, chunk, output):
        require(self.captured + len(chunk) <= MAX_CAPTURE, "aggregate_output_limit")
        self.captured += len(chunk)
        output.extend(chunk)

    def pump(self, output=None, target=None, control_data=False):
        self.tick()
        require(not self.cancelled, "cancelled")
        self._open_selector()
        for key, _ in self.selector.select(min(0.1, self.tick() / 1000)):
            chunk = os.read(key.fd, 65536)
            if key.data == "control":
                require(bool(chunk), "caller_eof")
                require(control_data, "unexpected_control_data")
                return chunk
            if not chunk:
                self.selector.unregister(key.fd)
                continue
            self._capture(chunk, output if key.data == target and output is not None else self.logs)
        for role in ("adb", "emulator"):
            child = self.children.get(role)
            require(child is None or child.poll() is None, "persistent_child_exited")
        return b""

    def receive_apk(self, size, digest):
        fd = os.open("/scratch/candidate.apk", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
        seen, h = 0, hashlib.sha256()
        try:
            while seen < size:
                chunk = self.pump(control_data=True)
                require(len(chunk) <= size - seen, "extra_input")
                if not chunk:
                    continue
                h.update(chunk)
                seen += len(chunk)
                view = memoryview(chunk)
                while view:
                    self.tick()
                    written = os.write(fd, view)
                    require(written > 0, "input_write")
                    view = view[written:]
        finally:
            os.close(fd)
        require(h.hexdigest() == digest, "apk_changed")

    def spawn(self, role):
        self.tick()
        require(role in COMMANDS and role not in self.children, "closed_child_action")
        child = subprocess.Popen(COMMANDS[role], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, env=self.env, close_fds=True, start_new_session=True)
        self.children[role] = child
        child.pidfd = os.pidfd_open(child.pid)
        self._open_selector()
        for stream, kind in ((child.stdout, "out:" + role), (child.stderr, "err:" + role)):
            os.set_blocking(stream.fileno(), False)
            self.selector.register(stream, selectors.EVENT_READ, kind)
        return child

    def command(self, role):
        require(role not in ("adb", "emulator") and role in COMMANDS, "closed_command")
        child = self.spawn(role)
        output = bytearray()
        try:
            while child.poll() is None or any(k.data in ("out:" + role, "err:" + role) for k in self.selector.get_map().values()):
                self.pump(output, "out:" + role)
            require(child.returncode == 0, "command_failed")
            if role != "screenshot":
                self._capture(bytes(output), self.logs)
            return bytes(output)
        finally:
            if child.poll() is not None:
                for stream in (child.stdout, child.stderr):
                    if not stream.closed:
                        stream.close()
                os.close(child.pidfd)
                del self.children[role]

    def pause(self):
        self.pump()

    def cleanup(self):
        """Stop only recorded process groups; PID-1 exit is the final namespace fence."""
        end = self.now() + min(25_000, self.tick()) * 10**6
        for sig, grace in ((signal.SIGTERM, 1_000_000_000), (signal.SIGKILL, 24_000_000_000)):
            for child in self.children.values():
                if child.poll() is None:
                    try:
                        os.killpg(child.pid, sig)
                    except ProcessLookupError:
                        pass
            phase_end = min(end, self.now() + grace)
            while any(child.poll() is None for child in self.children.values()) and self.now() < phase_end:
                time.sleep(0.01)
        if not all(child.poll() is not None for child in self.children.values()):
            return False
        # Drain all remaining owned pipes under the SAME cleanup deadline.
        if self.selector is not None:
            while any(k.data != "control" for k in self.selector.get_map().values()):
                if self.now() >= end:
                    return False
                for key, _ in self.selector.select(0.01):
                    if key.data == "control":
                        self.selector.unregister(key.fd)
                        continue
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        self.selector.unregister(key.fd)
                    else:
                        self._capture(chunk, self.logs)
        return True

    def send(self, receipt, screenshot, logs):
        header = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode() + b"\n"
        require(len(header) <= 65536 and 6 * (len(header) + self.captured) + 65536 <= 50 * 1024**2, "total_output")
        os.set_blocking(1, False)
        with selectors.DefaultSelector() as writer:
            writer.register(1, selectors.EVENT_WRITE)
            for data in (header, screenshot, logs):
                view = memoryview(data)
                while view:
                    self.tick()
                    require(not self.cancelled, "cancelled")
                    if writer.select(min(0.1, self.tick() / 1000)):
                        count = os.write(1, view[:65536])
                        require(count > 0, "output_closed")
                        view = view[count:]


def main():
    policy_path = Path(__file__).with_name("kandev-android-envelope-policy.py")
    policy = runpy.run_path(str(policy_path))
    runtime = LocalRuntime()
    # No data or SDK process before the first kernel check.
    start = runtime.now()
    runtime.tick = lambda: policy["remaining_ms"]("startup", start // 10**6, start // 10**6, runtime.now() // 10**6)
    runtime.gate(policy)
    runtime.setup()
    lock = json.loads(Path(__file__).with_name("runtime.lock.json").read_text())
    require(hashlib.sha256(policy_path.read_bytes()).hexdigest() == lock["policy_sha256"], "policy_changed")
    signal.signal(signal.SIGTERM, lambda *_: setattr(runtime, "cancelled", True))
    signal.signal(signal.SIGINT, lambda *_: setattr(runtime, "cancelled", True))
    # Read exactly the header: no buffering that could swallow APK input bytes.
    os.set_blocking(0, False)
    header = bytearray()
    with selectors.DefaultSelector() as reader:
        reader.register(0, selectors.EVENT_READ)
        while not header.endswith(b"\n"):
            runtime.tick()
            require(not runtime.cancelled and len(header) < 65536, "header_deadline_or_size")
            if reader.select(0.1):
                chunk = os.read(0, 1)
                require(bool(chunk), "caller_eof")
                header.extend(chunk)
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate_field")
            result[key] = value
        return result
    supervise(runtime, json.loads(header, object_pairs_hook=unique), policy, lock)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Constant bounded failure; PID-1 exit kills remaining namespace children.
        os.write(2, b"ANDROID_JOB_FAILED_UNADMITTED\n")
        raise SystemExit(78)
