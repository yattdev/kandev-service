"""Synthetic installation/CAS tests; never use Docker or application state."""
import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('combined_installer',ROOT/'scripts/install-test-worker-combined.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class PublicationTests(unittest.TestCase):
    def test_unpublished_source_stops_before_any_docker_or_evidence_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);names=set(m.FILES)|set(m.TESTS)|{'scripts/install-test-worker-combined.py'}
            for name in names:
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'new synthetic source')
            manifest={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names}
            (root/'review.json').write_text(json.dumps(manifest))
            for name in ('preserve.json','validation.json'):(root/name).write_text('{}')
            args=['installer','--reviewed-manifest',str(root/'review.json'),'--preserve-owner',str(root/'preserve.json'),
                  '--validation-receipt',str(root/'validation.json'),'--evidence',str(root/'receipt.json'),'--install']
            def git_only(argv,data=None):
                self.assertEqual(argv[0],'git')
                return b'main\n' if 'branch' in argv else b'old committed source'
            with mock.patch.object(m,'ROOT',root),mock.patch.object(sys,'argv',args), \
                 mock.patch.object(m,'run',side_effect=git_only),mock.patch.object(m,'call') as operation:
                with self.assertRaisesRegex(RuntimeError,'publication required'):m.main()
                operation.assert_not_called();self.assertFalse((root/'receipt.json').exists())

    def test_deployment_lock_excludes_concurrent_operators(self):
        with tempfile.TemporaryDirectory() as tmp,mock.patch.dict(os.environ,{'KANDEV_DEPLOY_LOCK':str(Path(tmp)/'gate.lock')}):
            with m.deployment_lock():
                with self.assertRaises(BlockingIOError):
                    with m.deployment_lock():self.fail('concurrent lock was accepted')
            with m.deployment_lock():pass

    def test_red_suite_needs_explicit_bound_owner_exception(self):
        hashes={'synthetic':'a'*64}
        receipt={'source_sha256':hashes,'command':'bash test.sh','exit':1,'failures':['USER','LOGNAME']}
        for fake in (None,True,'approved',{'authority':'instance-owner'}):
            with self.assertRaises(RuntimeError):m.validate_receipt({**receipt,'explicit_owner_exception':fake},hashes)
        with self.assertRaises(RuntimeError):m.validate_receipt({**receipt,'exit':0},hashes)
        m.validate_receipt({**receipt,'exit':0,'failures':[]},hashes)
        with self.assertRaises(RuntimeError):m.validate_receipt({**receipt,'source_sha256':{}},hashes)

    def test_owner_exception_never_covers_additional_failures(self):
        hashes={'synthetic':'a'*64}
        receipt={'source_sha256':hashes,'command':'bash test.sh','exit':1,
                 'failures':sorted(m.ACCEPTED_EXISTING_FAILURES),
                 'explicit_owner_exception':{'authority':'instance-owner','reference':'synthetic unit-test owner instruction only',
                                            'scope':'publish-and-install-this-reviewed-worker-revision'}}
        m.validate_receipt(receipt,hashes)
        with self.assertRaises(RuntimeError):
            m.validate_receipt({**receipt,'failures':receipt['failures']+['additional unapproved failure']},hashes)


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='combined-installer-fixture-');self.root=Path(self.temp.name)
        self.data=self.root/'state';self.data.mkdir();(self.data/'native-bindings').mkdir()
        self.controls=self.root/'bin';self.controls.mkdir()
        self.base=self.root/'config/policy.json';self.base.parent.mkdir()
        self.enabled=b'{"version":1,"enabled":true}\n';self.base.write_bytes(self.enabled);self.base.chmod(0o444)
        self.selected=self.data/'activation/selected-source-v6.json';self.selected.parent.mkdir()
        self.selected.write_bytes(b'{"old":"public fixture"}\n');self.selected.chmod(0o444)
        self.files={}
        for name in ('kandev-test-worker.py','kandev-agent-docker-operations.py','kandev-agent-docker-broker','kandev-agent-docker-client'):
            path=self.controls/name;path.write_bytes(b'old synthetic code');path.chmod(0o555)
            new=b'new public code '+name.encode()
            self.files[name]={'bytes':base64.b64encode(new).decode(),'sha256':hashlib.sha256(new).hexdigest()}
        self.binding={'owner':'synthetic-exact-owner','broker':{'mnt':'synthetic-mount','pidns':'synthetic-pid','userns':'synthetic-user'}}
        source=m.HELPER.replace('/etc/kandev/test-workers.json',str(self.base)).replace('/data/test-workers',str(self.data)).replace('/usr/local/bin',str(self.controls))
        self.definitions,self.dispatch=source.split('request=json.load(sys.stdin);',1)
        self.dispatch='request=json.load(sys.stdin);'+self.dispatch
        self.namespace={'__name__':'fixture'};exec(compile(self.definitions,'<reviewed-helper-definitions>','exec'),self.namespace)
        self.namespace['binding']=lambda:self.binding
        self.root_fstat=os.fstat;self.root_lstat=Path.lstat
        self.patches=contextlib.ExitStack()
        def owned(stat):
            values=list(stat);values[4]=0;return os.stat_result(values)
        self.patches.enter_context(mock.patch.object(os,'fstat',side_effect=lambda fd:owned(self.root_fstat(fd))))
        self.patches.enter_context(mock.patch.object(Path,'lstat',autospec=True,side_effect=lambda path:owned(self.root_lstat(path))))
        self.patches.enter_context(mock.patch.object(os,'getuid',return_value=0))

    def tearDown(self):
        self.patches.close();self.temp.cleanup()

    def phase(self,name,**fields):
        request={'phase':name,'operation_id':'11111111-1111-4111-8111-111111111111','preserve_owner':{},**fields}
        with mock.patch.object(sys,'stdin',io.StringIO(json.dumps(request))),mock.patch.object(sys,'stdout',io.StringIO()) as stdout:
            exec(compile(self.dispatch,'<reviewed-helper-dispatch>','exec'),self.namespace)
            return json.loads(stdout.getvalue())

    def stage(self):
        before={name:hashlib.sha256((self.controls/name).read_bytes()).hexdigest() for name in self.files}
        gate=self.phase('gate',expected_base_sha256=hashlib.sha256(self.enabled).hexdigest(),
            expected_selected_sha256=hashlib.sha256(self.selected.read_bytes()).hexdigest(),expected_controls=before,
            files=self.files,binding=self.binding)
        selected={'control_sha256':self.files['kandev-test-worker.py']['sha256'],
                  'input_accounting':m.ACCOUNTING,'base_policy_sha256':hashlib.sha256(self.enabled).hexdigest()}
        common={'disabled_policy_sha256':gate['disabled_policy_sha256'],'enabled_policy_sha256':hashlib.sha256(self.enabled).hexdigest(),'binding':self.binding}
        self.phase('install',files=self.files,selected_policy=selected,**common)
        return common

    def enable_fields(self,common):
        return {**common,'expected_controls':{name:record['sha256'] for name,record in self.files.items()},
                'enabled_policy_bytes':base64.b64encode(self.enabled).decode()}

    def test_failure_after_enabling_retains_disabled_policy_and_new_controls(self):
        common=self.stage();disabled=self.base.read_bytes()
        with mock.patch.object(self.namespace['runpy'],'run_path',return_value={'installation_preflight':mock.Mock(side_effect=RuntimeError('synthetic bootstrap failure'))}):
            with self.assertRaisesRegex(RuntimeError,'bootstrap failure'):self.phase('enable',**self.enable_fields(common))
        self.assertEqual(self.base.read_bytes(),disabled)
        self.assertFalse(json.loads(self.base.read_bytes())['enabled'])
        self.assertEqual(hashlib.sha256((self.controls/'kandev-test-worker.py').read_bytes()).hexdigest(),self.files['kandev-test-worker.py']['sha256'])

    def test_mode_drift_denies_before_enabling(self):
        common=self.stage();disabled=self.base.read_bytes();(self.controls/'kandev-agent-docker-broker').chmod(0o555&~0o111)
        with self.assertRaises(RuntimeError):self.phase('enable',**self.enable_fields(common))
        self.assertEqual(self.base.read_bytes(),disabled)

    def test_lost_host_validation_after_enable_holds_gate_without_code_rollback(self):
        common=self.stage()
        with mock.patch.object(self.namespace['runpy'],'run_path',return_value={
                'installation_preflight':lambda:{'enabled':True}}):
            self.phase('enable',**self.enable_fields(common))
        self.assertTrue(json.loads(self.base.read_bytes())['enabled'])
        namespaces={'mnt':'synthetic-mount','pid':'synthetic-pid','user':'synthetic-user'}
        with mock.patch.object(os,'readlink',side_effect=lambda name:namespaces[str(name).rsplit('/',1)[1]]):
            result=self.phase('hold-disabled',**common)
        self.assertTrue(result['disabled_confirmed'])
        self.assertFalse(json.loads(self.base.read_bytes())['enabled'])
        self.assertEqual(hashlib.sha256((self.controls/'kandev-test-worker.py').read_bytes()).hexdigest(),
                         self.files['kandev-test-worker.py']['sha256'])

    def test_live_binding_drift_denies_gate_before_mutation(self):
        before=self.base.read_bytes()
        with self.assertRaises(RuntimeError):self.phase('gate',expected_base_sha256=hashlib.sha256(before).hexdigest(),binding={'wrong':'owner'},files=self.files)
        self.assertEqual(self.base.read_bytes(),before)
        self.assertFalse((self.data/'control-backups').exists())


if __name__=='__main__':unittest.main()
