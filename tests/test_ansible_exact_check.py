"""Own synthetic execution boundary. No engine, hosts or native identity used."""
import configparser
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import subprocess
import types
import unittest
from unittest import mock

REPO=Path(__file__).resolve().parents[1]
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
g=load('exec_check',REPO/'scripts/kandev-ansible-exact-check.py')
p=load('exec_check_provision',REPO/'scripts/provision-ansible-exact-check.py')

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ansible-exact-check-');self.root=Path(self.tmp.name)
        dep=self.root/g.DEPENDENCY;dep.mkdir()
        (dep/'guard.py').write_bytes((REPO/'scripts/kandev-ansible-check.py').read_bytes())
        self.lib=g.library(self.root)
    def tearDown(self):self.tmp.cleanup()
    def selection(self,repo='inno-staging',prefix='coup-docker',suffix='staging',target='staging10'):
        return self.lib.request(self.root/repo,['-i','inventory','-l',target,prefix+'-'+suffix+'.yml','--check'],self.root)
    def test_all_eight_commands_are_exact_check_only_without_extra_vars(self):
        for repo,suffix,target in (('inno-staging','staging','staging10'),('inno-prod','prod','prod17')):
            for prefix in self.lib.PLAYS:
                selected=self.selection(repo,prefix,suffix,target);argv=g.command(self.lib,selected,self.root)
                self.assertEqual(argv[-1],'--check');self.assertEqual(argv[3:5],['-l',target])
                self.assertEqual(len(argv),7);self.assertNotIn('--extra-vars',argv)
                self.assertIn(g.DEPENDENCY,argv[2]);self.assertIn(g.DEPENDENCY,argv[5])
    def test_extra_variable_flags_are_denied(self):
        with self.assertRaises(self.lib.Denied):self.lib.request(self.root/'inno-staging',self.selection()['argv']+['-e','x=y'],self.root)
    def test_wrong_host_is_denied(self):
        with self.assertRaises(self.lib.Denied):self.selection(target='all')
    def test_cross_environment_play_is_denied(self):
        with self.assertRaises(self.lib.Denied):self.selection(suffix='prod')
    def test_arbitrary_playbook_path_is_denied(self):
        with self.assertRaises(self.lib.Denied):self.selection(prefix='../coup-docker')
    def test_modified_dependency_cannot_load(self):
        (self.root/g.DEPENDENCY/'guard.py').write_bytes(b'not reviewed')
        with self.assertRaises(RuntimeError):g.library(self.root)
    def test_symlink_dependency_cannot_load(self):
        path=self.root/g.DEPENDENCY/'guard.py';path.unlink();path.symlink_to(REPO/'scripts/kandev-ansible-check.py')
        with self.assertRaises(RuntimeError):g.library(self.root)
    def test_nonempty_plugin_directory_denies(self):
        path=self.root/'plugins';path.mkdir(mode=0o500)
        path.chmod(0o700);(path/'untrusted.py').write_text('fixture');path.chmod(0o500)
        with self.assertRaises(self.lib.Denied):g.empty_directory(path,self.lib.require)
    def test_empty_private_plugin_directory_passes(self):
        path=self.root/'plugins';path.mkdir(mode=0o500);g.empty_directory(path,self.lib.require)
    def test_symlink_plugin_directory_denies(self):
        target=self.root/'target';target.mkdir(mode=0o500);path=self.root/'plugins';path.symlink_to(target)
        with self.assertRaises(self.lib.Denied):g.empty_directory(path,self.lib.require)
    def test_environment_uses_explicit_gathering_and_no_inherited_secrets(self):
        with mock.patch.dict(os.environ,{'ANSIBLE_CONFIG':'/foreign','SSH_AUTH_SOCK':'/foreign','TOKEN':'opaque-test'},clear=False):
            env=g.environment(self.lib,self.root/'run',self.root,self.root/g.CAP_NAME)
        self.assertEqual(env['ANSIBLE_GATHERING'],'explicit');self.assertEqual(env['ANSIBLE_VERBOSITY'],'0')
        self.assertNotIn('SSH_AUTH_SOCK',env);self.assertNotIn('TOKEN',env)
        self.assertEqual(env['ANSIBLE_CONFIG'],str(self.root/g.CAP_NAME/'ansible.cfg'))
    def dispatch(self,executor,recheck=lambda:None):
        cap=self.root/'execution';cap.mkdir(mode=0o700);(cap/'runs').mkdir(mode=0o700)
        result=g.dispatch(self.lib,self.selection(),self.root,cap,'test-policy',recheck,executor)
        run=next((cap/'runs').iterdir());return result,run
    def test_exact_dispatch_calls_stub_engine_and_retains_real_nonzero_exit(self):
        called=[];checks=[]
        def executor(argv,**kwargs):called.append((argv,kwargs));return types.SimpleNamespace(returncode=2)
        code,run=self.dispatch(executor,lambda:checks.append(True))
        self.assertEqual(code,2);self.assertEqual(len(called),1);self.assertEqual(len(checks),2)
        self.assertEqual(called[0][0],g.command(self.lib,self.selection(),self.root))
        self.assertEqual(called[0][1]['stdin'],-3)
        self.assertEqual({x.name for x in run.iterdir()},{'home','tmp','state','prepared.json','requested.json','completed.json'})
        receipt=json.loads((run/'completed.json').read_bytes());self.assertEqual(receipt['exit'],2)
        self.assertFalse(receipt['profile_or_extra_variables']);self.assertFalse(receipt['automatic_retry'])
    def test_pre_dispatch_drift_never_calls_executor(self):
        called=[]
        def drift():raise RuntimeError('synthetic drift')
        with self.assertRaises(RuntimeError):self.dispatch(lambda *a,**k:called.append(True),drift)
        self.assertEqual(called,[])
        run=next((self.root/'execution/runs').iterdir());self.assertFalse((run/'requested.json').exists())
    def test_uncertain_executor_is_not_retried_and_keeps_unknown_journal(self):
        called=[]
        def failed(*a,**k):called.append(True);raise OSError('synthetic engine issue')
        with self.assertRaises(OSError):self.dispatch(failed)
        run=next((self.root/'execution/runs').iterdir())
        self.assertEqual(called,[True]);self.assertTrue((run/'requested.json').exists());self.assertTrue((run/'unknown.json').exists())
        self.assertFalse((run/'completed.json').exists())
    def test_journal_never_overwrites_existing_record(self):
        g.append(self.root,'fixture.json',{'x':1})
        with self.assertRaises(FileExistsError):g.append(self.root,'fixture.json',{'x':2})
        self.assertEqual(json.loads((self.root/'fixture.json').read_bytes()),{'x':1})
    def test_timeout_keeps_unknown_and_never_retries(self):
        called=[]
        def timeout(*a,**k):
            called.append(k['timeout']);raise subprocess.TimeoutExpired('fixture engine',1800)
        with self.assertRaises(subprocess.TimeoutExpired):self.dispatch(timeout)
        run=next((self.root/'execution/runs').iterdir())
        self.assertEqual(called,[1800]);self.assertTrue((run/'unknown.json').exists());self.assertFalse((run/'completed.json').exists())
    def test_symlink_run_parent_cannot_redirect_controller_writes(self):
        cap=self.root/'execution';cap.mkdir(mode=0o700)
        outside=self.root/'outside';outside.mkdir();(cap/'runs').symlink_to(outside)
        with self.assertRaises(OSError):g.private_run(cap,self.lib.require)
        self.assertEqual(list(outside.iterdir()),[])
    def test_wrong_mode_run_parent_is_denied(self):
        cap=self.root/'execution';cap.mkdir(mode=0o700);(cap/'runs').mkdir(mode=0o755)
        with self.assertRaises(self.lib.Denied):g.private_run(cap,self.lib.require)
        self.assertEqual(list((cap/'runs').iterdir()),[])
    def test_configuration_closes_plugins_and_implicit_fact_gathering(self):
        cfg=configparser.ConfigParser();cfg.read_string(p.configuration().decode())
        self.assertEqual(cfg['defaults']['gathering'],'explicit')
        self.assertEqual(cfg['defaults']['vars_plugins_enabled'],'')
        self.assertEqual(cfg['defaults']['collections_scan_sys_path'],'False')
        for name in p.PLUGINS:self.assertEqual(cfg['defaults'][name],p.ROOT+'/'+p.NAME+'/empty')
        self.assertEqual(cfg['inventory']['enable_plugins'],'ini')
        self.assertEqual(cfg['ssh_connection']['ssh_args'],'-F '+p.ROOT+'/'+p.DEPENDENCY+'/ssh_config')
    def validation_fixture(self,gather=None):
        dep=self.root/g.DEPENDENCY;(dep/'empty').mkdir(mode=0o500)
        (dep/'view/inno-staging').mkdir(parents=True)
        document=[{'hosts':'staging10','gather_facts':gather}]
        (dep/'view/inno-staging/fixture.yml').write_text(json.dumps(document))
        raw=b'owned fixture policy';(dep/'policy.json').write_bytes(raw)
        cap=self.root/'execution';cap.mkdir();(cap/'empty').mkdir(mode=0o500);(cap/'bin').mkdir()
        files={}
        for name in ('guard.py','bin/ansible-playbook','ansible.cfg','PUBLIC-CONTRACT.md'):
            (cap/name).write_bytes(b'owned fixture\n');files[name]=g.sha(b'owned fixture\n')
        policy={'schema':'ansible-exact-check-execution-v1','task_id':self.lib.TASK,'session_id':self.lib.SESSION,
          'workspace_id':self.lib.WORKSPACE,'heads':self.lib.HEADS,'mode':g.MODE,'files':files}
        (cap/'policy.json').write_text(json.dumps(policy))
        old={'capability_files':{'view/inno-staging/fixture.yml':'unused'},'profiles':{'fixture':{'state':'INPUTS_REQUIRED'}}}
        lib=types.SimpleNamespace(TASK=self.lib.TASK,SESSION=self.lib.SESSION,WORKSPACE=self.lib.WORKSPACE,
          HEADS=self.lib.HEADS,regular=self.lib.regular,require=self.lib.require,yaml=self.lib.yaml,
          read_policy=lambda path:(old,g.sha(raw)),source_and_runtime=lambda *a:{'entries':['inno-staging/fixture.yml']})
        return cap,lib,g.sha(raw)
    def test_full_validation_accepts_no_data_policy_without_data_gate(self):
        cap,lib,pin=self.validation_fixture()
        with mock.patch.object(g,'POLICY_SHA',pin):old,_=g.validate(lib,self.root,cap)
        self.assertEqual(old['profiles']['fixture']['state'],'INPUTS_REQUIRED')
    def test_full_validation_denies_explicit_fact_gathering(self):
        cap,lib,pin=self.validation_fixture(True)
        with mock.patch.object(g,'POLICY_SHA',pin),self.assertRaises(self.lib.Denied):g.validate(lib,self.root,cap)
    def test_full_validation_denies_unexpected_view_directory(self):
        cap,lib,pin=self.validation_fixture();(self.root/g.DEPENDENCY/'view/unreviewed').mkdir()
        with mock.patch.object(g,'POLICY_SHA',pin),self.assertRaises(self.lib.Denied):g.validate(lib,self.root,cap)
    def test_full_validation_denies_control_config_drift(self):
        cap,lib,pin=self.validation_fixture();(cap/'ansible.cfg').write_bytes(b'changed')
        with mock.patch.object(g,'POLICY_SHA',pin),self.assertRaises(self.lib.Denied):g.validate(lib,self.root,cap)
    def fixture(self):
        old=p.previous();root=self.root/'task';root.mkdir();base=root/old.BASE;base.mkdir()
        admission={'task_id':old.TASK,'session_id':old.SESSION,'task_root':str(root),'files':{}}
        raw=json.dumps(admission).encode();(base/'admission.json').write_bytes(raw)
        dep=root/p.DEPENDENCY;dep.mkdir();(dep/'guard.py').write_bytes((REPO/'scripts/kandev-ansible-check.py').read_bytes())
        dependency_policy=b'{"fixture_only":true}\n'
        (dep/'policy.json').write_bytes(dependency_policy)
        policy=json.dumps({'schema':'ansible-exact-check-execution-v1','mode':g.MODE}).encode()
        files={name:old.encoded(policy if name=='policy.json' else b'fixture\n',0o500 if name.startswith('bin/') else 0o400)
               for name in ('guard.py','bin/ansible-playbook','ansible.cfg','policy.json','PUBLIC-CONTRACT.md')}
        data={'request_id':p.REQUEST,'task_id':old.TASK,'session_id':old.SESSION,'target_root':str(root),'target_name':p.NAME,'files':files}
        code=p.writer(old).replace(p.ROOT,str(root)).replace(old.BASE_SHA,hashlib.sha256(raw).hexdigest()).replace('==1000','==os.getuid()')
        # Only this owned fixture changes the copied dependency hash. It is not
        # an authentic admission, identity substitution or production policy.
        code=code.replace(p.POLICY_SHA,hashlib.sha256(dependency_policy).hexdigest())
        return root,data,code
    def run_writer(self,data,code):
        output=io.StringIO()
        with mock.patch('sys.stdin',io.StringIO(json.dumps(data))),redirect_stdout(output):exec(compile(code,'<owned provision fixture>','exec'),{'__name__':'fixture'})
        return json.loads(output.getvalue())
    def test_writer_provisions_only_new_five_file_surface(self):
        root,data,code=self.fixture();receipt=self.run_writer(data,code)
        self.assertEqual(receipt['files'],5);self.assertTrue(receipt['host_dispatch_authorized'])
        self.assertFalse(receipt['existing_files_modified']);self.assertEqual(receipt['original_caller_acceptance'],'NOT_RUN')
    def test_writer_rejects_existing_target(self):
        root,data,code=self.fixture();self.run_writer(data,code)
        with self.assertRaises(FileExistsError):self.run_writer(data,code)
    def test_writer_rejects_foreign_caller_binding(self):
        root,data,code=self.fixture();data['session_id']='foreign'
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
        self.assertFalse((root/p.NAME).exists())
    def test_writer_rejects_dependency_drift(self):
        root,data,code=self.fixture();(root/p.DEPENDENCY/'guard.py').write_bytes(b'drift')
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
        self.assertFalse((root/p.NAME).exists())

if __name__=='__main__':unittest.main()
