"""Own synthetic control-placement recovery; no project worker operation."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from unittest import mock
import test_test_worker as base

REPO=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('control_recovery',REPO/'scripts/kandev-worker-control-recovery.py')
recovery=importlib.util.module_from_spec(spec);spec.loader.exec_module(recovery)
worker=base.worker

class ControlRecoveryTests(base.OfflineCase):
    def setUp(self):
        super().setUp()
        self.root=self.base/'task';self.root.mkdir(mode=0o700)
        self.cwd=self.root/recovery.CWD;(self.cwd/'src').mkdir(parents=True)
        (self.cwd/'pom.xml').write_text('<project>synthetic</project>')
        (self.cwd/'src/UntrackedTest.java').write_text('synthetic nonprivate untracked deliverable')
        (self.root/'.kandev-test-worker/maven-repository').mkdir(parents=True)
        (self.root/'.kandev-test-worker/maven-repository/fixture.jar').write_bytes(b'own synthetic dependency')
        (self.root/Path(recovery.SOURCE).parent).mkdir(parents=True)
        self.owner={**base.OWNER,'task_id':recovery.TASK,'session_id':recovery.SESSION,
                    'execution_workspace_path':str(self.root)}
        self.env={'KANDEV_TASK_ID':recovery.TASK,'KANDEV_SESSION_ID':recovery.SESSION,
                  'KANDEV_WORKSPACE_ID':recovery.WORKSPACE}
        self.includes=[recovery.CWD+'/pom.xml',recovery.CWD+'/src','.kandev-test-worker/maven-repository']
        self.document=worker.build_source_manifest(self.root,self.cwd,self.owner,recovery.ARGV,
                                                   self.includes,recovery.PROVENANCE)
        self.write_control(self.document)
    def write_control(self,document):
        self.raw=json.dumps(document,sort_keys=True).encode()
        (self.root/recovery.SOURCE).write_bytes(self.raw)
    def stage(self,env=None,cwd=None):
        # Synthetic-only copied binding. This is not actual task authentication,
        # an identity environment insertion or a project manifest/preflight call.
        with mock.patch.object(recovery,'SOURCE_SHA',hashlib.sha256(self.raw).hexdigest()),\
             mock.patch.object(recovery,'SOURCE_BYTES',len(self.raw)):
            return recovery.stage(self.root,self.cwd if cwd is None else cwd,self.env if env is None else env)
    def test_same_bytes_at_supported_control_admit_complete_selected_closure(self):
        with self.assertRaisesRegex(worker.WorkerError,'private path'):
            worker.load_source_manifest(self.root,recovery.SOURCE,self.cwd,self.owner,recovery.ARGV,recovery.PROVENANCE)
        receipt=self.stage()
        self.assertEqual((self.root/recovery.TARGET).read_bytes(),self.raw)
        self.assertEqual((self.root/recovery.SOURCE).read_bytes(),self.raw)
        self.assertEqual((self.root/recovery.TARGET).stat().st_mode&0o777,0o400)
        selected=worker.load_source_manifest(self.root,recovery.TARGET,self.cwd,self.owner,recovery.ARGV,recovery.PROVENANCE)
        self.assertEqual(selected['document'],self.document)
        self.assertEqual(receipt['selected_file_rows_unchanged'],3)
        self.assertEqual(receipt['source_cache_file_reads_or_writes'],0)
        self.assertEqual(receipt['worker_invocations'],0)
        self.assertEqual(worker.selected_maven_cache(selected['document'],recovery.ARGV),True)
    def test_private_control_rejects_before_control_or_selected_input_open(self):
        with mock.patch.object(worker,'selection_open') as opened,self.assertRaises(worker.WorkerError):
            worker.load_source_manifest(self.root,recovery.SOURCE,self.cwd,self.owner,recovery.ARGV,recovery.PROVENANCE)
        opened.assert_not_called()
    def test_worker_still_rejects_private_source_and_private_worker_state(self):
        for value in (recovery.CWD+'/.env',recovery.CWD+'/.env.production','.ssh/id_rsa',
                      '.kandev/private-state.json','.kandev-test-worker/private.json'):
            with self.subTest(category='excluded state'),mock.patch.object(worker,'selection_open') as opened,\
                 self.assertRaises(worker.WorkerError):
                worker.build_source_manifest(self.root,self.cwd,self.owner,recovery.ARGV,[value],recovery.PROVENANCE)
            opened.assert_not_called()
    def test_no_overwrite_of_existing_supported_control(self):
        self.stage();before=(self.root/recovery.TARGET).read_bytes()
        with self.assertRaises(FileExistsError):self.stage()
        self.assertEqual((self.root/recovery.TARGET).read_bytes(),before)
    def test_foreign_task_denies_before_file_open(self):
        with mock.patch.object(recovery.os,'open') as opened,self.assertRaises(recovery.RecoveryError):
            self.stage(env={**self.env,'KANDEV_TASK_ID':'foreign'})
        opened.assert_not_called()
    def test_foreign_session_denies_before_file_open(self):
        with mock.patch.object(recovery.os,'open') as opened,self.assertRaises(recovery.RecoveryError):
            self.stage(env={**self.env,'KANDEV_SESSION_ID':'foreign'})
        opened.assert_not_called()
    def test_wrong_workspace_denies(self):
        with self.assertRaises(recovery.RecoveryError):self.stage(env={**self.env,'KANDEV_WORKSPACE_ID':'foreign'})
    def test_wrong_working_directory_denies(self):
        with self.assertRaises(recovery.RecoveryError):self.stage(cwd=self.root)
    def test_control_digest_drift_denies_before_target_creation(self):
        (self.root/recovery.SOURCE).write_bytes(b'x'+self.raw[1:])
        with self.assertRaises(recovery.RecoveryError):self.stage()
        self.assertFalse((self.root/recovery.TARGET).exists())
    def test_foreign_manifest_owner_denies_even_if_fixture_digest_is_rebound(self):
        changed=copy.deepcopy(self.document);changed['owner']['session_id']='foreign';self.write_control(changed)
        with self.assertRaises(recovery.RecoveryError):self.stage()
    def test_changed_command_denies(self):
        changed=copy.deepcopy(self.document);changed['argv_sha256']='a'*64;self.write_control(changed)
        with self.assertRaises(recovery.RecoveryError):self.stage()
    def test_changed_policy_provenance_denies(self):
        changed=copy.deepcopy(self.document);changed['selected_policy_sha256']='b'*64;self.write_control(changed)
        with self.assertRaises(recovery.RecoveryError):self.stage()
    def test_symlink_source_is_never_followed(self):
        source=self.root/recovery.SOURCE;source.unlink();source.symlink_to(self.cwd/'pom.xml')
        with self.assertRaises(OSError):self.stage()
    def test_symlink_target_parent_cannot_redirect_writes(self):
        parent=self.root/'.kandev-test-worker';parent.rename(self.root/'retained-cache-parent')
        outside=self.base/'outside';outside.mkdir();parent.symlink_to(outside)
        with self.assertRaises(OSError):self.stage()
        self.assertEqual(list(outside.iterdir()),[])
    def test_control_cannot_be_staged_inside_selected_directory(self):
        changed=copy.deepcopy(self.document);changed['directories'].append({'path':'.kandev-test-worker','identity':[1]*9})
        self.write_control(changed)
        with self.assertRaises(recovery.RecoveryError):self.stage()
    def test_combined_budget_is_identical_and_limit_not_weakened(self):
        before=worker.selected_combined_input_budget(self.document,len(self.raw));self.stage()
        selected=worker.load_source_manifest(self.root,recovery.TARGET,self.cwd,self.owner,recovery.ARGV,recovery.PROVENANCE)
        self.assertEqual(worker.selected_combined_input_budget(selected['document'],len(self.raw)),before)
        with mock.patch.object(worker,'MAX_SOURCE',before['combined_bytes']-1),self.assertRaises(worker.WorkerError):
            worker.load_source_manifest(self.root,recovery.TARGET,self.cwd,self.owner,recovery.ARGV,recovery.PROVENANCE)
    def test_new_untracked_selected_child_still_denies(self):
        self.stage();(self.cwd/'src/NewUntracked.java').write_text('new synthetic deliverable')
        with self.assertRaises(worker.WorkerError):
            worker.load_source_manifest(self.root,recovery.TARGET,self.cwd,self.owner,recovery.ARGV,recovery.PROVENANCE)
    def test_named_target_replacement_before_receipt_is_denied(self):
        original=recovery.os.fsync;changed=False
        def fsync(fd):
            nonlocal changed
            original(fd)
            target=self.root/recovery.TARGET
            if target.exists() and not changed and os.stat(fd).st_mode&0o170000==0o040000:
                target.unlink();target.write_bytes(b'replaced control');changed=True
        with mock.patch.object(recovery.os,'fsync',side_effect=fsync),self.assertRaises(recovery.RecoveryError):self.stage()
        self.assertTrue(changed)
    def test_named_source_parent_replacement_before_receipt_is_denied(self):
        original=recovery.os.fsync;changed=False
        def fsync(fd):
            nonlocal changed
            original(fd)
            if (self.root/recovery.TARGET).exists() and not changed and os.stat(fd).st_mode&0o170000==0o040000:
                sourceparent=(self.root/recovery.SOURCE).parent
                sourceparent.rename(sourceparent.with_name('retained-source-parent'))
                sourceparent.mkdir();(sourceparent/'source-manifest.json').write_bytes(self.raw);changed=True
        with mock.patch.object(recovery.os,'fsync',side_effect=fsync),self.assertRaises(recovery.RecoveryError):self.stage()
        self.assertTrue(changed)

if __name__=='__main__':
    import unittest
    unittest.main()
