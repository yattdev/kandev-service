"""New N452 tests: synthetic ports/archives/clocks ONLY; stdlib, no SDK/daemon.

The real existing worker's Runner/ledger/labels are exercised on a new private
temporary directory with an in-memory fake engine. No runtime method of the
entrypoint is called; only its finite supervisor uses a synthetic runtime.
"""
import copy
import hashlib
import io
import json
import os
import struct
from pathlib import Path
import runpy
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
CANDIDATE = REPO / "candidates/android-n452"
W = runpy.run_path(str(REPO / "scripts/kandev-test-worker.py"))
P = runpy.run_path(str(REPO / "scripts/kandev-android-envelope-policy.py"))
E = runpy.run_path(str(CANDIDATE / "entrypoint.py"))
B = runpy.run_path(str(CANDIDATE / "provision.py"))
S = runpy.run_path(str(CANDIDATE / "sealing.py"))
M = runpy.run_path(str(CANDIDATE / "semantics.py"))
MC = runpy.run_path(str(CANDIDATE / "mount_contract.py"))
X = runpy.run_path(str(CANDIDATE / "seal_exec.py"))
PNG = b"\x89PNG\r\n\x1a\nsynthetic-screen"
APK = b"synthetic-apk-not-an-android-workload"
SHA = hashlib.sha256(APK).hexdigest()
PINS = {"image": "sha256:" + "a" * 64, "payload_sha256": "b" * 64,
        "policy_sha256": "d8e3f127d543ed396ff01063e4b675fb6f67019e3c253a485eb6ea7123c2968c"}


def kernel():
    return {"cpu.max": "200000 100000", "memory.max": str(4 * 1024**3),
            "memory.swap.max": "0", "pids.max": "128"}


def boundary():
    return {"kernel": kernel(), "writable_caps": dict(P["WRITABLE_CAPS"], **{"/dev": MC["DEV_BYTES"]}), "interfaces": ["lo"],
            "namespaces": {k: k + ":[123]" for k in ("net", "pid", "mnt", "user", "cgroup")},
            "children": {k: {"pid": n, "pidfd": n + 10, "start_ticks": "123"}
                         for k, n in (("adb", 2), ("emulator", 3))}}


def owner():
    return dict(task_id=P["INPUT"]["task_id"], session_id=P["INPUT"]["session_id"],
                workspace_id="11111111-1111-4111-8111-111111111111",
                incarnation="22222222-2222-4222-8222-222222222222",
                environment_id="33333333-3333-4333-8333-333333333333",
                execution_id="44444444-4444-4444-8444-444444444444", ownership_generation=1)


class Clock:
    def __init__(self):
        self.value = 1_000_000_000
    def __call__(self):
        return self.value
    def advance(self, seconds):
        self.value += int(seconds * 10**9)


def config(a, labels=None):
    h = {"NetworkMode": "none", "IpcMode": "private", "CgroupnsMode": "private",
         "ReadonlyRootfs": True, "Privileged": False, "CapDrop": ["ALL"],
         "Memory": 4 * 1024**3, "MemorySwap": 4 * 1024**3, "NanoCpus": 2 * 10**9,
         "PidsLimit": 128, "ShmSize": 64 * 1024**2, "GroupAdd": ["993"],
         "LogConfig": {"Type": "none", "Config": {}}, "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0},
         "SecurityOpt": ["no-new-privileges"], "Runtime": "runc", "AutoRemove": False,
         "Ulimits": [{"Name": "msgqueue", "Hard": 0, "Soft": 0}, {"Name": "core", "Hard": 0, "Soft": 0},
                     {"Name": "nofile", "Hard": 128, "Soft": 128}],
         "PublishAllPorts": False,
         "Devices": [{"PathOnHost": "/dev/kvm", "PathInContainer": "/dev/kvm", "CgroupPermissions": "rw"}],
         "Tmpfs": {"/scratch": "rw,nosuid,nodev,noexec,uid=1000,gid=1000,mode=0700,size=7516192768"}}
    paths = {"HostsPath": "/synthetic-engine/hosts", "HostnamePath": "/synthetic-engine/hostname", "ResolvConfPath": "/synthetic-engine/resolv.conf"}
    return {"Id": "c" * 64, "Image": PINS["image"], "HostConfig": h, **paths,
            "Config": {"User": "1000:1000", "Env": a["ENV"], "Entrypoint": ["/usr/bin/python3", "-I", "-B", "/opt/kandev/android/entrypoint.py"],
                       "Cmd": None, "Tty": False, "OpenStdin": True, "Labels": labels or {}},
            "Mounts": [{"Type": "tmpfs", "Destination": path, "Source": "", "RW": True}
                       for path in ("/scratch", "/dev", "/dev/shm")]
                      + [{"Type": "bind", "Destination": path, "Source": paths[key], "RW": True}
                         for path, key in (("/etc/hosts", "HostsPath"), ("/etc/hostname", "HostnamePath"), ("/etc/resolv.conf", "ResolvConfPath"))],
            "NetworkSettings": {"Networks": {"none": {}}, "Ports": {}}}


class FakeEngine:
    def __init__(self, a, clock):
        self.a, self.clock, self.calls = a, clock, []
        self.info, self.removed, self.fail_remove, self.fail_absence = None, False, False, False
        self.create_hook, self.receipt_hook = lambda: None, lambda x: None
        self.short_writes = False
        self.image_available, self.local_image_id = True, PINS["image"]
        self.image_semantics = M["semantic_sha"]()
        self.drop_after_inspect = False

    def exchange(self, args, timeout=30, limit=65536, valid=None, writer=None, **kwargs):
        self.calls.append(list(args))
        if valid:
            valid()
        if args[:2] == ["image", "inspect"]:
            if not self.image_available:
                return 1, b"", b"missing synthetic local image"
            output = json.dumps([{"Id": self.local_image_id, "Os": "linux", "Architecture": "amd64", "Config": {"Labels": {
                "com.kandev.android.payload": PINS["payload_sha256"], "com.kandev.android.semantics": self.image_semantics}}}]).encode()
            if self.drop_after_inspect:
                self.image_available = False
            return 0, output, b""
        if args[:2] == ["container", "create"]:
            assert "--pull=never" in args
            if not self.image_available:
                return 125, b"", b"synthetic local image disappeared; pull prohibited"
            labels = {}
            for index, arg in enumerate(args):
                if arg == "--label":
                    key, value = args[index + 1].split("=", 1)
                    labels[key] = value
            self.info = config(self.a, labels)
            self.create_hook()
            return 0, ("c" * 64).encode(), b""
        if args[:2] == ["container", "inspect"]:
            if self.removed:
                return 1, b"", b"absent"
            return 0, json.dumps([self.info]).encode(), b""
        if args[:2] == ["container", "rm"]:
            if self.fail_remove:
                return 1, b"", b"synthetic removal failure"
            self.removed = True
            return 0, b"", b""
        if args[:2] == ["container", "ls"]:
            return (1, b"", b"synthetic lookup failure") if self.fail_absence else (0, b"" if self.removed else b"c" * 64, b"")
        if args[:2] == ["container", "start"]:
            class Sink(io.BytesIO):
                def write(sink, data):
                    return super().write(data[:3] if self.short_writes else data)
            stream = Sink()
            writer(stream)
            head, apk = stream.getvalue().split(b"\n", 1)
            self.header = json.loads(head)
            if apk != APK:
                return 78, b"", b"partial input"
            receipt = {"returncode": 0, "stdout_bytes": len(PNG), "stderr_bytes": 0,
                       "job_id": self.header["job_id"], "owner": self.header["owner"],
                       "apk_sha256": SHA, "boundary": boundary(), "captured_bytes": len(PNG)}
            self.receipt_hook(receipt)
            output = json.dumps(receipt).encode() + b"\n" + PNG
            if valid:
                valid()
            if len(output) > limit:
                raise RuntimeError("synthetic output limit")
            return 0, output, b""
        raise AssertionError("unreviewed fake engine operation: " + repr(args))


def tar_bytes(entries):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in entries:
            info = tarfile.TarInfo(name)
            if isinstance(data, tuple):
                info.type, info.linkname = tarfile.SYMTYPE, data[0]
                archive.addfile(info)
            else:
                info.size, info.mode = len(data), 0o755
                archive.addfile(info, io.BytesIO(data))
    return out.getvalue()


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="android-n452-synthetic-")
        self.addCleanup(self.tmp.cleanup)
        self.a = runpy.run_path(str(CANDIDATE / "adapter.py"))
        # Synthetic fixture changes an IN-MEMORY module namespace only. Never
        # changes accepted files, profiles, environment or installed constants.
        self.a["INPUT"]["apk_sha256"] = SHA
        self.clock, self.current, self.dead = Clock(), owner(), False
        self.engine = FakeEngine(self.a, self.clock)
        self.runner = W["Runner"](Path(self.tmp.name) / "private-ledger", {"runner_image": PINS["image"], "max_workers": 2}, self.engine)
        def valid():
            if self.dead:
                raise W["WorkerError"]("synthetic original peer died")
            return {"owner": copy.deepcopy(self.current)}
        self.valid = valid
        def seal(root, archive, selection):
            archive.write_bytes(tar_bytes([("candidate.apk", APK)]))
            return {"sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
        class SyntheticCopy:
            def __init__(copy_, worker, root, archive, selection, clock):
                copy_.worker, copy_.root, copy_.archive, copy_.selection = worker, root, archive, selection
                copy_.cancelled_at = None
            def run(copy_, guard):
                guard()
                result = copy_.worker["seal_selected_source"](copy_.root, copy_.archive, copy_.selection)
                apk = self.a["read_apk"](copy_.archive, copy_.worker["android_apk_member"])
                guard()
                return {"custody": result, "apk": apk}
            def stopped(copy_): return True
        self.worker = dict(W, seal_selected_source=seal, android_source_copy_class=SyntheticCopy)
        self.adapter = self.a["AndroidAdapter"](self.worker, self.runner, self.valid, PINS, P, 993, self.clock)
        self.selection = {"document": {"version": 2, "owner": owner()}}

    def run_job(self):
        return self.adapter.run(list(self.a["ACTION"]), Path(self.tmp.name), self.selection, "candidate.apk")

    def test_existing_runner_ledger_labels_sealing_and_exact_cleanup(self):
        self.engine.short_writes = True
        response = self.run_job()
        json.dumps(response)  # Uses the existing worker's JSON response contract.
        result = json.loads(response["stdout"])
        self.assertEqual(result["native_execution"], "UNADMITTED")
        self.assertTrue(result["cleaned"])
        self.assertTrue(self.engine.removed)
        self.assertIs(self.runner.docker, self.engine)
        self.assertTrue(all(call[-1] == "c" * 64 for call in self.engine.calls if call[:2] == ["container", "rm"]))
        jobs = self.runner.ledger.jobs()
        self.assertEqual(next(jobs)["state"], "ANDROID_COMPLETE")

    def test_original_peer_dies_before_admission(self):
        self.dead = True
        with self.assertRaises(W["WorkerError"]):
            self.run_job()
        self.assertEqual(self.engine.calls, [])

    def test_f1_absent_or_mismatched_local_image_has_no_reservation_or_create(self):
        for variant in ("absent", "id", "semantics"):
            self.setUp()
            if variant == "absent": self.engine.image_available = False
            if variant == "id": self.engine.local_image_id = "sha256:" + "d" * 64
            if variant == "semantics": self.engine.image_semantics = "wrong"
            with self.subTest(variant=variant), self.assertRaises(self.a["Rejected"]):
                self.run_job()
            self.assertEqual(list(self.runner.ledger.jobs()), [])
            self.assertEqual(self.engine.calls, [["image", "inspect", PINS["image"]]])
    def test_f1_create_always_prohibits_pull_even_after_local_inspect(self):
        self.run_job()
        create = next(c for c in self.engine.calls if c[:2] == ["container", "create"])
        self.assertIn("--pull=never", create)
    def test_f1_image_disappearing_after_check_cannot_trigger_acquisition(self):
        self.engine.drop_after_inspect = True
        with self.assertRaises(self.a["Rejected"]): self.run_job()
        self.assertIsNone(self.engine.info)
        self.assertFalse(any(c[:2] in (["image", "pull"], ["container", "start"]) for c in self.engine.calls))

    def test_caller_race_after_create_cleans_owned_resource_without_start(self):
        self.engine.create_hook = lambda: setattr(self, "dead", True)
        with self.assertRaises(self.a["Rejected"]):
            self.run_job()
        self.assertTrue(self.engine.removed)
        self.assertFalse(any(c[:2] == ["container", "start"] for c in self.engine.calls))

    def test_owner_incarnation_race_after_create(self):
        self.engine.create_hook = lambda: self.current.update(incarnation="new-incarnation")
        with self.assertRaises(self.a["Rejected"]):
            self.run_job()
        self.assertTrue(self.engine.removed)

    def test_changed_image_custody_refuses_cleanup_and_reuse(self):
        self.engine.create_hook = lambda: self.engine.info.update(Image="sha256:" + "d" * 64)
        with self.assertRaisesRegex(self.a["Rejected"], "cleanup_unsettled"):
            self.run_job()
        self.assertFalse(any(c[:2] == ["container", "rm"] for c in self.engine.calls))
        self.assertEqual(next(self.runner.ledger.jobs())["state"], "UNSETTLED")
        with self.assertRaisesRegex(self.a["Rejected"], "reuse_refused"):
            self.run_job()
        another = self.a["AndroidAdapter"](self.worker, self.runner, self.valid, PINS, P, 993, self.clock)
        with self.assertRaises(W["WorkerError"]):
            another.run(list(self.a["ACTION"]), Path(self.tmp.name), self.selection, "candidate.apk")

    def test_forced_cleanup_failure_retains_reservation(self):
        self.engine.fail_remove = True
        with self.assertRaisesRegex(self.a["Rejected"], "cleanup_unsettled"):
            self.run_job()
        self.assertFalse(next(self.runner.ledger.jobs())["cleaned"])

    def test_failed_absence_query_is_not_proof(self):
        self.engine.fail_absence = True
        with self.assertRaisesRegex(self.a["Rejected"], "cleanup_unsettled"):
            self.run_job()

    def test_wrong_receipt_and_unbounded_kernel_reject_after_cleanup(self):
        for mutate in [lambda r: r.update(job_id="wrong"),
                       lambda r: r.update(captured_bytes=True),
                       lambda r: r.update(captured_bytes=8 * 1024**2 + 1),
                       lambda r: r["boundary"]["kernel"].update(**{"cpu.max": "max 100000"}),
                       lambda r: r["boundary"].update(interfaces=["lo", "eth0"])]:
            with self.subTest(mutate=mutate):
                self.setUp()
                self.engine.receipt_hook = mutate
                with self.assertRaises(self.a["Rejected"]):
                    self.run_job()
                self.assertTrue(self.engine.removed)

    def test_timeout_cannot_be_reset_by_engine_call(self):
        self.engine.create_hook = lambda: self.clock.advance(900)
        with self.assertRaises(self.a["Rejected"]):
            self.run_job()
        self.assertFalse(any(c[:2] == ["container", "start"] for c in self.engine.calls))
        self.assertEqual(next(self.runner.ledger.jobs())["state"], "UNSETTLED")

    def test_recovery_hook_preserves_vm_path_and_pending_copy_reservation(self):
        self.assertIsNone(self.a["recover_job"](self.worker, self.runner, {"state": "VM"}, P, self.clock))
        job = self.runner.reserve(owner())
        job["android_pins"], job["android_prepare_pending"] = PINS, True
        self.assertFalse(self.a["recover_job"](self.worker, self.runner, job, P, self.clock))
        self.assertEqual(job["state"], "UNSETTLED")
        self.assertFalse(job["cleaned"])
        self.assertEqual(self.engine.calls, [])

    def test_closed_dispatch_and_pin_schema(self):
        for action in [None, [], ["sh", "-c", "anything"], [self.a["ACTION"][0], "--network", "host"]]:
            with self.subTest(action=action), self.assertRaises(self.a["Rejected"]):
                self.adapter.run(action, None, None, None)
        for record in [dict(PINS, environment={}), dict(PINS, image="latest"), dict(PINS, payload_sha256=None)]:
            with self.subTest(record=record), self.assertRaises(self.a["Rejected"]):
                self.a["pins"](record)

    def test_dispatch_reuses_selected_source_loader_and_refuses_relay_race(self):
        seen = []
        def load(root, path, cwd, bound_owner, command, provenance):
            seen.append((path, bound_owner, command, provenance))
            self.current["ownership_generation"] += 1
            return {"document": {"version": 2, "owner": bound_owner,
                                  "files": [{"path": "candidate.apk", "bytes": len(APK), "sha256": SHA}]}}
        worker = dict(self.worker, load_source_manifest=load)
        with self.assertRaisesRegex(self.a["Rejected"], "selection_caller_changed"):
            self.a["dispatch"](worker, self.runner, self.valid, PINS, P, 993, None, None,
                               [self.a["ACTION"][0], "--source-manifest", "selected.json"], {"source": "synthetic"})
        self.assertEqual(seen[0][2], list(self.a["ACTION"]))
        self.assertEqual(self.engine.calls, [])
        for args in [["sh"], [self.a["ACTION"][0], "--image", "anything"],
                     [self.a["ACTION"][0], "--source-manifest", "x", "extra"]]:
            with self.subTest(args=args), self.assertRaises(self.a["Rejected"]):
                self.a["dispatch"](worker, self.runner, self.valid, PINS, P, 993, None, None, args, {})

    def test_engine_fields_mounts_interfaces_and_sockets_reject(self):
        edits = [lambda x: x["HostConfig"].update(NetworkMode="host"),
                 lambda x: x["HostConfig"].update(MemorySwap=0),
                 lambda x: x["HostConfig"].update(PidsLimit=129),
                 lambda x: x["HostConfig"].update(CapAdd=["SYS_ADMIN"]),
                 lambda x: x["HostConfig"].update(Binds=["/run/docker.sock:/run/docker.sock"]),
                 lambda x: x["HostConfig"].update(SecurityOpt=["seccomp=unconfined"]),
                 lambda x: x["Config"].update(Cmd=["sh"]),
                 lambda x: x["Config"].update(Env=[*self.a["ENV"], "HTTP_PROXY=anything"]),
                 lambda x: x.update(Mounts=[{"Type": "bind", "Destination": "/data"}]),
                 lambda x: x["NetworkSettings"].update(Networks={"bridge": {}})]
        self.a["prove_config"](config(self.a), PINS["image"], 993)
        for edit in edits:
            sample = config(self.a)
            edit(sample)
            with self.subTest(edit=edit), self.assertRaises(self.a["Rejected"]):
                self.a["prove_config"](sample, PINS["image"], 993)

    def test_sealed_archive_apk_custody_and_path_rejections(self):
        archive = Path(self.tmp.name) / "synthetic.tar"
        for entries in [[("candidate.apk", b"wrong")], [("candidate.apk", APK), ("extra", b"unscoped")],
                        [("../candidate.apk", APK)], [("candidate.apk", ("/outside",))]]:
            archive.write_bytes(tar_bytes(entries))
            with self.subTest(entries=entries), self.assertRaises(self.a["Rejected"]):
                self.a["read_apk"](archive, "candidate.apk")
        archive.write_bytes(tar_bytes([("candidate.apk", APK)]))
        self.assertEqual(self.a["read_apk"](archive, "candidate.apk"), APK)


class SyntheticRuntime:
    def __init__(self):
        self.clock, self.events, self.logs, self.boundary = Clock(), [], bytearray(), boundary()
        self.captured = len(PNG)
        self.fail_gate, self.eof_at, self.fail_cleanup, self.advance_at = None, None, False, None
        self.phase_advances = {}
        self.tick = lambda: 1
    def now(self):
        return self.clock()
    def event(self, action):
        self.events.append(action)
        self.tick()
        if action in self.phase_advances:
            self.clock.advance(self.phase_advances[action])
            self.tick()
        if action == self.advance_at:
            self.clock.advance(900)
            self.tick()
        if action == self.eof_at:
            raise E["Rejected"]("caller_eof")
    def gate(self, policy):
        self.event("gate")
        if self.fail_gate is not None:
            policy["check_kernel"](self.fail_gate)
    def receive_apk(self, size, digest):
        self.event("receive")
    def spawn(self, role):
        self.event(role)
    def command(self, role):
        self.event(role)
        return b"1" if role == "boot" else PNG if role == "screenshot" else b""
    def pause(self):
        self.event("pause")
    def cleanup(self):
        self.events.append("cleanup")
        self.clock.advance(self.phase_advances.get("cleanup", 0))
        return not self.fail_cleanup
    def send(self, *args):
        self.event("send")


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        self.rt = SyntheticRuntime()
        self.header = {"version": 1, "action": "android-offline-screen-v1", "owner": owner(),
                       "job_id": "55555555-5555-4555-8555-555555555555", **PINS, **P["INPUT"],
                       "apk_bytes": 1, "origin_ns": 0, "startup_ns": 0}
    def run_job(self):
        return E["supervise"](self.rt, self.header, P, PINS)
    def test_finite_order_checks_before_boot_and_before_app_init(self):
        result = self.run_job()
        self.assertEqual(self.rt.events, ["gate", "receive", "adb", "emulator", "wait", "boot", "gate",
                                         "install", "launch", "screenshot", "cleanup", "send"])
        self.assertEqual(result["native_execution"], "UNADMITTED")
    def test_before_boot_gate_failure_has_no_sdk_effect(self):
        self.rt.fail_gate = dict(kernel(), **{"memory.max": "max"})
        with self.assertRaises(P["Rejected"]):
            self.run_job()
        self.assertEqual(self.rt.events, ["gate", "cleanup"])
    def test_before_init_second_gate_failure_never_installs_or_launches(self):
        original = self.rt.gate
        def gate(policy):
            if self.rt.events.count("gate"):
                raise E["Rejected"]("second gate drift")
            original(policy)
        self.rt.gate = gate
        with self.assertRaises(E["Rejected"]):
            self.run_job()
        self.assertNotIn("install", self.rt.events)
        self.assertNotIn("launch", self.rt.events)
        self.assertIn("cleanup", self.rt.events)
    def test_eof_and_caller_loss_at_every_running_phase_cleanup(self):
        for phase in ("receive", "adb", "emulator", "wait", "boot", "install", "launch", "screenshot"):
            self.rt = SyntheticRuntime()
            self.rt.eof_at = phase
            with self.subTest(phase=phase), self.assertRaises(E["Rejected"]):
                self.run_job()
            self.assertIn("cleanup", self.rt.events)
            self.assertNotIn("send", self.rt.events)
    def test_absolute_deadline_in_running_action_triggers_cleanup(self):
        self.rt.advance_at = "install"
        with self.assertRaises(P["Rejected"]):
            self.run_job()
        self.assertIn("cleanup", self.rt.events)
        self.assertNotIn("send", self.rt.events)
    def test_cleanup_failure_prevents_success_receipt(self):
        self.rt.fail_cleanup = True
        with self.assertRaisesRegex(E["Rejected"], "cleanup_unsettled"):
            self.run_job()
        self.assertNotIn("send", self.rt.events)
    def test_startup_run_and_cleanup_deadlines_are_independently_bounded(self):
        for action, seconds in [("wait", 180), ("install", 600), ("cleanup", 30)]:
            self.rt = SyntheticRuntime()
            self.rt.phase_advances = {action: seconds}
            with self.subTest(action=action), self.assertRaises(P["Rejected"]):
                self.run_job()
            self.assertNotIn("send", self.rt.events)
    def test_unknown_header_fields_shell_and_stale_clock_reject(self):
        for key, value in [("argv", ["sh"]), ("version", True), ("action", "anything"),
                           ("apk_bytes", True), ("startup_ns", 10**20), ("origin_ns", -1)]:
            header = dict(self.header, **{key: value})
            with self.subTest(key=key), self.assertRaises((E["Rejected"], P["Rejected"])):
                E["supervise"](self.rt, header, P, PINS)
        self.assertEqual(self.rt.events, [])
    def test_aggregate_capture_across_channels_and_before_write(self):
        rt = E["LocalRuntime"]()
        rt.captured = E["MAX_CAPTURE"] - 2
        a, b = bytearray(), bytearray()
        rt._capture(b"a", a)
        rt._capture(b"b", b)
        with self.assertRaises(E["Rejected"]):
            rt._capture(b"c", a)
        self.assertEqual((a, b), (b"a", b"b"))


class KernelCollectorTests(unittest.TestCase):
    """Exercise the real collector on in-memory syscall/file substitutes only."""
    def setUp(self):
        self.interfaces, self.extra_fd, self.extra_mount = ["lo"], False, False
        self.values = kernel()
        self.bad_file = None
        self.writable_file = None
        self.dev_size = MC["DEV_BYTES"]
        self.missing_data_flag = None
        case = self
        class MemoryPath:
            def __init__(self, *parts):
                self.path = "/".join(str(p).rstrip("/") for p in parts)
            @property
            def name(self):
                return self.path.rsplit("/", 1)[-1]
            def __truediv__(self, part):
                return MemoryPath(self.path, part)
            def read_text(self):
                if self.path == "/proc/self/status":
                    return "NoNewPrivs: 1\nSeccomp: 2\n" + "".join(k + ": 0\n" for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"))
                if self.path == "/proc/self/attr/current":
                    return "docker-default (enforce)"
                if self.path.startswith("/sys/fs/cgroup/"):
                    return case.values[self.name]
                if self.path == "/proc/self/mountinfo":
                    # Representative engine-generated layout, NOT observed data.
                    rows = ["1 0 0:1 / / ro - overlay root ro", "2 1 0:2 / /scratch rw,nosuid,nodev,noexec - tmpfs tmpfs rw",
                            "3 1 0:3 / /dev/shm rw,nosuid,nodev,noexec - tmpfs shm rw",
                            "4 1 0:4 / /dev/mqueue rw,nosuid,nodev,noexec - mqueue mqueue rw",
                            "5 1 0:5 / /dev rw,nosuid - tmpfs tmpfs rw,size=65536k,mode=755",
                            "6 5 0:6 / /dev/pts rw,nosuid,noexec - devpts devpts rw,gid=5,mode=620,ptmxmode=666",
                            "7 1 0:7 / /proc rw,nosuid,nodev,noexec - proc proc rw",
                            "8 7 0:7 /sys /proc/sys ro,nosuid,nodev,noexec - proc proc rw",
                            "9 1 8:1 /synthetic/hosts /etc/hosts rw - ext4 disk rw",
                            "10 1 8:1 /synthetic/hostname /etc/hostname rw - ext4 disk rw",
                            "11 1 8:1 /synthetic/resolv.conf /etc/resolv.conf rw - ext4 disk rw"]
                    if case.extra_mount:
                        rows.append("12 1 0:8 / /unexpected rw - ext4 disk rw")
                    if case.missing_data_flag:
                        point, flag = case.missing_data_flag
                        rows = [row.replace("," + flag, "") if row.split()[4] == point else row for row in rows]
                    return "\n".join(rows)
                raise AssertionError("unreviewed synthetic read " + self.path)
            def iterdir(self):
                assert self.path == "/sys/class/net"
                return [MemoryPath(name) for name in case.interfaces]
            def is_symlink(self):
                return self.path in ("/tmp", "/run")
            def resolve(self):
                return "/scratch" + self.path
        def info(path):
            mode, uid, gid = 0o40755, 0, 0
            if path == "/scratch": mode, uid, gid = 0o40700, 1000, 1000
            if path in ("/dev/shm", "/dev/mqueue"): mode = 0o41777
            if path in MC["ENGINE_FILES"]: mode = 0o100666 if path == self.bad_file else 0o100644
            return SimpleNamespace(st_mode=mode, st_uid=uid, st_gid=gid, st_size=32)
        fake_os = SimpleNamespace(getpid=lambda: 1, getuid=lambda: 1000, getgid=lambda: 1000, W_OK=2,
                                  access=lambda path, mode: path in ("/scratch", "/dev/shm", self.writable_file),
                                  listdir=lambda path: ["0", "1", "2"] + (["3"] if self.extra_fd else []),
                                  fstat=lambda fd: SimpleNamespace(st_mode=0o140000 if fd == 3 else 0o010000),
                                  stat=info,
                                  statvfs=lambda path: SimpleNamespace(f_blocks=self.dev_size if path == "/dev" else P["WRITABLE_CAPS"][path], f_frsize=1),
                                  readlink=lambda path: path.rsplit("/", 1)[-1] + ":[123]")
        self.globals = E["LocalRuntime"].gate.__globals__
        self.substitutes = {"Path": MemoryPath, "os": fake_os,
                            "resource": SimpleNamespace(RLIMIT_MSGQUEUE=12, RLIMIT_CORE=4, RLIMIT_NOFILE=7,
                                                        getrlimit=lambda key: (128, 128) if key == 7 else (0, 0))}
    def gate(self):
        with patch.dict(self.globals, self.substitutes):
            E["LocalRuntime"](Clock()).gate(P)
    def test_synthetic_kernel_collector_accepts_bounded_private_boundary(self):
        self.gate()
    def test_external_interface_unbounded_kernel_socket_and_extra_mount_reject(self):
        for change in ("interface", "kernel", "socket", "mount"):
            self.setUp()
            if change == "interface": self.interfaces.append("eth0")
            if change == "kernel": self.values["memory.max"] = "max"
            if change == "socket": self.extra_fd = True
            if change == "mount": self.extra_mount = True
            with self.subTest(change=change), self.assertRaises((E["Rejected"], P["Rejected"], ValueError)):
                self.gate()

    def test_f2_engine_files_must_be_effectively_readonly_and_dev_explicitly_bounded(self):
        for variant in ("file_mode", "file_acl", "dev_size"):
            self.setUp()
            if variant == "file_mode": self.bad_file = "/etc/hosts"
            if variant == "file_acl": self.writable_file = "/etc/resolv.conf"
            if variant == "dev_size": self.dev_size += 1
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                self.gate()

    def test_n462_scratch_missing_nodev_rejects(self):
        self.missing_data_flag = ("/scratch", "nodev")
        with self.assertRaisesRegex(ValueError, "data_mount_flags"): self.gate()

    def test_n462_scratch_missing_noexec_rejects(self):
        self.missing_data_flag = ("/scratch", "noexec")
        with self.assertRaisesRegex(ValueError, "data_mount_flags"): self.gate()

    def test_n462_shm_missing_nodev_rejects(self):
        self.missing_data_flag = ("/dev/shm", "nodev")
        with self.assertRaisesRegex(ValueError, "data_mount_flags"): self.gate()

    def test_n462_shm_missing_noexec_rejects(self):
        self.missing_data_flag = ("/dev/shm", "noexec")
        with self.assertRaisesRegex(ValueError, "data_mount_flags"): self.gate()


class ForcedChildCleanupTests(unittest.TestCase):
    def test_real_cleanup_algorithm_signals_only_owned_handles_and_reports_failure(self):
        for stuck in (False, True):
            clock, calls = Clock(), []
            class Child:
                def __init__(self, pid): self.pid, self.dead = pid, False
                def poll(self): return 0 if self.dead else None
            children = {"adb": Child(42), "emulator": Child(43)}
            def killpg(pid, sig):
                calls.append((pid, sig))
                if sig == 9 and not stuck:
                    for child in children.values():
                        if child.pid == pid: child.dead = True
            globals_ = E["LocalRuntime"].cleanup.__globals__
            rt = E["LocalRuntime"](clock)
            rt.tick, rt.children = lambda: 30000, children
            with patch.dict(globals_, {"os": SimpleNamespace(killpg=killpg),
                                       "time": SimpleNamespace(sleep=clock.advance)}):
                self.assertEqual(rt.cleanup(), not stuck)
            self.assertEqual({pid for pid, _ in calls}, {42, 43})
            self.assertLessEqual(clock(), 26 * 10**9)


class SourceCopyTests(unittest.TestCase):
    def test_finite_copy_pipe_framing_and_truncation_on_synthetic_descriptors(self):
        class SyntheticCopy(S["SourceCopy"]):
            def start(self, guard): self.pid, self.pipe, self.pidfd, self.status = 42, 43, 44, 0
            def stopped(self): self.reaped = True; return True
        for size in (len(APK), len(APK) + 1):
            chunks = [json.dumps({"custody": {"sha256": "synthetic"}, "apk_bytes": size}).encode() + b"\n" + APK, b""]
            child = SyntheticCopy(W, None, None, None, Clock())
            globals_ = S["SourceCopy"].run.__globals__
            substitutes = {"os": SimpleNamespace(read=lambda *_: chunks.pop(0), close=lambda _: None),
                           "select": fake_poll_module()}
            with patch.dict(globals_, substitutes):
                if size == len(APK):
                    self.assertEqual(child.run(lambda: None)["apk"], APK)
                else:
                    with self.assertRaises(S["Unsettled"]): child.run(lambda: None)
    def test_blocked_source_producer_is_cancelled_on_original_caller_loss(self):
        class SyntheticCopy(S["SourceCopy"]):
            def start(self, guard): self.pid, self.pipe, self.pidfd = 42, 43, 44
            def stopped(self): return False
            def abort(self): self.cancelled_at = self.clock(); return False
        child = SyntheticCopy({}, None, None, None, Clock())
        count = 0
        def guard():
            nonlocal count
            count += 1
            if count > 1: raise RuntimeError("synthetic peer death")
        globals_ = S["SourceCopy"].run.__globals__
        with patch.dict(globals_, {"os": SimpleNamespace(close=lambda _: None), "select": fake_poll_module()}):
            with self.assertRaisesRegex(RuntimeError, "peer death"):
                child.run(guard)
        self.assertIsNotNone(child.cancelled_at)
        self.assertFalse(child.stopped())
    def test_lost_source_handle_is_not_recoverable_or_reusable(self):
        a = runpy.run_path(str(CANDIDATE / "adapter.py"))
        self.assertFalse(a["recoverable"]({"android_prepare_pending": True}))
        self.assertFalse(a["recoverable"]({}))
        self.assertTrue(a["recoverable"]({"android_prepare_pending": False}))

    def test_f4_exec_passes_only_three_pipes_and_never_runs_preexec_python(self):
        closed, calls, writes = [], [], []
        pairs = iter([(20, 21), (22, 23), (24, 25)])
        process = SimpleNamespace(pid=42, poll=lambda: None)
        def popen(argv, **kwargs):
            calls.append((argv, kwargs))
            return process
        worker = {"__file__": S["WORKER"], "android_apk_member": "candidate.apk",
                  "android_prepare_deadline_ns": 60 * 10**9,
                  "native_file_hash": lambda path: S["HELPER_SHA256"] if str(path).endswith("seal_exec.py") else "d" * 64}
        child = S["SourceCopy"](worker, "/data/tasks/synthetic", "/data/test-workers/synthetic/source.tar", {}, Clock())
        fake_os = SimpleNamespace(O_CLOEXEC=1, pipe2=lambda _: next(pairs), close=closed.append,
            pidfd_open=lambda _: 26, set_blocking=lambda *args: None,
            write=lambda fd, raw: writes.append(bytes(raw)) or len(raw))
        with patch.dict(S["SourceCopy"].start.__globals__, {"os": fake_os, "select": fake_poll_module(),
                         "subprocess": SimpleNamespace(Popen=popen, DEVNULL=-3)}):
            child.start(lambda: None)
        argv, options = calls[0]
        self.assertEqual(argv[:3], ["/usr/bin/python3", "-I", "-B"])
        self.assertTrue(argv[3].endswith("/seal_exec.py"))
        self.assertEqual(options["pass_fds"], (20, 23, 24))
        self.assertIs(options["close_fds"], True)
        self.assertNotIn("preexec_fn", options)
        self.assertEqual(options["env"], {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        self.assertEqual(set(closed), {20, 21, 23, 24})
        self.assertEqual(child.lifetime, 25)
        self.assertEqual(json.loads(b"".join(writes))["deadline_ns"], 60 * 10**9)

    def test_f4_helper_hash_drift_rejects_before_spawn(self):
        worker = {"__file__": S["WORKER"], "native_file_hash": lambda _: "wrong"}
        child = S["SourceCopy"](worker, None, None, None, Clock())
        with patch.dict(S["SourceCopy"].start.__globals__, {"subprocess": SimpleNamespace(Popen=lambda *a, **k: self.fail("spawned"))}):
            with self.assertRaisesRegex(S["Unsettled"], "helper_custody"):
                child.start(lambda: None)

    def test_f4_watchdog_parent_eof_or_absolute_deadline_exits_without_copy(self):
        for expired in (False, True):
            exits = []
            with patch.dict(X["watchdog"].__globals__, {"select": fake_poll_module()}):
                X["watchdog"](24, [0 if expired else 10**12], now=lambda: 1, terminate=exits.append)
            self.assertEqual(exits, [78])

    def test_f4_cancellation_closes_lifetime_and_uses_original_pidfd(self):
        closed, signals, alive = [], [], [True]
        child = S["SourceCopy"]({}, None, None, None, Clock())
        child.pid, child.pidfd, child.lifetime = 42, 26, 25
        child.process = SimpleNamespace(poll=lambda: None if alive[0] else 0)
        def send(fd, sig):
            signals.append((fd, sig)); alive[0] = False
        with patch.dict(S["SourceCopy"].abort.__globals__, {"os": SimpleNamespace(close=closed.append),
             "signal": SimpleNamespace(SIGKILL=9, pidfd_send_signal=send), "select": fake_poll_module()}):
            self.assertTrue(child.abort())
        self.assertEqual(closed, [25])
        self.assertEqual(signals, [(26, 9)])


class SelectionWireTests(unittest.TestCase):
    """Actual supported v2 admission/copy on own temp files; no helper spawn."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="n462-source-")
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.root = base / "task"
        self.root.mkdir(mode=0o700)
        (self.root / ".kandev-test-worker").mkdir(mode=0o700)
        (self.root / "apk").mkdir(mode=0o700)
        (self.root / "apk/candidate.apk").write_bytes(APK)
        self.control = self.root / ".kandev-test-worker/selection.json"
        self.archive = base / "source.tar"
        self.a = runpy.run_path(str(CANDIDATE / "adapter.py"))
        self.a["INPUT"]["apk_sha256"] = SHA
        self.provenance = {key: value * 64 for key, value in (
            ("control_sha256", "a"), ("policy_sha256", "b"), ("selected_policy_sha256", "c"))}
        document = W["build_source_manifest"](self.root, self.root, owner(), list(self.a["ACTION"]),
            ["apk/candidate.apk"], self.provenance)
        self.control.write_text(json.dumps(document))
        self.selection = W["load_source_manifest"](self.root, ".kandev-test-worker/selection.json",
            self.root, owner(), list(self.a["ACTION"]), self.provenance)
        # Same JSON encoding as SourceCopy.start and duplicate-rejecting decode
        # as the helper. A tuple->list roundtrip is the actual regression trigger.
        self.wire = W["decode"](json.dumps(self.selection, sort_keys=True, separators=(",", ":")).encode())
        self.assertIs(type(self.selection["identity"]), tuple)
        self.assertIs(type(self.wire["identity"]), list)

    def selected_copy(self, wire=None):
        return X["selected_copy"](W, self.a, self.root, self.archive,
            self.wire if wire is None else wire, "apk/candidate.apk")

    def test_n462_real_v2_json_helper_copy_succeeds(self):
        custody, apk = self.selected_copy()
        self.assertEqual(apk, APK)
        self.assertEqual(custody["source_scope"], W["SELECTED_SCOPE"])
        self.assertEqual(custody["selection_manifest_sha256"], self.selection["sha256"])
        with tarfile.open(self.archive) as archive:
            self.assertEqual(archive.getnames(), ["apk", "apk/candidate.apk"])
            self.assertEqual(archive.extractfile("apk/candidate.apk").read(), APK)
        self.assertEqual(hashlib.sha256(self.archive.read_bytes()).hexdigest(), custody["sha256"])

    def test_n462_control_identity_drift_rejects_even_when_bytes_identical(self):
        info = self.control.stat()
        os.utime(self.control, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
        with self.assertRaisesRegex(ValueError, "copy_selection_changed"):
            self.selected_copy()
        self.assertFalse(self.archive.exists())

    def test_n462_control_drift_between_readmission_and_actual_copy_rejects(self):
        def drift_then_copy(root, destination, selection):
            info = self.control.stat()
            os.utime(self.control, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
            return W["seal_selected_source"](root, destination, selection)
        worker = dict(W, seal_selected_source=drift_then_copy)
        with self.assertRaises(W["WorkerError"]):
            X["selected_copy"](worker, self.a, self.root, self.archive, self.wire, "apk/candidate.apk")
        self.assertFalse(self.archive.exists())

    def test_n462_control_content_drift_rejects(self):
        self.control.write_text(self.control.read_text() + " ")
        with self.assertRaisesRegex(ValueError, "copy_selection_changed"):
            self.selected_copy()
        self.assertFalse(self.archive.exists())

    def test_n462_selected_file_and_ancestor_drift_reject(self):
        for variant in ("file", "ancestor"):
            with self.subTest(variant=variant):
                if variant == "file":
                    (self.root / "apk/candidate.apk").write_bytes(b"changed")
                else:
                    # Restore bytes; identity still differs and must also reject.
                    (self.root / "apk").rename(self.root / "old-apk")
                    (self.root / "apk").mkdir()
                    (self.root / "apk/candidate.apk").write_bytes(APK)
                with self.assertRaises(W["WorkerError"]): self.selected_copy()
                self.assertFalse(self.archive.exists())

    def test_n462_complete_decoded_schema_rejects_malformed_fields(self):
        mutations = [lambda s: s.update(extra=True),
            lambda s: s.update(identity=[True] + s["identity"][1:]),
            lambda s: s["document"].update(extra=True),
            lambda s: s["document"]["files"][0].update(extra=True),
            lambda s: s["document"]["files"][0].update(identity=[True] * 9),
            lambda s: s["document"]["ancestors"][0].update(identity=[1] * 4),
            lambda s: s["control_ancestors"].update({".kandev-test-worker": [True] * 5}),
            lambda s: s["document"].update(cwd="../escape"),
            lambda s: s["document"]["owner"].update(session_id="other"),
            lambda s: s["document"].update(argv_sha256="0" * 64),
            lambda s: s["document"].update(policy_sha256="0" * 64),
            lambda s: s.update(path="../control")]
        for mutate in mutations:
            wire = copy.deepcopy(self.wire)
            mutate(wire)
            with self.subTest(mutate=mutate), self.assertRaises((ValueError, W["WorkerError"])):
                self.selected_copy(wire)
            self.assertFalse(self.archive.exists())


def fake_poll_module():
    class Poll:
        def register(self, *args): pass
        def poll(self, *args): return [(43, 1)]
    return SimpleNamespace(poll=Poll, POLLIN=1, POLLOUT=4, POLLERR=8, POLLHUP=16)


def elf_fixture(interpreter="/lib64/ld-linux-x86-64.so.2", machine=62, versions=(b"2.34",)):
    raw = bytearray(256)
    raw[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", raw, 18, machine)
    struct.pack_into("<Q", raw, 32, 64)
    struct.pack_into("<HH", raw, 54, 56, 1)
    if interpreter is not None:
        path = interpreter.encode() + b"\0"
        struct.pack_into("<I", raw, 64, 3)
        struct.pack_into("<Q", raw, 72, 128)
        struct.pack_into("<Q", raw, 96, len(path))
        raw[128:128 + len(path)] = path
    return bytes(raw) + b"".join(b"\0GLIBC_" + v + b"\0" for v in versions)


def material_fixture():
    def package(path, revision, details=""):
        a, b, c = revision.split(".")
        return (f'<repository><localPackage path="{path}"><revision><major>{a}</major><minor>{b}</minor><micro>{c}</micro></revision>{details}</localPackage></repository>').encode()
    root = {"os": "linux", "architecture": "amd64", "libc": "glibc", "libc_version": [2, 36],
            "libc_path": "/usr/lib/x86_64-linux-gnu/libc.so.6", "elf_interpreter": "/lib64/ld-linux-x86-64.so.2",
            "python_implementation": "CPython", "python_version": [3, 11, 9]}
    return {
        "rootfs.tar": [("tmp", ("/scratch/tmp",)), ("run", ("/scratch/run",)),
                       ("usr/bin/python3", ("python3.11",)), ("usr/bin/python3.11", elf_fixture()),
                       ("usr/lib/x86_64-linux-gnu/libc.so.6", elf_fixture(None)),
                       ("lib64/ld-linux-x86-64.so.2", elf_fixture(None)),
                       ("etc/kandev-android-rootfs.json", json.dumps(root).encode())],
        "emulator.tar": [("emulator/emulator", elf_fixture()),
                         ("emulator/source.properties", b"Pkg.Revision=35.6.11\nPkg.BuildId=13610412\n"),
                         ("emulator/package.xml", package("emulator", "35.6.11"))],
        "platform-tools.tar": [("platform-tools/adb", elf_fixture()),
                               ("platform-tools/source.properties", b"Pkg.Revision=36.0.0\n"),
                               ("platform-tools/package.xml", package("platform-tools", "36.0.0"))],
        "system-image.tar": [("system.img", b"synthetic"), ("userdata.img", b"synthetic-blank"),
                             ("source.properties", b"AndroidVersion.ApiLevel=35\nSystemImage.Abi=x86_64\nSystemImage.TagId=default\n"),
                             ("package.xml", package("system-images;android-35;default;x86_64", "1.0.0", '<type-details><api-level>35</api-level><abi>x86_64</abi><tag><id>default</id></tag></type-details>')),
                             ("build.prop", b"ro.build.version.sdk=35\nro.product.cpu.abi=x86_64\n")],
    }


class ProvisionTests(unittest.TestCase):
    def test_delivered_material_lock_pins_sources_but_cannot_build_unreviewed_inputs(self):
        lock = json.loads((CANDIDATE / "inputs.lock.json").read_text())
        for name, digest in lock["sources"].items():
            self.assertEqual(hashlib.sha256((REPO / name).read_bytes()).hexdigest(), digest)
        self.assertTrue(all(value is None for value in lock["artifacts"].values()))
        self.assertIsNone(lock["builder_sha256"])
        with self.assertRaises(B["MissingPin"]): B["validate"](lock)
    def test_missing_real_artifact_pins_fail_before_staging(self):
        lock = {"version": 1, "architecture": "linux/amd64", "artifacts": dict.fromkeys(B["ARTIFACTS"]),
                "sources": {key: "a" * 64 for key in B["SOURCES"]},
                "binaries": {key: "a" * 64 for key in B["BINARY_PATHS"]}, "builder_sha256": None,
                "semantics": copy.deepcopy(M["EXPECTED"])}
        with self.assertRaisesRegex(B["MissingPin"], "MISSING_OR_INVALID_PIN"):
            B["validate"](lock)
    def test_reproducible_context_from_complete_synthetic_pins_no_oci_claim(self):
        with tempfile.TemporaryDirectory(prefix="android-n452-build-fixture-") as folder:
            parent = Path(folder)
            artifacts = material_fixture()
            for name, entries in artifacts.items():
                (parent / name).write_bytes(tar_bytes(entries))
            lock = {"version": 1, "architecture": "linux/amd64",
                    "builder_sha256": "e" * 64,
                    "semantics": copy.deepcopy(M["EXPECTED"]),
                    "artifacts": {name: hashlib.sha256((parent / name).read_bytes()).hexdigest() for name in artifacts},
                    "sources": {name: hashlib.sha256((REPO / name).read_bytes()).hexdigest() for name in B["SOURCES"]},
                    "binaries": {name: hashlib.sha256(b"synthetic-blank" if name.endswith("userdata.img") else elf_fixture()).hexdigest()
                                 for name in B["BINARY_PATHS"]}}
            first = B["stage"](REPO, parent, parent / "one", lock)
            second = B["stage"](REPO, parent, parent / "two", lock)
            self.assertEqual(first, second)
            self.assertEqual((parent / "one/rootfs.tar").read_bytes(), (parent / "two/rootfs.tar").read_bytes())
            self.assertIsNone(first["oci_digest"])
            self.assertEqual(first["native_execution"], "UNADMITTED")
            self.assertEqual((parent / "one/.dockerignore").read_text(), "**\n!Dockerfile\n!rootfs.tar\n")
            (parent / "emulator.tar").write_bytes(b"changed")
            with self.assertRaisesRegex(B["MissingPin"], "artifact_changed"):
                B["stage"](REPO, parent, parent / "three", lock)
    def test_archive_paths_types_setid_and_external_links_reject(self):
        for name in ("../escape", "/absolute", "a/../b"):
            with self.subTest(name=name), self.assertRaises(B["MissingPin"]):
                B["check_member"](tarfile.TarInfo(name))
        for kind in (tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.CHRTYPE):
            info = tarfile.TarInfo("safe")
            info.type = kind
            with self.subTest(kind=kind), self.assertRaises(B["MissingPin"]):
                B["check_member"](info)
        info = tarfile.TarInfo("safe")
        info.mode = 0o4755
        with self.assertRaises(B["MissingPin"]):
            B["check_member"](info)


class SemanticPinTests(unittest.TestCase):
    def material(self):
        files = {}
        for archive, entries in material_fixture().items():
            prefix = B["PREFIX"][B["ARTIFACTS"].index(archive)]
            for name, data in entries:
                if not isinstance(data, tuple):
                    files[str(Path(prefix) / name)] = data
        files["usr/bin/python3"] = files["usr/bin/python3.11"]
        return files
    def test_f3_semantic_metadata_and_binary_contract_accepts_only_selected_materials(self):
        files = self.material()
        root = M["validate_materials"](files.__getitem__)
        self.assertEqual(root["libc"], "glibc")
        bad = [
            ("opt/android/emulator/source.properties", b"Pkg.Revision=35.6.12\nPkg.BuildId=13610412\n", "sdk_revision"),
            ("opt/android/emulator/source.properties", b"Pkg.Revision=35.6.11\nPkg.BuildId=99999999\n", "emulator_build"),
            ("opt/android/platform-tools/source.properties", b"Pkg.Revision=37.0.0\n", "sdk_revision"),
            ("opt/android/system-image/source.properties", b"AndroidVersion.ApiLevel=36\nSystemImage.Abi=x86_64\nSystemImage.TagId=default\n", "system_image_properties"),
            ("opt/android/system-image/build.prop", b"ro.build.version.sdk=35\nro.product.cpu.abi=arm64-v8a\n", "system_image_build"),
            ("opt/android/emulator/emulator", elf_fixture(machine=183), "elf_machine"),
            ("opt/android/platform-tools/adb", elf_fixture("/lib/ld-musl-x86_64.so.1"), "elf_interp"),
            ("usr/lib/x86_64-linux-gnu/libc.so.6", elf_fixture(None, versions=(b"2.17",)), "glibc_symbol_versions"),
        ]
        for path, raw, reason in bad:
            values = dict(files, **{path: raw})
            with self.subTest(path=path, reason=reason), self.assertRaisesRegex(ValueError, reason):
                M["validate_materials"](values.__getitem__)
        for key, value in [("libc", "musl"), ("architecture", "arm64"), ("python_version", [3, 10, 9]),
                           ("libc_version", [2, 17])]:
            values = dict(files)
            root = json.loads(values["etc/kandev-android-rootfs.json"])
            root[key] = value
            values["etc/kandev-android-rootfs.json"] = json.dumps(root).encode()
            with self.subTest(rootfs=key), self.assertRaises(ValueError):
                M["validate_materials"](values.__getitem__)
    def test_f3_lock_semantics_and_package_metadata_cannot_silently_substitute(self):
        selected = copy.deepcopy(M["EXPECTED"])
        selected["emulator"]["revision"] = "37.3.10"
        with self.assertRaisesRegex(ValueError, "material_semantics_changed"):
            M["check"](selected)
        files = self.material()
        files["opt/android/platform-tools/package.xml"] = files["opt/android/platform-tools/package.xml"].replace(b"36", b"37")
        with self.assertRaisesRegex(ValueError, "package_revision"):
            M["validate_materials"](files.__getitem__)


if __name__ == "__main__":
    unittest.main()
