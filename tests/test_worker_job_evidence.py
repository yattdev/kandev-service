"""Offline exact-owned evidence projection; no logs, project tests or runtime."""
from contextlib import contextmanager
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import test_test_worker as base

candidate=Path(__file__).resolve().parents[1]/'docs/worker-job-reports-3220efdb/worker-status-evidence-candidate.py.txt'
import types
worker=types.ModuleType('worker_status_evidence_candidate')
worker.__file__=str(candidate)
exec(compile(candidate.read_bytes(),str(candidate),'exec'),worker.__dict__)
JOB='88888888-8888-4888-8888-888888888888'

class JobEvidenceTests(base.OfflineCase):
    def setUp(self):
        super().setUp()
        self.directory=self.base/'ledger';self.directory.mkdir(mode=0o700)
        (self.directory/JOB).mkdir(mode=0o700)
        self.job={'id':JOB,'owner':dict(base.OWNER),'state':'FAILED','cleaned':True,'in_progress':False,
          'source':{'sha256':'a'*64},'image':worker.APPROVED_RUNNER_CONTRACT['runner']['oci_index_id'],
          'nonce':'private-synthetic-authority','created_at':1}
        self.journal=self.directory/(JOB+'.json')
        self.write(self.journal,json.dumps(self.job).encode())
        self.result=self.directory/JOB/'result.json'
        self.raw=b'{"returncode":1,"stdout":"DO_NOT_PROJECT_RAW_PRIVATE_OUTPUT","stderr":"private"}'
        self.write(self.result,self.raw)
    def write(self,path,raw):path.write_bytes(raw);path.chmod(0o600)
    def evidence(self,job=None):return worker.retained_job_evidence(self.directory,JOB,self.job if job is None else job)
    def test_actual_retained_files_hash_without_decoding_raw_output(self):
        decode=worker.decode
        def only_journal(raw):
            self.assertNotIn(b'DO_NOT_PROJECT',raw)
            return decode(raw)
        with mock.patch.object(worker,'decode',side_effect=only_journal):
            evidence=self.evidence()
        self.assertEqual(evidence['private_result_json'],{'retained':True,'bytes':len(self.raw),'sha256':hashlib.sha256(self.raw).hexdigest()})
        self.assertEqual(evidence['journal']['sha256'],hashlib.sha256(self.journal.read_bytes()).hexdigest())
        self.assertNotIn('DO_NOT_PROJECT',json.dumps(evidence));self.assertNotIn('private-synthetic-authority',json.dumps(evidence))
        self.assertFalse(evidence['surefire_xml']['retained']);self.assertFalse(evidence['test_success_asserted'])
    def test_missing_result_is_distinct_from_retained(self):
        self.result.unlink();self.assertEqual(self.evidence()['private_result_json'],{'retained':False})
    def test_missing_job_directory_does_not_create_it(self):
        self.result.unlink();(self.directory/JOB).rmdir();self.assertFalse(self.evidence()['private_result_json']['retained'])
        self.assertFalse((self.directory/JOB).exists())
    def test_unknown_runner_never_fabricates_xml_retention(self):
        job={**self.job,'image':'sha256:'+'b'*64};self.write(self.journal,json.dumps(job).encode());evidence=self.evidence(job)
        self.assertEqual(evidence['surefire_xml']['collection'],'UNKNOWN');self.assertIsNone(evidence['surefire_xml']['retained'])
    def test_active_guest_is_not_called_destroyed(self):
        self.job.update(cleaned=False,in_progress=True);self.write(self.journal,json.dumps(self.job).encode())
        evidence=self.evidence()
        self.assertIsNone(evidence['surefire_xml']['retained'])
    def test_symlink_result_denies(self):
        self.result.unlink();self.result.symlink_to(self.journal)
        with self.assertRaises(OSError):self.evidence()
    def test_symlink_job_directory_denies(self):
        self.result.unlink();(self.directory/JOB).rmdir();(self.directory/JOB).symlink_to(self.base)
        with self.assertRaises(OSError):self.evidence()
    def test_nonprivate_record_mode_denies(self):
        self.result.chmod(0o644)
        with self.assertRaises(worker.WorkerError):self.evidence()
    def test_hardlinked_record_denies(self):
        os.link(self.result,self.base/'second-link')
        with self.assertRaises(worker.WorkerError):self.evidence()
    def test_fifo_record_denies_without_blocking(self):
        self.result.unlink();os.mkfifo(self.result,0o600)
        with self.assertRaises(worker.WorkerError):self.evidence()
    def test_over_limit_journal_denies(self):
        with mock.patch.object(worker,'MAX_HEADER',1),self.assertRaises(worker.WorkerError):self.evidence()
    def test_traversal_identifier_denies_before_open(self):
        with mock.patch.object(worker.os,'open') as opened,self.assertRaises(worker.WorkerError):
            worker.retained_job_evidence(self.directory,'../foreign',self.job)
        opened.assert_not_called()
    @contextmanager
    def service(self,owner=None):
        policy={'enabled':True};launches=SimpleNamespace(verify=mock.Mock(return_value={'owner':dict(base.OWNER) if owner is None else owner}))
        service=SimpleNamespace(directory=self.directory,policy_path=self.base/'policy',launches=launches,
            recovered=True,runner=mock.Mock(side_effect=AssertionError('read-only status must not initialize runner')))
        # Only owned synthetic descriptors and fake kernel/launch observations.
        def pidfd(_):return os.open(self.journal,os.O_RDONLY)
        with mock.patch.object(worker,'load_policy',return_value=policy),\
             mock.patch.object(worker.os,'pidfd_open',side_effect=pidfd),\
             mock.patch.object(worker,'process',return_value={'start':5}),\
             mock.patch.object(worker.select,'select',return_value=([],[],[])):
            yield service
    def test_status_remains_framed_and_nonzero_test_is_not_success(self):
        before={str(p.relative_to(self.directory)) for p in self.directory.rglob('*')}
        with self.service() as service:
            response=worker.Service.handle(service,{'test_worker_lease':base.OTHER},base.TASK_ROOT,
               base.TASK_ROOT,['status',JOB],30)
        self.assertEqual(response['returncode'],0);self.assertEqual(response['stderr'],'')
        state=json.loads(response['stdout']);self.assertEqual(state['state'],'FAILED')
        self.assertEqual(state['retained_evidence']['private_result_json']['sha256'],hashlib.sha256(self.raw).hexdigest())
        self.assertFalse(state['retained_evidence']['test_success_asserted']);service.runner.assert_not_called()
        self.assertGreaterEqual(service.launches.verify.call_count,2)
        self.assertEqual({str(p.relative_to(self.directory)) for p in self.directory.rglob('*')},before)
        self.assertNotIn('private-synthetic-authority',response['stdout'])
    def test_full_owner_mismatch_denies_before_evidence_open(self):
        owner={**base.OWNER,'session_id':base.OTHER}
        with self.service(owner) as service,mock.patch.object(worker,'retained_job_evidence') as evidence,\
             self.assertRaises(worker.WorkerError):
            worker.Service.handle(service,{'test_worker_lease':base.OTHER},base.TASK_ROOT,base.TASK_ROOT,['status',JOB],30)
        evidence.assert_not_called();service.runner.assert_not_called()
    def test_changed_generation_denies(self):
        owner={**base.OWNER,'ownership_generation':2}
        with self.service(owner) as service,self.assertRaises(worker.WorkerError):
            worker.Service.handle(service,{'test_worker_lease':base.OTHER},base.TASK_ROOT,base.TASK_ROOT,['status',JOB],30)
    def test_revoked_authority_after_metadata_read_denies_response(self):
        with self.service() as service:
            service.launches.verify.side_effect=[{'owner':dict(base.OWNER)},worker.WorkerError('revoked fixture')]
            with self.assertRaises(worker.WorkerError):
                worker.Service.handle(service,{'test_worker_lease':base.OTHER},base.TASK_ROOT,base.TASK_ROOT,['status',JOB],30)
    def test_journal_preimage_drift_is_not_misattributed(self):
        changed={**self.job,'owner':{**base.OWNER,'session_id':base.OTHER}}
        self.write(self.journal,json.dumps(changed).encode())
        with self.assertRaises(worker.WorkerError):self.evidence()
    def test_job_id_mismatch_denies(self):
        with self.assertRaises(worker.WorkerError):self.evidence({**self.job,'id':base.OTHER})
    def test_result_named_replacement_during_read_denies(self):
        real_stat=worker.os.stat;changed=False
        def stat_(name,*a,**k):
            nonlocal changed
            if name=='result.json' and not changed:
                self.result.unlink();self.write(self.result,b'replacement');changed=True
            return real_stat(name,*a,**k)
        with mock.patch.object(worker.os,'stat',side_effect=stat_),self.assertRaises(worker.WorkerError):self.evidence()
    def test_directory_replacement_is_denied(self):
        real_stat=worker.os.stat;changed=False
        def stat_(name,*a,**k):
            nonlocal changed
            if name==JOB and not changed:
                (self.directory/JOB).rename(self.directory/'retained-job-dir')
                (self.directory/JOB).mkdir(mode=0o700);changed=True
            return real_stat(name,*a,**k)
        with mock.patch.object(worker.os,'stat',side_effect=stat_),self.assertRaises(worker.WorkerError):self.evidence()

if __name__=='__main__':
    import unittest
    unittest.main()
