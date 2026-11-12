"""Offline protocol tests; fake owner is not an authenticated live gateway."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import types
import unittest
from unittest import mock
import test_test_worker as base

ROOT=base.ROOT
spec=importlib.util.spec_from_file_location('budget_handover',ROOT/'scripts/kandev-budget-handover.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
CANDIDATE=(ROOT/'docs/effective-runner-contract-93968b7f/combined-budget-candidate.py.txt').read_bytes()

class Journal:
    def __init__(self):self.events=[];self.ids=set();self.fail=None
    def create_exclusive(self,op):
        if op in self.ids:raise FileExistsError('no replay')
        self.ids.add(op)
    def append(self,event):
        if event==self.fail:raise OSError('journal fail')
        self.events.append(event)

class Lease:
    def __init__(self,root):
        self.original=types.SimpleNamespace(directory=root,policy_path=root/'policy',
            launches=types.SimpleNamespace(epoch='synthetic-epoch'),lock=object(),docker=object())
        self.runner_lock=object()
        self.cached_adapter=types.SimpleNamespace(original=self.original,control_hash=m.BASE)
        self.pins={'control_sha256':m.BASE,'selected_sha256':m.ACTIVATION,'loaded_sha256':m.BASE}
        self.owner=dict(m.EXPECTED);self.complete=True;self.active_handlers=0;self.active_jobs=0
        self.legacy_accepted_consumers=0;self.fail=None;self.calls=[];self.held=False;self.committed=False
        self.root=root;self.root_fd=os.open(root,os.O_DIRECTORY|os.O_RDONLY)
    def close(self):os.close(self.root_fd)
    def __enter__(self):self.calls.append('fence');return self
    def __exit__(self,*args):
        self.calls.append('retain_fence' if self.held else 'unfence')
        if self.fail=='exit':raise OSError('exit fail')
    def snapshot(self):return {'owner':dict(self.owner),'complete':self.complete,
        'active_handlers':self.active_handlers,'active_jobs':self.active_jobs,
        'legacy_accepted_consumers':self.legacy_accepted_consumers,'runner':'fixed-synthetic',**self.pins}
    def stage_and_backup(self,*args):
        self.calls.append('stage')
        if self.fail=='stage':raise OSError('stage fail')
    def revalidate(self,*args):
        if self.fail=='pre-drift':raise m.Held('generation drift')
    def publish_worker(self,raw):
        self.calls.append('worker');self.pins['control_sha256']=m.CANDIDATE
        if self.fail=='worker':raise OSError('uncertain publication')
    def publish_activation(self,raw):
        self.calls.append('activation');self.pins['selected_sha256']=hashlib.sha256(raw).hexdigest()
        if self.fail=='activation':raise OSError('uncertain publication')
    def compare_and_swap_adapter(self,old,new):
        assert old is self.cached_adapter
        self.calls.append('cache');self.cached_adapter=new;self.pins['loaded_sha256']=m.CANDIDATE
        if self.fail=='loaded':self.pins['loaded_sha256']='unqualified'
        if self.fail=='owner':self.owner['ownership_generation']=2
        if self.fail=='identity':self.original.lock=object()
    def arm_fail_closed(self,*args):
        self.held=True
        if self.fail=='arm':raise OSError('arm acknowledgment failed')
    def verify_same_owner(self,expected):
        if self.owner!=expected:raise m.Held('owner differs')
    def authenticated_root_fd(self):return self.root_fd
    def provision_identity(self):return os.getuid(),os.getgid()

class Owner:
    def __init__(self,lease):self.lease=lease
    def transaction(self,*args):return self.lease

class Tests(base.OfflineCase):
    def setUp(self):
        super().setUp();self.lease=Lease(self.base);self.journal=Journal()
    def tearDown(self):self.lease.close();super().tearDown()
    def activate(self,owner=True):
        return m.activate_from_authenticated_owner(Owner(self.lease) if owner else None,
            '8cf0f3bc-e931-4e7f-a9b3-a09000020647',CANDIDATE,m.expected_activation(),self.journal)
    def test_exact_candidate_and_activation_only_tightening(self):
        self.assertEqual(hashlib.sha256(CANDIDATE).hexdigest(),m.CANDIDATE)
        prior=(ROOT/'docs/test-worker-evidence/test-worker-v6-selected-policy.json').read_bytes()
        self.assertEqual(m.activation_bytes(prior),m.expected_activation())
        before=json.loads(prior);after=json.loads(m.expected_activation())
        self.assertEqual({k:v for k,v in before.items() if k!='control_sha256'},
                         {k:v for k,v in after.items() if k!='control_sha256'})
    def test_missing_runtime_gateway_has_zero_control_effect(self):
        self.assertEqual(self.activate(False)['state'],'HELD');self.assertEqual(self.lease.calls,[])
    def test_abstract_transaction_retains_exact_objects(self):
        original=self.lease.original;registrar=original.launches;lock=original.lock
        self.assertEqual(self.activate()['state'],'VERIFIED_HELD_FOR_OWNER_COMMIT')
        self.assertIs(self.lease.cached_adapter.original,original)
        self.assertIs(self.lease.cached_adapter.launches.original,registrar)
        self.assertIs(original.lock,lock);self.assertFalse(self.lease.committed);self.assertTrue(self.lease.held)
        self.assertEqual(self.lease.calls,['fence','stage','worker','activation','cache','retain_fence'])
    def test_duplicate_journal_is_not_retry(self):
        self.activate(False)
        with self.assertRaises(FileExistsError):self.activate(False)
    def test_foreign_task_rejects_before_effect(self):
        self.lease.owner['task_id']='foreign'
        with self.assertRaises(m.Held):self.activate()
        self.assertEqual(self.lease.calls,['fence','unfence'])
    def test_incomplete_global_fence_rejects(self):
        self.lease.complete=False
        with self.assertRaises(m.Held):self.activate()
        self.assertNotIn('stage',self.lease.calls)
    def test_active_handler_rejects(self):
        self.lease.active_handlers=1
        with self.assertRaises(m.Held):self.activate()
    def test_active_job_rejects(self):
        self.lease.active_jobs=1
        with self.assertRaises(m.Held):self.activate()
    def test_legacy_accepted_consumer_rejects_without_renewal(self):
        self.lease.legacy_accepted_consumers=1
        with self.assertRaises(m.Held):self.activate()
    def test_before_pin_drift_rejects(self):
        self.lease.pins['control_sha256']='other'
        with self.assertRaises(m.Held):self.activate()
    def test_corrupt_candidate_rejects_before_journal_or_fence(self):
        with self.assertRaises(m.Held):
            m.activate_from_authenticated_owner(Owner(self.lease),'8cf0f3bc-e931-4e7f-a9b3-a09000020647',
                CANDIDATE+b'\n',m.expected_activation(),self.journal)
        self.assertFalse(self.journal.events);self.assertFalse(self.lease.calls)
    def test_activation_scope_drift_rejects(self):
        activation=json.loads(m.expected_activation());activation['enabled']=False
        with self.assertRaises(m.Held):
            m.activate_from_authenticated_owner(Owner(self.lease),'8cf0f3bc-e931-4e7f-a9b3-a09000020647',
                CANDIDATE,json.dumps(activation).encode(),self.journal)
    def test_staging_failure_has_no_control_effect(self):
        self.lease.fail='stage'
        with self.assertRaises(OSError):self.activate()
        self.assertFalse(self.lease.held);self.assertNotIn('worker',self.lease.calls)
    def test_concurrent_generation_drift_before_effect(self):
        self.lease.fail='pre-drift'
        with self.assertRaises(m.Held):self.activate()
        self.assertNotIn('worker',self.lease.calls)
    def assert_unknown(self,phase):
        self.lease.fail=phase
        with self.assertRaises(m.Unknown):self.activate()
        self.assertTrue(self.lease.held);self.assertFalse(self.lease.committed)
        self.assertEqual(self.lease.calls[-1],'retain_fence')
        self.assertEqual(self.journal.events[-1],'UNKNOWN_RECONCILE_EXACT_OPERATION')
    def test_uncertain_worker_publication_holds_fence_no_rollback(self):self.assert_unknown('worker')
    def test_uncertain_activation_holds_fence_no_rollback(self):self.assert_unknown('activation')
    def test_loaded_revision_mismatch_holds_fence(self):self.assert_unknown('loaded')
    def test_generation_drift_after_publication_holds_fence(self):self.assert_unknown('owner')
    def test_retained_lock_replacement_holds_fence(self):self.assert_unknown('identity')
    def test_journal_failure_after_effect_keeps_default_retained_fence(self):
        self.journal.fail='WORKER_CONFIRMED'
        with self.assertRaises(m.Unknown):self.activate()
        self.assertTrue(self.lease.held);self.assertEqual(self.lease.calls[-1],'retain_fence')
    def test_failed_arm_acknowledgment_is_unknown_and_retained(self):self.assert_unknown('arm')
    def test_failed_context_exit_never_releases_armed_fence(self):self.assert_unknown('exit')
    def test_noncanonical_operation_identifier_denied(self):
        with self.assertRaises(m.Held):
            m.activate_from_authenticated_owner(None,'-'*36,CANDIDATE,m.expected_activation(),self.journal)
        self.assertFalse(self.journal.ids)
    def fixtures(self):
        # Deliberately synthetic capsule: patched manifest pin only in this test.
        files={f'public/{n:02}.txt':b'x'*(14783 if n else 14814) for n in range(36)}
        self.assertEqual(sum(map(len,files.values())),532219)
        manifest=json.dumps({'files':{n:{'bytes':len(v),'sha256':hashlib.sha256(v).hexdigest()} for n,v in files.items()}}).encode()
        return files,manifest
    def test_descriptor_bound_writer_synthetic_readback_modes_and_no_overwrite(self):
        files,manifest=self.fixtures()
        with mock.patch.object(m,'CAPSULE',hashlib.sha256(manifest).hexdigest()):
            result=m.provision_under_authenticated_lease(self.lease,files,manifest)
            self.assertEqual(result['files'],36)
            with self.assertRaises(FileExistsError):m.provision_under_authenticated_lease(self.lease,files,manifest)
        target=self.base/m.NAME
        self.assertEqual(target.stat().st_mode&0o777,0o700)
        for name,raw in files.items():
            self.assertEqual((target/name).read_bytes(),raw);self.assertEqual((target/name).stat().st_mode&0o777,0o400)
    def writer_race(self,kind):
        files,manifest=self.fixtures();count=0
        original=self.lease.verify_same_owner
        def verify(expected):
            nonlocal count
            count+=1;original(expected)
            if count==3:
                top=self.base/m.NAME
                if kind=='directory':(top/'public').rename(top/'replaced')
                else:
                    path=top/('manifest.json' if kind=='manifest' else 'public/00.txt')
                    path.unlink()
                    if kind=='fifo':os.mkfifo(path)
                    elif kind=='symlink':path.symlink_to('missing-synthetic')
                    else:path.write_bytes(b'replacement')
        self.lease.verify_same_owner=verify
        with mock.patch.object(m,'CAPSULE',hashlib.sha256(manifest).hexdigest()):
            with self.assertRaises((m.Held,OSError)):
                m.provision_under_authenticated_lease(self.lease,files,manifest)
    def test_writer_payload_replacement_denied(self):self.writer_race('payload')
    def test_writer_manifest_replacement_denied(self):self.writer_race('manifest')
    def test_writer_directory_replacement_denied(self):self.writer_race('directory')
    def test_writer_fifo_replacement_denied_without_blocking(self):self.writer_race('fifo')
    def test_writer_symlink_replacement_denied_without_following(self):self.writer_race('symlink')
    def test_writer_foreign_owner_has_no_effect(self):
        files,manifest=self.fixtures();self.lease.owner['session_id']='foreign'
        with mock.patch.object(m,'CAPSULE',hashlib.sha256(manifest).hexdigest()):
            with self.assertRaises(m.Held):m.provision_under_authenticated_lease(self.lease,files,manifest)
        self.assertFalse((self.base/m.NAME).exists())
    def test_writer_unapproved_capsule_has_no_effect(self):
        files,manifest=self.fixtures()
        with self.assertRaises(m.Held):m.provision_under_authenticated_lease(self.lease,files,manifest)
        self.assertFalse((self.base/m.NAME).exists())
    def test_offline_audit_has_no_forbidden_attempts(self):self.assertEqual(base.FORBIDDEN_ATTEMPTS,[])

if __name__=='__main__':unittest.main()
