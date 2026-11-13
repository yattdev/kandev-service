"""Synthetic original-owner capture; no actual broker/worker/job invocation."""
import importlib.util
import json
import os
from pathlib import Path
from unittest import mock
import test_test_worker as base

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('owner_evidence',ROOT/'scripts/kandev-worker-job-evidence.py')
capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)

class OwnerCaptureTests(base.OfflineCase):
    def setUp(self):
        super().setUp();self.root=self.base/'task';self.root.mkdir(mode=0o700)
        (self.root/'.kandev').mkdir(mode=0o700)
        self.env={'KANDEV_TASK_ID':capture.TASK,'KANDEV_SESSION_ID':capture.SESSION}
        self.calls=[]
    def fake_fetch(self,operation,fd):
        self.calls.append(operation)
        if operation=='status':stdout=json.dumps({'id':capture.JOB,'state':'FAILED','cleaned':True}).encode();code=0
        else:
            stdout=(b'The following 1 profile is active: "test"\n'
              b'Could not resolve placeholder \'INATrace.agstack.email\' in value "private-synthetic-value"\n');code=1
        files={}
        for label,raw in (('stdout',stdout),('stderr',b'private error sentinel')):
            name=operation+'.'+label
            out=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            with os.fdopen(out,'wb') as f:f.write(raw)
            files[name]={'bytes':len(raw),'sha256':capture.sha(raw),'mode':'0600','private':True}
        return {'operation':operation,'exit':code,'files':files}
    def test_only_existing_status_receive_and_private_output(self):
        result=capture.capture(self.root,self.env,self.root,self.fake_fetch)
        self.assertEqual(self.calls,['status','receive']);self.assertFalse(result['original_test_pass'])
        directory=self.root/'.kandev'/capture.DIRECTORY
        self.assertEqual(directory.stat().st_mode&0o777,0o700)
        self.assertEqual({p.name for p in directory.iterdir()},{'status.stdout','status.stderr','receive.stdout','receive.stderr','receipt.json'})
        for path in directory.iterdir():self.assertEqual(path.stat().st_mode&0o777,0o600)
        self.assertNotIn('private-synthetic-value',json.dumps(result));self.assertNotIn('private error sentinel',json.dumps(result))
        markers=result['sanitized_existing_log_markers'];self.assertEqual(markers['known_test_active_profile_marker_count'],1)
        self.assertEqual(markers['known_unresolved_property_counts']['INATrace.agstack.email'],1)
    def test_no_overwrite_or_automatic_capture_replay(self):
        capture.capture(self.root,self.env,self.root,self.fake_fetch)
        with self.assertRaises(FileExistsError):capture.capture(self.root,self.env,self.root,self.fake_fetch)
        self.assertEqual(self.calls,['status','receive'])
    def test_wrong_task_denies_before_writes(self):
        with self.assertRaises(RuntimeError):capture.capture(self.root,{**self.env,'KANDEV_TASK_ID':'foreign'},self.root,self.fake_fetch)
        self.assertEqual(self.calls,[]);self.assertEqual(list((self.root/'.kandev').iterdir()),[])
    def test_wrong_session_denies(self):
        with self.assertRaises(RuntimeError):capture.capture(self.root,{**self.env,'KANDEV_SESSION_ID':'foreign'},self.root,self.fake_fetch)
        self.assertEqual(self.calls,[])
    def test_foreign_cwd_denies(self):
        outside=self.base/'outside';outside.mkdir()
        with self.assertRaises(RuntimeError):capture.capture(self.root,self.env,outside,self.fake_fetch)
        self.assertEqual(self.calls,[])
    def test_symlink_metadata_parent_denies(self):
        (self.root/'.kandev').rmdir();outside=self.base/'outside';outside.mkdir();(self.root/'.kandev').symlink_to(outside)
        with self.assertRaises(OSError):capture.capture(self.root,self.env,self.root,self.fake_fetch)
        self.assertEqual(list(outside.iterdir()),[])
    def test_status_wrong_job_denies_before_receive(self):
        def wrong(operation,fd):
            result=self.fake_fetch(operation,fd)
            out=os.open('status.stdout',os.O_WRONLY|os.O_TRUNC,dir_fd=fd)
            with os.fdopen(out,'wb') as f:f.write(json.dumps({'id':'foreign'}).encode())
            return result
        with self.assertRaises(RuntimeError):capture.capture(self.root,self.env,self.root,wrong)
        self.assertEqual(self.calls,['status'])
    def test_unknown_profile_names_and_values_are_redacted(self):
        result=capture.markers(b'The following profiles are active: "sensitive-context"\nprivate-secret=synthetic\n')
        self.assertEqual(result['other_active_profile_marker_count_redacted'],1)
        self.assertNotIn('sensitive-context',json.dumps(result));self.assertNotIn('private-secret',json.dumps(result))
    def test_nonfailed_status_is_not_called_original_failure(self):
        def wrong(operation,fd):
            result=self.fake_fetch(operation,fd)
            raw=json.dumps({'id':capture.JOB,'state':'RUNNING','cleaned':False}).encode()
            out=os.open('status.stdout',os.O_WRONLY|os.O_TRUNC,dir_fd=fd)
            with os.fdopen(out,'wb') as f:f.write(raw)
            result['files']['status.stdout'].update(bytes=len(raw),sha256=capture.sha(raw));return result
        with self.assertRaises(RuntimeError):capture.capture(self.root,self.env,self.root,wrong)
        self.assertEqual(self.calls,['status'])
    def fake_process(self,stdout=b'owned fixture',stderr=b'',code=1):
        class Process:
            def __init__(self):
                self.killed=False;self.done=False
                for label,data in (('stdout',stdout),('stderr',stderr)):
                    reader,writer=os.pipe();os.write(writer,data);os.close(writer)
                    setattr(self,label,os.fdopen(reader,'rb'))
            def wait(self,timeout=None):self.done=True;return code
            def poll(self):return code if self.done else None
            def kill(self):self.killed=True;self.done=True
        return Process()
    def test_actual_fetch_path_is_bounded_private_and_preserves_exit_one(self):
        directory=self.base/'fetch';directory.mkdir(mode=0o700);fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        process=self.fake_process();commands=[]
        def executor(argv,**kwargs):commands.append(argv);return process
        try:result=capture.fetch('receive',fd,executor)
        finally:os.close(fd)
        self.assertEqual(commands,[['docker','kandev','testcontainers','receive',capture.JOB]])
        self.assertEqual(result['exit'],1);self.assertFalse(process.killed)
        for path in directory.iterdir():self.assertEqual(path.stat().st_mode&0o777,0o600)
    def test_actual_fetch_timeout_keeps_partial_files_and_only_kills_owned_request(self):
        directory=self.base/'fetch';directory.mkdir(mode=0o700);fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        process=self.fake_process()
        try:
            with mock.patch.object(capture.time,'monotonic',side_effect=[0,61]),self.assertRaises(RuntimeError):
                capture.fetch('receive',fd,lambda *a,**k:process)
        finally:os.close(fd)
        self.assertTrue(process.killed);self.assertEqual({p.name for p in directory.iterdir()},{'receive.stdout','receive.stderr'})
    def test_actual_fetch_aggregate_limit_denies_and_never_retries(self):
        directory=self.base/'fetch';directory.mkdir(mode=0o700);fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        process=self.fake_process(stdout=b'over-limit');calls=[]
        def executor(*a,**k):calls.append(True);return process
        try:
            with mock.patch.object(capture,'MAX_CAPTURE',4),self.assertRaises(RuntimeError):capture.fetch('receive',fd,executor)
        finally:os.close(fd)
        self.assertTrue(process.killed);self.assertEqual(calls,[True])
    def test_status_transport_failure_never_requests_receive(self):
        def failed(operation,fd):
            result=self.fake_fetch(operation,fd);result['exit']=78;return result
        with self.assertRaises(RuntimeError):capture.capture(self.root,self.env,self.root,failed)
        self.assertEqual(self.calls,['status'])
    def test_captured_stderr_drift_denies_before_receipt(self):
        def replaced(operation,fd):
            result=self.fake_fetch(operation,fd)
            if operation=='receive':
                out=os.open('status.stderr',os.O_WRONLY|os.O_TRUNC,dir_fd=fd)
                with os.fdopen(out,'wb') as f:f.write(b'changed retained output')
            return result
        with self.assertRaises(RuntimeError):capture.capture(self.root,self.env,self.root,replaced)
        self.assertFalse((self.root/'.kandev'/capture.DIRECTORY/'receipt.json').exists())

    def stderr_fetch(self,operation,fd):
        result=self.fake_fetch(operation,fd)
        if operation=='receive':
            for label,raw in (('stdout',b'no configuration markers here'),('stderr',
                b'The following 1 profile is active: "test"\n'
                b'Could not resolve placeholder \'INATrace.auth.accessTokenCookieName\' in private-value\n')):
                name=operation+'.'+label
                out=os.open(name,os.O_WRONLY|os.O_TRUNC,dir_fd=fd)
                with os.fdopen(out,'wb') as f:f.write(raw)
                result['files'][name].update(bytes=len(raw),sha256=capture.sha(raw))
        return result

    def test_stderr_only_markers_are_not_silently_lost(self):
        result=capture.capture(self.root,self.env,self.root,self.stderr_fetch)
        self.assertEqual(result['marker_stream_scope'],'stdout_and_stderr')
        self.assertEqual(result['sanitized_markers_by_stream']['stdout']['known_test_active_profile_marker_count'],0)
        self.assertEqual(result['sanitized_markers_by_stream']['stderr']['known_test_active_profile_marker_count'],1)
        self.assertEqual(result['sanitized_existing_log_markers']['known_unresolved_property_counts']['INATrace.auth.accessTokenCookieName'],1)
        self.assertNotIn('private-value',json.dumps(result))

    def test_existing_capture_summary_has_no_fetch_writes_or_replay(self):
        capture.capture(self.root,self.env,self.root,self.stderr_fetch)
        directory=self.root/'.kandev'/capture.DIRECTORY
        before={p.name:(p.stat().st_ino,p.read_bytes(),p.stat().st_mtime_ns) for p in directory.iterdir()}
        # Retained old receipts need not have v2 marker fields.
        receipt=directory/'receipt.json';old=json.loads(receipt.read_bytes())
        old.pop('marker_stream_scope');old.pop('sanitized_markers_by_stream')
        receipt.write_text(json.dumps(old));before['receipt.json']=(receipt.stat().st_ino,receipt.read_bytes(),receipt.stat().st_mtime_ns)
        with mock.patch.object(capture.subprocess,'Popen',side_effect=AssertionError('no broker request')):
            result=capture.summarize_existing(self.root,self.env,self.root)
        self.assertEqual(result['files_written'],0);self.assertEqual(result['broker_operations'],0)
        self.assertFalse(result['fresh_broker_binding_asserted']);self.assertFalse(result['profile_root_cause_proved'])
        self.assertEqual(result['sanitized_existing_log_markers']['known_test_active_profile_marker_count'],1)
        self.assertEqual(self.calls,['status','receive'])
        after={p.name:(p.stat().st_ino,p.read_bytes(),p.stat().st_mtime_ns) for p in directory.iterdir()}
        self.assertEqual(before,after);self.assertNotIn('private-value',json.dumps(result))

    def test_existing_capture_summary_missing_directory_never_creates_it(self):
        with self.assertRaises(FileNotFoundError):capture.summarize_existing(self.root,self.env,self.root)
        self.assertEqual(list((self.root/'.kandev').iterdir()),[]);self.assertEqual(self.calls,[])

    def test_existing_capture_summary_wrong_identity_denies_before_read(self):
        with mock.patch.object(capture.os,'open') as opened,self.assertRaises(RuntimeError):
            capture.summarize_existing(self.root,dict(self.env,KANDEV_SESSION_ID='foreign'),self.root)
        opened.assert_not_called()

    def test_existing_summary_rejects_stream_drift_and_symlink(self):
        capture.capture(self.root,self.env,self.root,self.stderr_fetch)
        stderr=self.root/'.kandev'/capture.DIRECTORY/'receive.stderr'
        original=stderr.read_bytes();stderr.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):capture.summarize_existing(self.root,self.env,self.root)
        stderr.write_bytes(original);stderr.unlink();stderr.symlink_to('/dev/null')
        with self.assertRaises(OSError):capture.summarize_existing(self.root,self.env,self.root)

    def test_existing_summary_wrong_job_receipt_is_not_exact_job_evidence(self):
        capture.capture(self.root,self.env,self.root,self.stderr_fetch)
        path=self.root/'.kandev'/capture.DIRECTORY/'receipt.json';receipt=json.loads(path.read_bytes())
        receipt['job_id']='foreign';path.write_text(json.dumps(receipt))
        with self.assertRaises(RuntimeError):capture.summarize_existing(self.root,self.env,self.root)

if __name__=='__main__':
    import unittest
    unittest.main()
