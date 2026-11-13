"""New additive-reader tests: owned temporary captures only, no real task/log."""
import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest import mock

HERE=Path(__file__).resolve().parent
SOURCE=HERE/'owner-existing-summary-candidate.py.txt'
h=types.ModuleType('additive_existing_capture_candidate')
exec(compile(SOURCE.read_bytes(),str(SOURCE),'exec'),h.__dict__)

def sha(raw):return hashlib.sha256(raw).hexdigest()

class ExistingSummaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='c6-existing-summary-synthetic-')
        self.base=Path(self.temp.name);self.root=self.base/'task';self.root.mkdir(mode=0o700)
        self.parent=self.root/'.kandev';self.parent.mkdir(mode=0o700)
        self.capture=self.parent/h.DIRECTORY;self.capture.mkdir(mode=0o700)
        self.env={'KANDEV_TASK_ID':h.TASK,'KANDEV_SESSION_ID':h.SESSION}
        self.streams={'status.stdout':json.dumps({'id':h.JOB,'state':'FAILED','cleaned':True}).encode(),
            'status.stderr':b'PRIVATE_SYNTHETIC_BODY',
            'receive.stdout':b'profiles are inactive: "test"\nThe following 1 profile is active: "test"\nPRIVATE_SYNTHETIC_BODY',
            'receive.stderr':b'The following 2 profiles are active: "test", "PRIVATE_SYNTHETIC_PROFILE"'}
        self.write_capture()
    def tearDown(self):
        self.temp.cleanup();self.assertFalse(self.base.exists())
    def write_capture(self,receive_exit=1):
        receipt={'job_id':h.JOB,'state':'RETAINED_FAILED_JOB_OUTPUT_CAPTURED_NOT_REEXECUTED'}
        for op,code in (('status',0),('receive',receive_exit)):
            files={}
            for suffix in ('stdout','stderr'):
                name=op+'.'+suffix;raw=self.streams[name]
                path=self.capture/name;path.write_bytes(raw);path.chmod(0o600)
                files[name]={'bytes':len(raw),'sha256':sha(raw)}
            receipt[op]={'operation':op,'exit':code,'files':files}
        self.receipt=(json.dumps(receipt,sort_keys=True)+'\n').encode()
        path=self.capture/'receipt.json';path.write_bytes(self.receipt);path.chmod(0o600)
        self.receipt_sha=sha(self.receipt)
    def run_summary(self,env=None,cwd=None):
        # Test-only receipt pin/root inputs bind ONLY this owned synthetic root.
        with mock.patch.object(h,'RECEIPT_SHA',self.receipt_sha):
            return h._summarize_existing(root=self.root,env=self.env if env is None else env,
                                        cwd=self.root if cwd is None else cwd)
    def snapshot(self):
        return {str(p.relative_to(self.root)):(p.lstat().st_ino,p.lstat().st_mode,p.lstat().st_size,
                 p.lstat().st_mtime_ns,sha(p.read_bytes()) if p.is_file() else None)
                for p in self.root.rglob('*')}
    def test_verified_both_stream_summary_is_additive_read_only_and_redacted(self):
        before=self.snapshot();result=self.run_summary()
        self.assertEqual(result['candidate_banner_text_summary']['totals']['known_test_active_banner_text_candidates'],2)
        self.assertEqual(result['input_receipt_sha256'],self.receipt_sha)
        self.assertTrue(result['accepted_V2_receipt_preserved']);self.assertFalse(result['original_test_pass'])
        self.assertFalse(result['fresh_broker_binding_asserted']);self.assertFalse(result['profile_root_cause_proved'])
        self.assertEqual(result['files_written'],0);self.assertEqual(result['broker_operations'],0)
        self.assertNotIn('PRIVATE_SYNTHETIC',json.dumps(result));self.assertEqual(before,self.snapshot())
    def test_exact_receipt_pin_is_required_before_decode_or_projection(self):
        with mock.patch.object(h,'RECEIPT_SHA','0'*64),mock.patch.dict(h._parser,{'project':mock.Mock()}) as unused:
            with self.assertRaises(RuntimeError):h._summarize_existing(root=self.root,env=self.env,cwd=self.root)
            h._parser['project'].assert_not_called()
    def test_wrong_task_session_or_cwd_denies_before_open(self):
        for env,cwd in (({**self.env,'KANDEV_TASK_ID':'foreign'},self.root),
                        ({**self.env,'KANDEV_SESSION_ID':'foreign'},self.root),(self.env,self.base)):
            with self.subTest(env=env,cwd=cwd),mock.patch.object(h.os,'open') as opened:
                with self.assertRaises(RuntimeError):self.run_summary(env,cwd)
                opened.assert_not_called()
    def test_missing_capture_does_not_create_it(self):
        for path in self.capture.iterdir():path.unlink()
        self.capture.rmdir();before=self.snapshot()
        with self.assertRaises(OSError):self.run_summary()
        self.assertEqual(before,self.snapshot());self.assertFalse(self.capture.exists())
    def test_symlink_stream_denies(self):
        path=self.capture/'receive.stdout';path.unlink();path.symlink_to(self.capture/'receive.stderr')
        with self.assertRaises(OSError):self.run_summary()
    def test_hardlinked_stream_denies(self):
        os.link(self.capture/'receive.stdout',self.base/'own-hardlink')
        with self.assertRaises(RuntimeError):self.run_summary()
    def test_fifo_stream_denies_without_blocking(self):
        path=self.capture/'receive.stdout';path.unlink();os.mkfifo(path,0o600)
        with self.assertRaises(RuntimeError):self.run_summary()
    def test_nonprivate_stream_or_receipt_mode_denies(self):
        for name in ('receive.stdout','receipt.json'):
            path=self.capture/name;path.chmod(0o644)
            try:
                with self.assertRaises(RuntimeError):self.run_summary()
            finally:path.chmod(0o600)
    def test_nonprivate_capture_directory_denies(self):
        self.capture.chmod(0o755)
        with self.assertRaises(RuntimeError):self.run_summary()
    def test_tampered_stream_digest_denies(self):
        (self.capture/'receive.stdout').write_bytes(b'PRIVATE_TAMPER')
        with self.assertRaises(RuntimeError):self.run_summary()
    def test_status_state_cleaned_and_receive_exit_preserved(self):
        for state,cleaned in (('RUNNING',True),('FAILED',False)):
            self.streams['status.stdout']=json.dumps({'id':h.JOB,'state':state,'cleaned':cleaned}).encode()
            self.write_capture()
            with self.assertRaises(RuntimeError):self.run_summary()
        self.streams['status.stdout']=json.dumps({'id':h.JOB,'state':'FAILED','cleaned':True}).encode()
        self.write_capture(receive_exit=0)
        with self.assertRaises(RuntimeError):self.run_summary()
    def test_unexpected_file_names_reject_before_private_read(self):
        value=json.loads(self.receipt);value['receive']['files']['../foreign']=value['receive']['files'].pop('receive.stdout')
        self.receipt=json.dumps(value).encode();self.receipt_sha=sha(self.receipt)
        (self.capture/'receipt.json').write_bytes(self.receipt)
        with self.assertRaises(RuntimeError):self.run_summary()
    def test_combined_stream_budget_remains_bounded(self):
        self.streams['receive.stdout']=b'a'*150;self.streams['receive.stderr']=b'b'*150;self.write_capture()
        with mock.patch.object(h,'MAX_CAPTURE',200),self.assertRaises(RuntimeError):self.run_summary()
    def test_post_projection_stream_or_receipt_change_denies(self):
        original=h._parser['project']
        for name in ('receive.stdout','receipt.json'):
            self.write_capture()
            def adversary(stdout,stderr):
                result=original(stdout,stderr);(self.capture/name).write_bytes(b'own-synthetic-mutation');return result
            with mock.patch.dict(h._parser,{'project':adversary}),self.assertRaises(RuntimeError):self.run_summary()
    def test_replaced_named_capture_directory_denies(self):
        original=h._parser['project']
        def adversary(stdout,stderr):
            result=original(stdout,stderr);self.capture.rename(self.parent/'own-old-capture');self.capture.mkdir(mode=0o700);return result
        with mock.patch.dict(h._parser,{'project':adversary}),self.assertRaises(RuntimeError):self.run_summary()
    def test_owned_descriptors_close_after_success_and_denial(self):
        original=os.open
        for fail in (False,True):
            opened=[]
            def track(*args,**kwargs):
                self.assertEqual(args[1]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC),0)
                fd=original(*args,**kwargs);opened.append(fd);return fd
            with mock.patch.object(h.os,'open',side_effect=track):
                if fail:
                    with mock.patch.object(h,'RECEIPT_SHA','0'*64),self.assertRaises(RuntimeError):
                        h._summarize_existing(root=self.root,env=self.env,cwd=self.root)
                else:self.run_summary()
            for fd in opened:
                with self.assertRaises(OSError):os.fstat(fd)
    def test_only_explicit_read_only_cli_is_admitted(self):
        for argv in ([],['capture'],['--fetch'],['--summarize-existing','--root','foreign']):
            with mock.patch.object(h,'summarize_existing') as summary,contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(h.main(argv),78);summary.assert_not_called()
        with mock.patch.object(h,'summarize_existing',return_value={'files_written':0}) as summary,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(h.main(['--summarize-existing']),0);summary.assert_called_once_with()
            self.assertEqual(json.loads(out.getvalue()),{'files_written':0})
    def test_symlink_parent_directory_denies(self):
        saved=self.base/'own-saved-parent';self.parent.rename(saved);self.parent.symlink_to(saved)
        with self.assertRaises(OSError):self.run_summary()
    def test_cli_failure_never_prints_private_exception_body(self):
        with mock.patch.object(h,'summarize_existing',side_effect=RuntimeError('PRIVATE_SYNTHETIC_EXCEPTION')):
            with contextlib.redirect_stderr(io.StringIO()) as out:
                self.assertEqual(h.main(['--summarize-existing']),78)
            self.assertNotIn('PRIVATE_SYNTHETIC_EXCEPTION',out.getvalue())
    def test_no_capture_fetch_process_network_or_environment_mutation_surface(self):
        tree=ast.parse(SOURCE.read_bytes());imports={n.names[0].name for n in tree.body if isinstance(n,ast.Import)}
        self.assertFalse(imports&{'subprocess','socket','sqlite3'})
        self.assertFalse(hasattr(h,'capture'));self.assertFalse(hasattr(h,'fetch'))
        self.assertEqual(sha(h.PARSER_SOURCE),h.PARSER_SHA)

if __name__=='__main__':unittest.main()
