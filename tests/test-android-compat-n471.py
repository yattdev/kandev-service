"""Stdlib own-temp mechanics and synthetic rejection fixtures; no SDK/engine."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
import errno
import signal
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
NEW = ROOT / "candidates/android-compat-n471"
C = runpy.run_path(str(NEW / "contract.py"))
A = runpy.run_path(str(NEW / "accounting.py"))
P = runpy.run_path(str(NEW / "pipeline.py"))
D = runpy.run_path(str(NEW / "candidate.py"))
W = runpy.run_path(str(ROOT / "scripts/kandev-test-worker.py"))
F = runpy.run_path(str(ROOT / "tests/compat_fixture_support.py"))
MIB, GIB = 1024**2, 1024**3
APK = b"authored-inert-no-app-fixture"
SHA = hashlib.sha256(APK).hexdigest()


def owner():
    return {**{k: str(uuid.uuid4()) for k in ("task_id", "session_id", "workspace_id", "incarnation", "environment_id", "execution_id")}, "ownership_generation": 1}


def contract():
    v = json.loads((NEW / "inputs.draft.json").read_text())
    v["materials"] = {k: x or "a" * 64 for k, x in v["materials"].items()}
    v["proofs"] = {k: "b" * 64 for k in v["proofs"]}
    return v


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def free_sample():
    return {"mount_id": "fixture-mount", "epoch": 1, "at_ns": 1_000_000_000,
            "f_blocks": (15 * GIB // 2) // 4096, "f_bfree": (15 * GIB // 2) // 4096,
            "f_bavail": (15 * GIB // 2) // 4096, "f_frsize": 4096, "early_bytes": 0}


def joint():
    planes = {k: {"identity": k + "-fixture", "ram": 32 * MIB, "swap": 0, "pids": 1,
                  "quota": 1000, "period": 100000} for k in A["PLANES"]}
    planes["oci"].update(ram=3 * GIB, pids=16, quota=150000)
    return {"planes": planes, "guest_bytes": 2 * GIB, "tmpfs_allocated": 256 * MIB,
            "at_ns": 1_000_000_000, "now_ns": 1_000_000_001}


class ContractTests(unittest.TestCase):
    def test_static_fixture_never_admits(self):
        v = contract(); r = C["check_contract"](v, v["sources"])
        self.assertTrue(r["review_only"]); self.assertFalse(r["launch_authorized"])
        with self.assertRaises(ValueError): C["require_native_boundary"]()
        with self.assertRaises(ValueError): C["provision_review"](v, v["sources"])

    def test_actual_draft_incomplete_and_unknown(self):
        v = json.loads((NEW / "inputs.draft.json").read_text())
        self.assertIsNone(v["materials"]["rootfs.tar"])
        self.assertIsNone(v["proofs"]["source_binding"])
        with self.assertRaises(ValueError): C["check_contract"](v, v["sources"])

    def test_mixed_version_profile_data_and_B_reject(self):
        variants = [lambda v: v.update(version=1), lambda v: v["profile"].update(userdata_logical=2*GIB),
            lambda v: v["profile"].update(scratch=7*GIB), lambda v: v["semantics"].update(mode="generated-empty-image-v1"),
            lambda v: v["semantics"].update(initial_userdata="userdata.img"), lambda v: v["semantics"].update(revision=1),
            lambda v: v["materials"].update(**{"emulator.tar": "c"*64}), lambda v: v.update(launch_authorized=True)]
        for change in variants:
            v = contract(); change(v)
            with self.subTest(change=change), self.assertRaises(ValueError): C["check_contract"](v, v["sources"])

    def test_null_proofs_unknown_boolean_and_caller_paths_reject(self):
        for value in (None, "UNKNOWN", True, "0"*64):
            v=contract();v["proofs"]["kernel_planes"]=value
            with self.subTest(value=value), self.assertRaises(ValueError):C["check_contract"](v,v["sources"])
        v=contract();v["profile"]["caller_path"]="untrusted"
        with self.assertRaises(ValueError):C["check_contract"](v,v["sources"])

    def test_duplicate_keys_every_wire(self):
        for value in (b'{"version":2,"version":2}',b'{"nested":{"x":1,"x":2}}'):
            with self.assertRaises(ValueError): C["decode"](value)
        with self.assertRaises(ValueError):C["decode"](b'{}'*(C["MAX_RECORD"]+1))

    def test_dispatch_refuses_before_reservation_even_with_filled_fixture(self):
        v=contract();calls=[];scope=owner()
        worker={"selected_path":lambda *a,**kw:calls.append("path"),"reserve":lambda *a:self.fail("reservation"),
                "load_source_manifest":lambda *a:self.fail("copy")}
        with self.assertRaisesRegex(ValueError,"UNIMPLEMENTED_TRUSTED"):
            D["dispatch"](worker,lambda:{"owner":scope},raw([C["ACTION"],"--source-manifest","control.json"]),None,None,SHA,v,v["sources"])
        self.assertEqual(calls,["path"])

    def test_dispatch_forbidden_app_opcodes_and_caps(self):
        v=contract()
        for opcode in ("install","launch","monkey","screenshot","shell","endpoint","android-offline-screen-v1"):
            with self.subTest(opcode=opcode),self.assertRaisesRegex(ValueError,"closed_compat"):
                D["dispatch"]({},lambda:self.fail("auth reached"),raw([opcode,"--source-manifest","a"]),None,None,SHA,v,v["sources"])
        with self.assertRaises(ValueError):D["dispatch"]({},lambda:None,raw({"action":C["ACTION"],"caps":{}}),None,None,SHA,v,v["sources"])

    def test_original_peer_race_rejects(self):
        v=contract();first=owner();second=owner();seq=iter([first,second])
        with self.assertRaisesRegex(ValueError,"original_peer_changed"):
            D["dispatch"]({"selected_path":lambda *a,**k:None},lambda:{"owner":next(seq)},raw([C["ACTION"],"--source-manifest","control.json"]),None,None,SHA,v,v["sources"])

    def test_every_CLI_default_refuses(self):
        resources=F["Fixtures"](P);self.addCleanup(resources.close)
        for name in ("contract.py","accounting.py","pipeline.py","candidate.py"):
            code,out,err=resources.run_refusal_cli(name)
            self.assertNotEqual(code,0);self.assertIn(b"UNADMITTED",err)


class AccountingTests(unittest.TestCase):
    def test_capacity_witness_and_8GiB_refusal(self):
        v={"scratch":15*GIB//2,"shm":64*MIB,"dev":64*MIB,"external":64*MIB}
        self.assertFalse(A["capacities"](v)["launch_authorized"])
        for k in v:
            bad=dict(v);bad[k]+=GIB
            with self.subTest(k=k),self.assertRaises(ValueError):A["capacities"](bad)
        with self.assertRaises(ValueError):A["capacities"]({"scratch":8*GIB})

    def test_logical_and_allocated_are_independent(self):
        l=A["AllocationLedger"]();l.charge("raw-fd","raw",6*GIB,32*MIB)
        with self.assertRaises(ValueError):l.charge("qcow-fd","qcow",6*GIB,6*GIB)
        with self.assertRaises(ValueError):l.charge("larger","qcow",6*GIB+1,0)
        self.assertEqual(len(l.entries),1)

    def test_two_copies_stay_charged_third_rejects(self):
        l=A["AllocationLedger"]();l.charge("a","raw",6*GIB,128*MIB);l.charge("b","qcow",6*GIB,128*MIB)
        with self.assertRaisesRegex(ValueError,"simultaneous_logical"):l.charge("c","final",6*GIB,128*MIB)
        self.assertEqual(len(l.entries),2)
        with self.assertRaisesRegex(ValueError,"AUTHENTICATED_DISPOSITION"):l.acknowledge_disposition("a",True)

    def test_dense_and_duplicate_handle_role_reject(self):
        l=A["AllocationLedger"]()
        with self.assertRaises(ValueError):l.charge("a","raw",6*GIB,6*GIB)
        l.charge("a","raw",6*GIB,512)
        with self.assertRaises(ValueError):l.charge("a","raw",1,0)
        with self.assertRaises(ValueError):l.charge("b","raw",1,0)

    def test_source_tar_and_controller_overlap(self):
        l=A["AllocationLedger"]()
        with self.assertRaisesRegex(ValueError,"external_overlap"):l.charge("a","source_tar",GIB,GIB)
        l.charge("a","source_tar",1024,1024)
        with self.assertRaisesRegex(ValueError,"source_tar_retained"):l.before_sdk()
        with self.assertRaises(ValueError):l.charge("b","controller",64*MIB,64*MIB)

    def test_block_and_role_undercount_falsepasses_reject(self):
        l=A["AllocationLedger"]()
        for role,logical,allocated in [("apk",33*MIB,0),("shm",64*MIB,65*MIB),("other",1,1),("unknown",0,0)]:
            with self.subTest(role=role),self.assertRaises(ValueError):l.charge(role,role,logical,allocated)

    def test_joint_disjoint_coverage_and_tmpfs_inclusion(self):
        s=joint();self.assertFalse(A["joint_resources"](s)["launch_authorized"])
        for missing in A["PLANES"]-{"oci"}:
            v=copy.deepcopy(s);del v["planes"][missing]
            with self.subTest(missing=missing),self.assertRaisesRegex(ValueError,"coverage"):A["joint_resources"](v)
        s["tmpfs_allocated"]=2*GIB
        with self.assertRaisesRegex(ValueError,"omitted"):A["joint_resources"](s)

    def test_joint_duplicate_plane_identity_rejects(self):
        s=joint();s["planes"]["controller"]["identity"]=s["planes"]["oci"]["identity"]
        with self.assertRaisesRegex(ValueError,"identity"):A["joint_resources"](s)

    def test_missing_logical_or_allocated_counter_never_defaults(self):
        ledger=A["AllocationLedger"]()
        with self.assertRaises(TypeError):ledger.charge("x","raw",6*GIB)
        with self.assertRaises(ValueError):ledger.charge("x","raw",6*GIB,None)

    def test_joint_RAM_CPU_swap_PIDs_and_stale_fail(self):
        for key,value in [("ram",4*GIB),("quota",200000),("swap",1),("pids",128),("period",0)]:
            s=joint();s["planes"]["controller"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):A["joint_resources"](s)
        s=joint();s["now_ns"]+=100_000_001
        with self.assertRaises(ValueError):A["joint_resources"](s)

    def test_free_real_available_fields_required(self):
        s=free_sample();self.assertFalse(A["free_space"](s,s,s["at_ns"])["launch_authorized"])
        for key in ("f_bavail","f_frsize","mount_id","early_bytes"):
            v=dict(s);del v[key]
            with self.subTest(key=key),self.assertRaises(ValueError):A["free_space"](s,v,s["at_ns"])
        with self.assertRaises(ValueError):A["free_space"](s,None,s["at_ns"])

    def test_free_threshold_rounding_reserve_and_unaccounted_writes(self):
        s=free_sample();need=(6*(6*GIB)+4)//5
        v=dict(s,f_bavail=(need+32*MIB-1)//4096)
        with self.assertRaises(ValueError):A["free_space"](v,v,v["at_ns"])
        v=dict(s,f_bavail=s["f_bavail"]-100)
        with self.assertRaisesRegex(ValueError,"race"):A["free_space"](s,v,v["at_ns"])
        v=dict(s,early_bytes=32*MIB+1)
        with self.assertRaises(ValueError):A["free_space"](s,v,v["at_ns"])

    def test_free_stale_geometry_identity_and_regression(self):
        s=free_sample()
        for field,value in [("epoch",2),("mount_id","different"),("f_blocks",s["f_blocks"]-1),("at_ns",s["at_ns"]-1),("early_bytes",True)]:
            v=dict(s);v[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):A["free_space"](s,v,s["at_ns"])
        with self.assertRaises(ValueError):A["free_space"](s,s,s["at_ns"]+100_000_001)


class Fixture:
    def __init__(self, test, payload=APK):
        tmp=tempfile.TemporaryDirectory(prefix="n471-own-");test.addCleanup(tmp.cleanup);self.base=Path(tmp.name)
        self.root=self.base/"selected";self.root.mkdir(mode=0o700)
        (self.root/"payload").mkdir();(self.root/"payload/app.apk").write_bytes(payload)
        (self.root/".kandev-test-worker").mkdir(mode=0o700)
        self.job=self.base/"job";self.job.mkdir(mode=0o700);self.archive=self.job/"source.tar"
        self.owner=owner();self.sha=hashlib.sha256(payload).hexdigest();self.payload=payload;self.member="payload/app.apk"
        provenance={k:"a"*64 for k in ("control_sha256","policy_sha256","selected_policy_sha256")}
        doc=W["build_source_manifest"](self.root,self.root,self.owner,[C["ACTION"]],[self.member],provenance)
        self.control=self.root/".kandev-test-worker/selection.json";self.control.write_bytes(raw(doc))
        self.selection=W["load_source_manifest"](self.root,".kandev-test-worker/selection.json",self.root,self.owner,[C["ACTION"]],provenance)
    def encode(self):return P["encode_copy"](self.selection,self.owner,self.sha,self.member)
    def copy(self, record=None):return P["copy_selected"](W,self.root,self.archive,self.encode() if record is None else record,self.owner,self.sha)
    def header(self,size=None):return raw({"version":2,"action":C["ACTION"],"generation":C["PROFILE"]["generation"],"owner":self.owner,"apk_bytes":len(self.payload) if size is None else size,"apk_sha256":self.sha})


class PipelineTests(unittest.TestCase):
    def test_real_v2_JSON_helper_copier_header_stream_receive(self):
        f=Fixture(self);record=f.encode();decoded=P["decode_copy"](record,f.owner,f.sha)
        self.assertIs(type(decoded["selection"]["identity"]),list)
        custody,apk=f.copy(record);self.assertEqual(apk,APK)
        self.assertEqual(custody["source_scope"],W["SELECTED_SCOPE"])
        sink=io.BytesIO();r=P["receive_chunks"](f.header(),[apk],sink,f.owner,f.sha,lambda:None)
        self.assertEqual(sink.getvalue(),APK);self.assertFalse(r["launch_authorized"])

    def test_exact32MiB_actual_copy_and_stream_boundary(self):
        f=Fixture(self,b"x"*(32*MIB));custody,apk=f.copy()
        self.assertEqual(len(apk),32*MIB)
        sink=io.BytesIO();chunks=(apk[n:n+65536] for n in range(0,len(apk),65536))
        P["receive_chunks"](f.header(),chunks,sink,f.owner,f.sha,lambda:None)
        self.assertEqual(hashlib.sha256(sink.getvalue()).hexdigest(),f.sha)

    def test_actual_over32MiB_rejects_before_copy(self):
        f=Fixture(self,b"x"*(32*MIB+1))
        with self.assertRaisesRegex(ValueError,"32MiB"):f.copy()
        self.assertFalse(f.archive.exists())

    def test_zero_two_mismatch_selection_at_serialized_helper(self):
        f=Fixture(self);original=json.loads(f.encode())
        for change in [lambda r:r["selection"]["document"].update(files=[]),
            lambda r:r["selection"]["document"]["files"].append(copy.deepcopy(r["selection"]["document"]["files"][0])),
            lambda r:r["selection"]["document"]["files"][0].update(bytes=0),
            lambda r:r["selection"]["document"]["files"][0].update(bytes=32*MIB+1),
            lambda r:r["selection"]["document"]["files"][0].update(sha256="b"*64),
            lambda r:r.update(owner=owner())]:
            v=copy.deepcopy(original);change(v)
            with self.subTest(change=change),self.assertRaises(ValueError):f.copy(raw(v))
            self.assertFalse(f.archive.exists())

    def test_real_control_identity_byte_and_ancestor_drift(self):
        for mode in ("identity","bytes","ancestor"):
            f=Fixture(self);wire=f.encode()
            if mode=="identity":
                i=f.control.stat();os.utime(f.control,ns=(i.st_atime_ns,i.st_mtime_ns+1000000))
            if mode=="bytes":f.control.write_bytes(f.control.read_bytes()+b" ")
            if mode=="ancestor":
                (f.root/"payload").rename(f.root/"old-payload");(f.root/"payload").mkdir();(f.root/f.member).write_bytes(APK)
            with self.subTest(mode=mode),self.assertRaises((ValueError,W["WorkerError"])):f.copy(wire)
            self.assertFalse(f.archive.exists())

    def test_header_mismatch_zero_overcap_and_unknown_fields(self):
        f=Fixture(self)
        for size in (0,32*MIB+1,True):
            with self.subTest(size=size),self.assertRaises(ValueError):P["header"](f.header(size),f.owner,f.sha)
        v=json.loads(f.header());v["action"]="install"
        with self.assertRaises(ValueError):P["header"](raw(v),f.owner,f.sha)
        v=json.loads(f.header());v["caps"]={}
        with self.assertRaises(ValueError):P["header"](raw(v),f.owner,f.sha)

    def test_receive_eof_extra_hash_and_peer_death(self):
        f=Fixture(self)
        for chunks in ([APK[:-1]],[APK+b"x"],[b"x"*len(APK)],[]):
            with self.subTest(chunks=chunks),self.assertRaises(ValueError):P["receive_chunks"](f.header(),chunks,io.BytesIO(),f.owner,f.sha,lambda:None)
        def died():raise RuntimeError("original peer died")
        with self.assertRaisesRegex(RuntimeError,"peer died"):P["receive_chunks"](f.header(),[APK],io.BytesIO(),f.owner,f.sha,died)

    def test_short_sink_rejects_and_does_not_report_success(self):
        f=Fixture(self)
        class Short:
            def write(self,b):return len(b)-1
        with self.assertRaisesRegex(ValueError,"short_write"):P["receive_chunks"](f.header(),[APK],Short(),f.owner,f.sha,lambda:None)


class DispositionTests(unittest.TestCase):
    def setUp(self):
        self.f=Fixture(self);self.custody,_=self.f.copy()
        self.resources=F["Fixtures"](P)
        # Registered BEFORE every child/FD/Producer/archive allocation.
        self.addCleanup(self.resources.close)
        self.child=self.resources.spawn_waiter()
        self.producer=self.resources.producer(self.child)
        self.artifact=self.resources.archive(self.f.job,self.custody["sha256"])
    def stop(self):
        self.child.stdin.write(b"x");self.child.stdin.close();self.child.wait(timeout=2)
    def test_real_child_pidfd_stopped_and_exact_inode_disposition(self):
        self.assertFalse(self.producer.stopped());self.stop();self.assertTrue(self.producer.stopped())
        r=self.artifact.dispose_mechanical(self.producer);self.assertFalse(r["launch_authorized"])
        self.assertFalse(self.f.archive.exists());self.assertTrue((self.f.root/self.f.member).exists())
    def test_running_or_boolean_producer_refuses(self):
        for value in (self.producer,True,{"stopped":True}):
            with self.assertRaises(ValueError):self.artifact.dispose_mechanical(value)
        self.assertTrue(self.f.archive.exists())
    def test_replaced_inode_refuses_to_unlink_replacement(self):
        self.stop();self.f.archive.rename(self.f.job/"old.tar");self.f.archive.write_bytes(b"replacement")
        with self.assertRaisesRegex(ValueError,"inode_drift"):self.artifact.dispose_mechanical(self.producer)
        self.assertEqual(self.f.archive.read_bytes(),b"replacement")
    def test_fd_content_or_mode_drift_refuses(self):
        self.stop();os.chmod(self.f.archive,0o644)
        with self.assertRaises(ValueError):self.artifact.dispose_mechanical(self.producer)
    def test_symlink_parent_or_archive_refuses(self):
        self.artifact.close();self.f.archive.unlink();self.f.archive.symlink_to(self.f.root/self.f.member)
        with self.assertRaises((ValueError,OSError)):self.resources.archive(self.f.job,self.custody["sha256"])
    def test_all_owned_descriptors_close_on_exec(self):
        self.assertFalse(os.get_inheritable(self.producer.pidfd))
        self.assertFalse(os.get_inheritable(self.artifact.fd))
        self.assertFalse(os.get_inheritable(self.artifact.dirfd))

    def test_expired_cancel_never_reports_verified_cleanup(self):
        self.assertFalse(self.producer.cancel(time.monotonic_ns()-1))

    def test_actual_child_cancellation_uses_exact_pidfd(self):
        self.assertTrue(self.producer.cancel(time.monotonic_ns()+2_000_000_000))
        self.assertIsNotNone(self.child.poll());self.assertTrue(self.f.archive.exists())


class PrerequisiteAndCleanupTests(unittest.TestCase):
    def resources(self):
        r=F["Fixtures"](P);self.addCleanup(r.close);return r

    def test_missing_api_refuses_before_Popen(self):
        for obj,name in [(P["os"],"pidfd_open"),(P["signal"],"pidfd_send_signal")]:
            r=self.resources()
            with patch.object(obj,name,None),patch.object(subprocess,"Popen",side_effect=AssertionError("child allocated")):
                with self.assertRaisesRegex(ValueError,"PIDFD_PREREQUISITE_MISSING_API"):r.spawn_waiter()
            self.assertEqual(r.children,[])

    def test_ENOSYS_EPERM_prerequisite_refuses_before_Popen(self):
        for number in (errno.ENOSYS,errno.EPERM):
            r=self.resources()
            with patch.object(P["os"],"pidfd_open",side_effect=OSError(number,"injected prerequisite")),patch.object(subprocess,"Popen",side_effect=AssertionError("child allocated")):
                with self.assertRaisesRegex(ValueError,"PIDFD_PREREQUISITE_ERRNO"):r.spawn_waiter()
            self.assertEqual(r.children,[])

    def test_child_pidfd_open_failure_waits_original_Popen(self):
        r=self.resources();child=r.spawn_waiter()
        with patch.object(P["os"],"pidfd_open",side_effect=OSError(errno.EPERM,"injected child open")):
            with self.assertRaisesRegex(ValueError,"PIDFD_CHILD_INITIALIZATION_ERRNO"):r.producer(child)
        r.close();self.assertEqual(child.returncode,0)
        self.assertTrue(any(e.get("event")=="wait" and e.get("pid")==child.pid for e in F["EVENTS"]))

    def test_set_inheritable_failure_closes_pidfd_and_waits_child(self):
        r=self.resources();child=r.spawn_waiter();opened=[];real_open=os.pidfd_open
        def opening(pid):
            fd=real_open(pid);opened.append(fd);return fd
        with patch.object(P["os"],"pidfd_open",side_effect=opening),patch.object(P["os"],"set_inheritable",side_effect=OSError(errno.EPERM,"injected inheritable")):
            with self.assertRaisesRegex(ValueError,"PIDFD_CHILD_INITIALIZATION_ERRNO"):r.producer(child)
        r.close();self.assertEqual(child.returncode,0)
        for fd in opened:
            with self.assertRaises(OSError):os.fstat(fd)

    def test_archive_open_failure_closes_parent_and_waits_child(self):
        f=Fixture(self);custody,_=f.copy();r=self.resources();child=r.spawn_waiter();r.producer(child)
        real_open=os.open;parent_fds=[]
        def opening(path,*args,**kwargs):
            if path=="source.tar":raise OSError(errno.EPERM,"injected archive open")
            fd=real_open(path,*args,**kwargs);parent_fds.append(fd);return fd
        with patch.object(P["os"],"open",side_effect=opening):
            with self.assertRaises(OSError):r.archive(f.job,custody["sha256"])
        r.close();self.assertEqual(child.returncode,0)
        for fd in parent_fds:
            with self.assertRaises(OSError):os.fstat(fd)

    def test_archive_validation_failure_after_both_FDs_has_no_leak(self):
        f=Fixture(self);custody,_=f.copy();r=self.resources();child=r.spawn_waiter();r.producer(child)
        os.chmod(f.archive,0o644);opened=[];real_open=os.open
        def opening(*args,**kwargs):
            fd=real_open(*args,**kwargs);opened.append(fd);return fd
        with patch.object(P["os"],"open",side_effect=opening):
            with self.assertRaisesRegex(ValueError,"archive_identity"):r.archive(f.job,custody["sha256"])
        r.close();self.assertEqual(child.returncode,0)
        for fd in opened:
            with self.assertRaises(OSError):os.fstat(fd)

    def test_one_close_error_never_skips_remaining_FD_or_child(self):
        f=Fixture(self);custody,_=f.copy();r=self.resources();child=r.spawn_waiter();r.producer(child);a=r.archive(f.job,custody["sha256"])
        first,second=a.fd,a.dirfd;real_close=os.close;closed=[]
        def closing(fd):
            real_close(fd);closed.append(fd)
            if fd==first:raise OSError(errno.EIO,"injected after actual own FD close")
        with patch.object(P["os"],"close",side_effect=closing):
            with self.assertRaisesRegex(ValueError,"close_unsettled"):a.close()
        self.assertIn(second,closed);r.close();self.assertEqual(child.returncode,0)
        for fd in (first,second):
            with self.assertRaises(OSError):os.fstat(fd)

    def test_cleanup_callback_failure_does_not_skip_other_resources(self):
        r=self.resources();child=r.spawn_waiter();calls=[]
        r.register(lambda:calls.append("remaining"))
        def fails():raise OSError(errno.EIO,"injected cleanup callback")
        r.register(fails)
        with self.assertRaisesRegex(RuntimeError,"cleanup_unsettled"):r.close()
        self.assertEqual(calls,["remaining"]);self.assertEqual(child.returncode,0)

    def test_closed_partial_objects_are_idempotent_no_success_token(self):
        r=self.resources();child=r.spawn_waiter();producer=r.producer(child)
        r.close();producer.close();self.assertEqual(child.returncode,0)
        with self.assertRaisesRegex(ValueError,"uninitialized"):producer.stopped()
        with self.assertRaisesRegex(ValueError,"cancel_deadline_or_handle"):producer.cancel(time.monotonic_ns())


class Clock:
    def __init__(self):self.now=1_000_000_000
    def __call__(self):return self.now


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.clock=Clock();self.identity="original";self.baseline={"users":[0],"profiles":[],"factory":{"device_provisioned":1,"user_setup_complete":1}}
        self.s=D["MechanicalSession"](self.clock(),self.baseline,lambda:self.identity,self.clock)
    def replies(self):
        return [("ready",{"boot_completed":1}),("users",{"users":[0],"profiles":[]}),("accounts",{"account_count":0}),
                ("package",{"candidate_present":False}),("factory",{"factory":{"device_provisioned":1,"user_setup_complete":1}})]
    def test_finite_no_app_trace_is_review_only_and_never_reusable(self):
        for role,value in self.replies():self.s.consume(role,raw(value))
        r=self.s.finish_cleanup_model(True);self.assertEqual(r["state"],"REVIEW_COMPLETE");self.assertFalse(r["reusable"]);self.assertFalse(r["launch_authorized"])
    def test_forbidden_app_and_arbitrary_opcodes_reject(self):
        for role in ("install","launch","monkey","screenshot","shell","credentials"):
            with self.subTest(role=role),self.assertRaises(ValueError):self.s.consume(role,b'{}')
    def test_baseline_accounts_package_and_restored_users(self):
        for role,value in [("users",{"users":[0,10],"profiles":[]}),("accounts",{"account_count":1}),
            ("accounts",{"account_count":True}),("package",{"candidate_present":True}),("factory",{"factory":{"device_provisioned":0,"user_setup_complete":0}})]:
            with self.subTest(role=role),self.assertRaises(ValueError):D["parse_reply"](role,raw(value),self.baseline)
        with self.assertRaises(ValueError):D["parse_reply"]("accounts",b'{"account_count":0}',None)
    def test_factory_bool_integer_alias_and_unqualified_baseline_reject(self):
        value={"factory":{"device_provisioned":True,"user_setup_complete":1}}
        with self.assertRaises(ValueError):D["parse_reply"]("factory",raw(value),self.baseline)
        baseline=copy.deepcopy(self.baseline);baseline["users"]=[False]
        with self.assertRaises(ValueError):D["parse_reply"]("users",raw({"users":[0],"profiles":[]}),baseline)
        baseline=copy.deepcopy(self.baseline);baseline["factory"]={"unreviewed":1}
        with self.assertRaises(ValueError):D["parse_reply"]("factory",raw({"factory":{"unreviewed":1}}),baseline)

    def test_query_byte_cap_duplicate_and_secret_fields_reject(self):
        for payload in (b'x'*4097,b'{"account_count":0,"account_count":0}',b'{"account_count":0,"account_name":"unwanted"}'):
            with self.assertRaises(ValueError):D["parse_reply"]("accounts",payload,self.baseline)
    def test_all_fixed_flags_FDs_and_qualifications_reject_drift(self):
        v={"flags":list(C["FLAGS"]),"inherited_fds":[0,1,2],"qualified":{k:"a"*64 for k in ("helpers","keys","paths","features","fallback","sparse")}}
        self.assertFalse(D["check_pre_sdk_sample"](v)["launch_authorized"])
        for i in range(len(v["flags"])):
            s=copy.deepcopy(v);s["flags"].pop(i)
            with self.subTest(flag=i),self.assertRaises(ValueError):D["check_pre_sdk_sample"](s)
        for key in v["qualified"]:
            s=copy.deepcopy(v);s["qualified"][key]=None
            with self.subTest(key=key),self.assertRaises(ValueError):D["check_pre_sdk_sample"](s)
        for fds in ([0,1,2,3],[0,1,True]):
            s=copy.deepcopy(v);s["inherited_fds"]=fds
            with self.assertRaises(ValueError):D["check_pre_sdk_sample"](s)
    def test_startup_run_whole_and_clock_failures(self):
        self.clock.now+=180_000_000_000
        with self.assertRaisesRegex(ValueError,"deadline"):self.s.tick()
        self.setUp();self.s.consume("ready",raw({"boot_completed":1}));self.clock.now+=600_000_000_000
        with self.assertRaises(ValueError):self.s.tick()
        self.setUp();self.s.phase="run";self.s.start=self.clock()+800_000_000_000;self.clock.now+=870_000_000_000
        with self.assertRaises(ValueError):self.s.tick()
        self.setUp();self.clock.now-=1
        with self.assertRaises(ValueError):self.s.tick()
    def test_peer_death_EOF_and_cleanup_unknown(self):
        self.identity="changed"
        with self.assertRaisesRegex(ValueError,"peer_lost"):self.s.tick()
        self.s.eof();self.assertEqual(self.s.finish_cleanup_model(False)["state"],"UNSETTLED")
    def test_cleanup_clock_not_renewed_and_output_ceiling(self):
        self.s.eof();start=self.s.cleanup_start;self.clock.now+=29_000_000_000;self.s.begin_cleanup();self.assertEqual(start,self.s.cleanup_start)
        self.clock.now+=1_000_000_000;self.assertEqual(self.s.finish_cleanup_model(True)["state"],"UNSETTLED")
        self.setUp();self.s.output=50*MIB
        with self.assertRaisesRegex(ValueError,"output"):self.s.consume("ready",b'{}')


def load_tests(loader, standard, pattern):
    P["require_pidfd_capability"]()  # No skip or capability monkeypatch.
    # Preserve the real old53 regressions, including JSON drift and nodev/noexec.
    old=runpy.run_path(str(ROOT/"tests/test-android-envelope-n452.py"))
    for value in old.values():
        if isinstance(value,type) and issubclass(value,unittest.TestCase) and value is not unittest.TestCase:
            standard.addTests(loader.loadTestsFromTestCase(value))
    return standard


if __name__=="__main__":
    try:
        P["require_pidfd_capability"]()
    except Exception as exc:
        print(json.dumps({"status":"INCOMPLETE_PREREQUISITE","reason":str(exc),"tests_run":0,"children_allocated":0}),file=sys.stderr)
        raise SystemExit(78)
    def cancelled(signum, frame):
        raise KeyboardInterrupt("owned suite cancellation")
    signal.signal(signal.SIGTERM,cancelled)
    program=None;failure=None
    try:
        program=unittest.main(exit=False)
    except BaseException as exc:
        failure=type(exc).__name__
    finally:
        cleanup_errors=F["settle_all"]()
    created={e["handle"] for e in F["EVENTS"] if e["event"]=="created"}
    waited={e["handle"] for e in F["EVENTS"] if e["event"]=="wait"}
    unsettled=created-waited
    print(json.dumps({"synthetic_fixture_settlement":"OBSERVED_WAITS_COMPLETE" if not unsettled else "UNSETTLED",
        "created":len(created),"observed_waits":len(created & waited),"unsettled":len(unsettled),
        "suite_exception":failure,"final_cleanup_errors":cleanup_errors,"native_execution":"UNADMITTED"},sort_keys=True))
    raise SystemExit(0 if program and program.result.wasSuccessful() and not unsettled and not cleanup_errors and failure is None else 1)
