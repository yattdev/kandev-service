"""Uninstalled, closed Android branch of the existing test-worker service.

No listener, registration, auth replacement, installation, or CLI. `valid` MUST
be the existing Service.handle original-peer verification closure. The existing
worker module and Runner own reservation, source sealing, labels and custody.
"""
import hashlib
import base64
import copy
import json
import re
import tarfile
import time
import runpy
from pathlib import Path
from pathlib import PurePosixPath

ACTION = ("android-offline-screen-v1",)
INPUT = {
    "task_id": "d539a10e-9488-4caa-99b8-de33e96ddd07",
    "session_id": "45211e78-d418-4f48-b5f5-404df620e66f",
    "candidate_sha": "351de0b0d7ce3d80e91331f684d98812a125348f",
    "apk_sha256": "f1b434a13a688825e8934d9645acc8c99a632e5afa6ace62346b64c6d9513767",
}
MAX_APK = 256 * 1024**2
CAPTURE = 8 * 1024**2  # Six capture/transport/encoding copies fit under 50 MiB.
ENV = ["HOME=/scratch/home", "TMPDIR=/scratch/tmp", "LANG=C.UTF-8",
       "PATH=/usr/bin:/bin", "ANDROID_SDK_ROOT=/opt/android",
       "ANDROID_HOME=/opt/android", "ANDROID_AVD_HOME=/scratch/avd",
       "ANDROID_USER_HOME=/scratch/android", "ANDROID_EMULATOR_HOME=/scratch/android"]


class Rejected(RuntimeError):
    pass


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def pins(record):
    require(type(record) is dict and set(record) == {"image", "payload_sha256", "policy_sha256"}, "payload_schema")
    require(type(record["image"]) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", record["image"]), "image_pin")
    for key in ("payload_sha256", "policy_sha256"):
        require(type(record[key]) is str and re.fullmatch(r"[0-9a-f]{64}", record[key])
                and record[key] != "0" * 64, "payload_pin")
    require(record["image"] != "sha256:" + "0" * 64, "image_pin")


def create_args(record, kvm_gid):
    pins(record)
    require(type(kvm_gid) is int and 0 < kvm_gid < 2**31, "kvm_group")
    return ["--pull=never", "--interactive", "--network", "none", "--ipc", "private", "--cgroupns", "private",
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--user", "1000:1000", "--group-add", str(kvm_gid), "--log-driver", "none",
            "--memory", str(4 * 1024**3), "--memory-swap", str(4 * 1024**3),
            "--cpus", "2", "--pids-limit", "128", "--restart", "no",
            "--device", "/dev/kvm:/dev/kvm:rw", "--shm-size", str(64 * 1024**2),
            "--ulimit", "msgqueue=0:0",
            "--ulimit", "core=0:0",
            "--ulimit", "nofile=128:128",
            "--tmpfs", "/scratch:rw,nosuid,nodev,noexec,uid=1000,gid=1000,mode=0700,size=7516192768",
            *[arg for value in ENV for arg in ("--env", value)], record["image"]]


def prove_config(info, image, kvm_gid):
    """Reject engine metadata drift before container start. No normalized claims."""
    require(type(info) is dict and info.get("Image") == image, "image_changed")
    h, c = info.get("HostConfig", {}), info.get("Config", {})
    exact = {"NetworkMode": "none", "IpcMode": "private", "CgroupnsMode": "private",
             "ReadonlyRootfs": True, "Privileged": False, "CapDrop": ["ALL"],
             "Memory": 4 * 1024**3, "MemorySwap": 4 * 1024**3, "NanoCpus": 2 * 10**9,
             "PidsLimit": 128, "ShmSize": 64 * 1024**2, "GroupAdd": [str(kvm_gid)],
             "LogConfig": {"Type": "none", "Config": {}},
             "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0}}
    for key, value in exact.items():
        require(type(h.get(key)) is type(value) and h[key] == value, "engine_" + key)
    require(h.get("SecurityOpt") in (["no-new-privileges"], ["no-new-privileges:true"]), "security_options")
    for key in ("Binds", "Mounts", "PortBindings", "Links", "VolumesFrom", "CapAdd", "DevicesRequests",
                "DeviceRequests", "DeviceCgroupRules", "ExtraHosts", "Dns", "DnsOptions", "DnsSearch",
                "Sysctls", "StorageOpt", "CgroupParent", "PidMode", "UsernsMode"):
        require(h.get(key) in (None, "", [], {}), "engine_extra_" + key)
    require(h.get("Runtime") == "runc" and h.get("AutoRemove") is False
            and h.get("Ulimits") == [{"Name": "msgqueue", "Hard": 0, "Soft": 0},
                                    {"Name": "core", "Hard": 0, "Soft": 0},
                                    {"Name": "nofile", "Hard": 128, "Soft": 128}], "runtime_options")
    require(h.get("PublishAllPorts") is False, "published_ports")
    require(h.get("Devices") == [{"PathOnHost": "/dev/kvm", "PathInContainer": "/dev/kvm", "CgroupPermissions": "rw"}], "devices")
    require(h.get("Tmpfs") == {"/scratch": "rw,nosuid,nodev,noexec,uid=1000,gid=1000,mode=0700,size=7516192768"}, "tmpfs")
    require(c.get("User") == "1000:1000" and c.get("Env") == ENV
            and c.get("Entrypoint") == ["/usr/bin/python3", "-I", "-B", "/opt/kandev/android/entrypoint.py"]
            and not c.get("Cmd") and not c.get("Volumes") and not c.get("ExposedPorts")
            and c.get("Tty") is False and c.get("OpenStdin") is True, "image_config")
    # Accept only recognized built-ins. User-requested binds/mounts above stay
    # prohibited. The child separately checks capacity, owner/mode and access.
    targets = set()
    engine_files = {"/etc/hosts": "HostsPath", "/etc/hostname": "HostnamePath", "/etc/resolv.conf": "ResolvConfPath"}
    for mount in info.get("Mounts", []):
        target = mount.get("Destination")
        require(target not in targets and set(mount) <= {"Type", "Source", "Destination", "Mode", "RW", "Propagation"}, "data_mount")
        targets.add(target)
        if target in engine_files:
            require(mount.get("Type") == "bind" and type(info.get(engine_files[target])) is str
                    and bool(info[engine_files[target]]) and mount.get("Source") == info[engine_files[target]], "engine_file_source")
        else:
            require(mount.get("Type") == "tmpfs" and target in ("/scratch", "/dev", "/dev/shm")
                    and not mount.get("Source"), "data_mount")
    require(set(info.get("NetworkSettings", {}).get("Networks", {})) <= {"none"}, "networks")
    require(info.get("NetworkSettings", {}).get("Ports") in (None, {}), "network_ports")


def read_apk(archive, member_name):
    """Read ONLY the existing worker's sealed archive, never original task data."""
    require(type(member_name) is str and 0 < len(member_name) <= 1024
            and str(PurePosixPath(member_name)) == member_name
            and not member_name.startswith("/") and ".." not in PurePosixPath(member_name).parts, "apk_path")
    with tarfile.open(archive, "r:") as bundle:
        selected = None
        for index, item in enumerate(bundle):
            require(index < 100 and not item.issym() and not item.islnk(), "archive_members")
            path = PurePosixPath(item.name)
            require(not path.is_absolute() and ".." not in path.parts
                    and str(path) == item.name and len(item.name) <= 1024, "archive_path")
            if item.isdir():
                continue
            require(item.isreg() and item.name == member_name and selected is None
                    and 0 < item.size <= MAX_APK, "archive_scope")
            selected = bundle.extractfile(item).read(MAX_APK + 1)
            require(len(selected) == item.size, "archive_size")
    require(selected is not None and hashlib.sha256(selected).hexdigest() == INPUT["apk_sha256"], "apk_changed")
    return selected


def dispatch(worker, runner, valid, approved, policy, kvm_gid, root, cwd, args, provenance):
    """Uninstalled Service.handle seam, AFTER its existing `valid()` closure.

    No ID/env hints, relay FD, shell argv or caller-selected image is accepted.
    Root/cwd, approved pins and provenance are broker-owned, never request fields.
    """
    require(type(args) is list and len(args) == 3
            and args[:2] == [ACTION[0], "--source-manifest"] and type(args[2]) is str, "closed_dispatch")
    owner = dict(valid()["owner"])
    selection = worker["load_source_manifest"](root, args[2], cwd, owner, list(ACTION), provenance)
    files = selection["document"]["files"]
    require(type(files) is list and len(files) == 1 and files[0]["sha256"] == INPUT["apk_sha256"]
            and type(files[0]["bytes"]) is int and 0 < files[0]["bytes"] <= MAX_APK, "selected_apk_only")
    require(valid()["owner"] == owner, "selection_caller_changed")
    return AndroidAdapter(worker, runner, valid, approved, policy, kvm_gid).run(
        list(ACTION), root, selection, files[0]["path"])


class AndroidAdapter:
    def __init__(self, worker, runner, valid, approved, policy, kvm_gid, clock=time.monotonic_ns):
        pins(approved)
        # Share only the existing ledger/lock/policy. A transport wrapper must
        # never mutate a Runner also used by an unrelated VM request.
        self.w, self.r, self.valid, self.approved, self.p = worker, copy.copy(runner), valid, dict(approved), policy
        self.kvm_gid, self.clock = kvm_gid, clock
        self.used = False
        self.source_copy = None

    def run(self, action, root, selection, apk_member):
        require(type(action) in (list, tuple) and tuple(action) == ACTION, "closed_dispatch")
        require(not self.used, "reuse_refused")
        self.used = True
        origin = self.clock()
        owner = dict(self.valid()["owner"])
        require(all(owner.get(k) == INPUT[k] for k in ("task_id", "session_id")), "original_caller")
        require(selection["document"]["version"] == 2 and selection["document"]["owner"] == owner,
                "selection_owner")
        def guard(phase="prepare", start=origin):
            now = self.clock()
            self.p["remaining_ms"](phase, origin // 10**6, start // 10**6, now // 10**6)
            require(self.valid()["owner"] == owner, "caller_changed")

        transport = TimedDocker(self.r.docker, lambda: guard(), self.clock, origin + 90 * 10**9)
        # Inspect only the exact local immutable image; inspect never acquires it.
        image = transport.inspect("image", self.approved["image"])
        semantics = runpy.run_path(str(Path(__file__).with_name("semantics.py")))
        require(image.get("Id") == self.approved["image"] and image.get("Os") == "linux"
                and image.get("Architecture") == "amd64"
                and image.get("Config", {}).get("Labels", {}).get("com.kandev.android.payload") == self.approved["payload_sha256"]
                and image.get("Config", {}).get("Labels", {}).get("com.kandev.android.semantics") == semantics["semantic_sha"](),
                "local_image_unavailable_or_changed")
        guard()
        job = self.r.reserve(owner)  # No reservation/create if local image is absent.
        job["image"] = self.approved["image"]
        job["android_pins"] = self.approved
        self.r.save(job, "ANDROID_RESERVED")
        original_docker = self.r.docker
        self.r.docker = transport
        started = False
        result = None
        reason = "android_failed"
        try:
            guard()
            directory = self.r.ledger.directory / job["id"]
            directory.mkdir(mode=0o700)
            archive = directory / "source.tar"
            source_class = self.w.get("android_source_copy_class")
            if source_class is None:
                source_class = runpy.run_path(str(Path(__file__).with_name("sealing.py")))["SourceCopy"]
            copy_worker = dict(self.w, android_apk_member=apk_member, android_prepare_deadline_ns=origin + 90 * 10**9)
            self.source_copy = source_class(copy_worker, root, archive, selection, self.clock)
            # Fail closed on broker restart if a source producer was unsettled.
            job["android_prepare_pending"] = True
            self.r.save(job)
            sealed = self.source_copy.run(guard)
            custody, apk = sealed["custody"], sealed["apk"]
            require(self.source_copy.stopped(), "source_copy_unsettled")
            job["android_prepare_pending"] = False
            self.r.save(job)
            guard()
            guard()
            job["source"] = custody
            identifier = self.r.create(job, "android", create_args(self.approved, self.kvm_gid))
            guard()
            require(re.fullmatch(r"[0-9a-f]{64}", identifier), "container_identity")
            prove_config(self.r.owned(job, "android"), job["image"], self.kvm_gid)
            guard()
            startup = self.clock()
            header = {"version": 1, "action": ACTION[0], "owner": owner, "job_id": job["id"],
                      **self.approved, **INPUT, "apk_bytes": len(apk),
                      "origin_ns": origin, "startup_ns": startup}
            self.r.save(job, "ANDROID_RUNNING")
            transport.deadline = origin + 870 * 10**9
            transport.guard = lambda: guard("run", startup)
            # Startup is independently bounded by the finite entrypoint. The outer
            # whole deadline remains fixed, not reset by any child receipt.
            def feed(stream):
                def write(raw):
                    view = memoryview(raw)
                    while view:
                        guard("run", startup)
                        count = stream.write(view[:65536])
                        require(type(count) is int and 0 < count <= len(view), "input_transport")
                        view = view[count:]
                write(json.dumps(header, sort_keys=True, separators=(",", ":")).encode() + b"\n")
                write(apk)
                stream.flush()  # Keep control stdin open; EOF means caller loss.
            started = True
            code, output, error = transport.exchange(["container", "start", "--attach", "--interactive", identifier],
                                                     timeout=870, limit=CAPTURE + 65536, writer=feed, framed=True)
            guard("run", startup)
            require(code == 0 and not error and b"\n" in output, "entrypoint_failed")
            head, body = output.split(b"\n", 1)
            require(len(head) <= 65536, "receipt_size")
            receipt = self.w["decode"](head)
            require(set(receipt) == {"returncode", "stdout_bytes", "stderr_bytes", "job_id", "owner", "apk_sha256", "boundary", "captured_bytes"}
                    and type(receipt["returncode"]) is int and receipt["returncode"] == 0
                    and receipt["job_id"] == job["id"] and receipt["owner"] == owner
                    and receipt["apk_sha256"] == INPUT["apk_sha256"], "receipt_custody")
            boundary = receipt["boundary"]
            require(type(boundary) is dict and set(boundary) == {"kernel", "writable_caps", "interfaces", "namespaces", "children"}
                    and boundary["interfaces"] == ["lo"], "boundary_receipt")
            self.p["check_kernel"](boundary["kernel"])
            mount_policy = runpy.run_path(str(Path(__file__).with_name("mount_contract.py")))
            mount_policy["check_caps"](self.p, boundary["writable_caps"])
            require(set(boundary["namespaces"]) == {"net", "pid", "mnt", "user", "cgroup"}
                    and all(type(v) is str and len(v) <= 128 for v in boundary["namespaces"].values())
                    and set(boundary["children"]) == {"adb", "emulator"}, "boundary_handles")
            lengths = [receipt[k] for k in ("stdout_bytes", "stderr_bytes")]
            require(all(type(v) is int and v >= 0 for v in lengths)
                    and sum(lengths) == len(body) <= CAPTURE, "receipt_framing")
            require(type(receipt["captured_bytes"]) is int
                    and len(body) <= receipt["captured_bytes"] <= CAPTURE, "capture_accounting")
            # Capture + transport copies + a reserved terminal receipt share 50 MiB.
            self.p["charge_output"](65536, 6 * (len(head) + 1 + receipt["captured_bytes"]))
            result, reason = (receipt, body), "offline_screen_collected"
        except Exception:
            reason = "android_failed"
        finally:
            cleanup_start = self.clock()
            if self.source_copy is not None and self.source_copy.cancelled_at is not None:
                cleanup_start = min(cleanup_start, self.source_copy.cancelled_at)
            transport.guard = lambda: None  # Dead callers cannot prevent OWNED cleanup.
            transport.deadline = min(origin + 900 * 10**9, cleanup_start + 25 * 10**9)
            cleaned = self.cleanup(job, transport)
            self.r.docker = original_docker
            if self.clock() >= min(origin + 900 * 10**9, cleanup_start + 30 * 10**9):
                cleaned = False
            job["cleaned"], job["in_progress"] = cleaned, False
            self.r.save(job, "ANDROID_COMPLETE" if cleaned and result else "ANDROID_FAILED" if cleaned else "UNSETTLED")
        require(cleaned, "cleanup_unsettled_no_reuse")
        require(result is not None and started, reason)
        require(self.valid()["owner"] == owner, "caller_changed_before_delivery")
        response = {"returncode": 0, "stdout": json.dumps({"native_execution": "UNADMITTED",
                    "candidate_source_only": True, "collected": reason, "receipt": result[0],
                    "body_base64": base64.b64encode(result[1]).decode("ascii"), "cleaned": True},
                    sort_keys=True, separators=(",", ":")) + "\n", "stderr": ""}
        self.w["atomic_json"](directory / "result.json", response)
        require(self.valid()["owner"] == owner, "caller_changed_before_return")
        return response

    def cleanup(self, job, docker):
        """One immutable ID, no searches, no adoption, no prefix deletion."""
        try:
            if self.source_copy is not None and not self.source_copy.stopped():
                return False
            job["android_prepare_pending"] = False
            require(not job["volumes"] and set(job["containers"]) <= {"android"}, "cleanup_scope")
            if not job["containers"]:
                return True
            record = job["containers"]["android"]
            require(type(record.get("id")) is str and re.fullmatch(r"[0-9a-f]{64}", record["id"]), "unknown_create")
            info = self.r.owned(job, "android")  # Existing labels/image/ID custody.
            require(info["Id"] == record["id"], "cleanup_id")
            docker.command(["container", "rm", "--force", record["id"]])
            code, out, _ = docker.exchange(["container", "inspect", record["id"]], timeout=5, limit=65536)
            # Only a successful exact-ID absence query is evidence; not an error.
            if code != 0:
                code, out, _ = docker.exchange(["container", "ls", "-aq", "--filter", "id=" + record["id"]], timeout=5, limit=65536)
            require(code == 0 and not out.strip(), "cleanup_not_proven")
            record["removed"] = True
            return True
        except Exception:
            return False


def recoverable(job):
    """Existing recovery must route Android jobs here, not VM cleanup.

    A lost producer handle cannot be re-created from a PID. Retain the existing
    reservation for reviewed recovery; never infer that source-copy work ended.
    """
    return job.get("android_prepare_pending") is False


def recover_job(worker, runner, job, policy, clock=time.monotonic_ns):
    """Uninstalled Runner.recover seam. None means preserve the VM path exactly."""
    if "android_pins" not in job:
        return None
    if not recoverable(job):
        runner.save(job, "UNSETTLED")
        return False  # Do not unlink source.tar or release this reservation.
    pins(job["android_pins"])
    adapter = AndroidAdapter(worker, runner, lambda: None, job["android_pins"], policy, 1, clock)
    begin = clock()
    docker = TimedDocker(runner.docker, lambda: None, clock, begin + 25 * 10**9)
    adapter.r.docker = docker
    cleaned = adapter.cleanup(job, docker) and clock() < begin + 30 * 10**9
    job["cleaned"], job["in_progress"] = cleaned, False
    runner.save(job, "ANDROID_FAILED" if cleaned else "UNSETTLED")
    return cleaned


class TimedDocker:
    """Existing worker transport with one absolute budget, no daemon of its own."""
    def __init__(self, original, guard, clock, deadline):
        self.original, self.guard, self.clock, self.deadline = original, guard, clock, deadline

    def exchange(self, args, timeout=30, limit=65536, **kwargs):
        self.guard()
        left = (self.deadline - self.clock()) / 10**9
        require(left > 0, "absolute_deadline")
        prior = kwargs.pop("valid", None)
        def check():
            self.guard()
            require(self.clock() < self.deadline, "absolute_deadline")
            if prior:
                prior()
        result = self.original.exchange(args, timeout=min(timeout, left), limit=limit, valid=check, **kwargs)
        if args[:2] == ["container", "create"]:
            # Let existing Runner.create persist a successful immutable ID BEFORE
            # the next caller recheck. Losing the caller must not discard that
            # cleanup handle. Runner.owned then rechecks before further I/O.
            require(self.clock() < self.deadline, "absolute_deadline")
        else:
            check()
        return result

    def command(self, args, timeout=30):
        code, output, _ = self.exchange(args, timeout=timeout)
        require(code == 0, "engine_operation")
        return output.decode()

    def inspect(self, kind, identifier):
        value = json.loads(self.command([kind, "inspect", identifier]))
        require(type(value) is list and len(value) == 1, "engine_identity")
        return value[0]


if __name__ == "__main__":
    raise SystemExit("SOURCE_ONLY_UNADMITTED: no installed dispatch")
