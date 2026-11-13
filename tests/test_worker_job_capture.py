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

if __name__=='__main__':
    import unittest
    unittest.main()
