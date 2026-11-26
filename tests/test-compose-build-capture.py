#!/usr/bin/env python3
"""Private task claims, real native parsers/transport, mocked engine only."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import unittest
from unittest import mock
import uuid

parser = argparse.ArgumentParser()
parser.add_argument('--candidate', action='store_true')
parser.add_argument('--installed', action='store_true')
parser.add_argument('--isolated', action='store_true')
config, rest = parser.parse_known_args()
ROOT = Path(__file__).resolve().parents[1]
if not config.isolated:
    assert config.candidate or config.installed
    bootstrap = '''import pathlib,sys,os,shutil
p=pathlib.Path('/tmp/test-compose-build-capture.py');p.write_bytes(sys.stdin.buffer.read())
if '--candidate' in sys.argv:
 for name in ('kandev-agent-docker-broker','kandev-agent-docker-operations.py','docker','kandev-agent-docker-client'):
  pth=pathlib.Path('/usr/local/bin')/name;shutil.copyfile('/fixture-inputs/'+name,pth);pth.chmod(0o555)
os.execv('/usr/bin/python3',['python3','-I',str(p),'--isolated',*sys.argv[1:]])
'''
    argv = ['bwrap','--unshare-user','--uid','0','--gid','0','--unshare-net','--tmpfs','/',
            '--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
            '--ro-bind','/bin','/bin','--dev','/dev','--dir','/etc',
            '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--dir','/tmp','--dir','/run',
            '--die-with-parent','--clearenv','--setenv','PATH','/usr/local/bin:/usr/bin:/bin',
            '--chdir','/tmp','--ro-bind',str(ROOT/'tests/test-fresh-build-bootstrap.py'),'/tmp/test-fresh-build-bootstrap.py']
    if config.candidate:
        argv += ['--tmpfs','/usr/local/bin']
        for name in ('kandev-agent-docker-broker','docker','kandev-agent-docker-client'):
            argv += ['--ro-bind','/usr/local/bin/'+name,'/fixture-inputs/'+name]
        argv += ['--ro-bind',str(ROOT/'scripts/kandev-agent-docker-operations.py'),'/fixture-inputs/kandev-agent-docker-operations.py']
    argv += ['/usr/bin/python3','-I','-c',bootstrap,'--candidate' if config.candidate else '--installed']
    raise SystemExit(subprocess.run(argv, input=Path(__file__).read_bytes()).returncode)

sys.argv = [sys.argv[0], '--installed', '--isolated']
spec = importlib.util.spec_from_file_location('fresh_fixture','/tmp/test-fresh-build-bootstrap.py')
fixture = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
broker = fixture.broker
sys.argv = [sys.argv[0], *rest]
NEW_ID, OLD_ID = fixture.NEW_ID, fixture.OLD_ID
CONFIG_ID = 'sha256:' + 'e' * 64


class CaptureTests(fixture.FreshBuildTests):
    def setUp(self):
        super().setUp()
        Path('/run/kandev-agent-docker').mkdir(mode=0o700, exist_ok=True)
        self.native_builds = []
        self.native_exit = 0
        self.tag_id = NEW_ID
        self.config_mutation = lambda value: value
        self.metadata_mutation = lambda value: value
        self.operation_id = str(uuid.uuid4())
        self.check_bake_parser = False

    def args(self, operation_id=None):
        return ['kandev','compose-build',operation_id or self.operation_id,
                'compose','--project-name',self.project,*self.request['args'][1:]]

    def metadata(self):
        return {'buildx.build.warnings': {}, 'app': {'buildx.build.ref': 'default/default/privatefixturebuild1234',
                'image.name': 'docker.io/library/' + self.tag,
                'containerimage.digest': NEW_ID, 'containerimage.config.digest': CONFIG_ID,
                'containerimage.descriptor': {'digest':NEW_ID,
                    'mediaType':'application/vnd.oci.image.index.v1+json','size':123}}}

    def command(self, argv, cwd, **kwargs):
        if argv[0] == broker.COMPOSE_PLUGIN:
            self.assertIn('--print',argv)
            result = subprocess.run(argv,cwd=cwd,env={'PATH':'/usr/bin:/bin','HOME':str(self.base),
                'DOCKER_CONFIG':str(self.base/'empty-config'),**kwargs['environment_overrides']},
                capture_output=True,text=True,timeout=15)
            if result.returncode:
                return result.returncode,result.stdout,result.stderr
            value = self.config_mutation(json.loads(result.stdout))
            return 0,json.dumps(value),result.stderr
        if argv[0] == '/usr/libexec/docker/cli-plugins/docker-buildx' and argv[1] == 'bake':
            self.assertEqual(argv[-2:],['--load','app'])
            self.assertEqual(kwargs['timeout'],broker.COMMAND_TIMEOUT)
            self.assertEqual(cwd,self.root)
            value=json.loads(Path(argv[argv.index('--file')+1]).read_text())
            self.assertEqual(set(value['target']),{'app'})
            self.assertEqual(value['target']['app']['tags'],[self.tag])
            self.assertEqual(value['target']['app']['output'],['type=docker'])
            self.last_native_config=value
            if self.check_bake_parser:
                parsed=subprocess.run(['/usr/libexec/docker/cli-plugins/docker-buildx','bake','--print',
                    '--file',argv[argv.index('--file')+1],'app'],cwd=cwd,
                    env={'PATH':'/usr/bin:/bin','HOME':str(self.base),'DOCKER_CONFIG':str(self.base/'empty-config')},
                    text=True,capture_output=True,timeout=15)
                self.assertEqual(parsed.returncode,0,parsed.stderr)
                self.assertEqual(json.loads(parsed.stdout)['target']['app']['tags'],[self.tag])
            self.native_builds.append(argv)
            self.image_exists = self.native_exit == 0
            Path(argv[argv.index('--metadata-file')+1]).write_text(json.dumps(self.metadata_mutation(self.metadata())))
            return self.native_exit,'MOCK_NATIVE_BAKE_TERMINAL_ONLY\n',''
        if argv[0] == broker.DOCKER_BIN and argv[1:3] == ['image','inspect'] and argv[-1] == self.tag and self.native_builds:
            self.image_queries.append(argv)
            return 0,json.dumps(self.tag_id),''
        if argv[0] == broker.DOCKER_BIN and argv[1:4] == ['inspect','--type','container']:
            return 1,'','No synthetic container'
        return super().command(argv,cwd,**kwargs)

    def execute_capture(self, args=None):
        return broker.handle_request({**self.request,'args':args or self.args()},self.key)

    def receipts(self):
        return list(broker.MODEL_DIR.glob('*/successful-builds/*/*.json'))

    def record(self):
        self.assertEqual(len(self.receipts()),1)
        return json.loads(self.receipts()[0].read_bytes())

    def runtime(self):
        runtime=self.private/'runtime.yml'
        runtime.write_text(json.dumps({'services':{'app':{'image':self.tag,'read_only':True,'network_mode':'none'}}}))
        args=['compose','--project-directory',str(self.root),'-f',str(self.base_file),'-f',str(runtime),'config','--format','json']
        original=self.command
        def replay(argv,cwd,**kwargs):
            if argv[0]==broker.DOCKER_BIN and argv[-3:]==['config','--format','json']:
                return 0,Path(argv[argv.index('-f')+1]).read_text(),''
            return original(argv,cwd,**kwargs)
        with mock.patch.object(broker,'run_command',side_effect=replay):
            self.assertEqual(self.execute(args=args)['returncode'],0)

    def test_success_native_receipt_roles_and_runtime_retention(self):
        result=self.execute_capture(); self.assertEqual(result['returncode'],0,result)
        record=self.record()
        self.assertEqual(record['image_id'],NEW_ID)
        self.assertEqual(record['output_index_digest'],NEW_ID)
        self.assertEqual(record['config_digest'],CONFIG_ID)
        self.assertIsNone(record['platform_manifest_digest'])
        self.assertEqual(record['engine_id_role'],'output-descriptor')
        self.runtime()
        self.assertEqual(self.inspect(self.tag)['returncode'],0)
        self.assertEqual(self.inspect(NEW_ID)['returncode'],0)
        events=[json.loads(line) for line in broker.COMPOSE_AUDIT_LOG.read_text().splitlines()]
        self.assertTrue(any(e['result'].startswith('receipt-ready:') for e in events))
        self.assertTrue(any(e['result'].startswith('ok:') for e in events))

    def test_repeat_returns_prior_receipt_without_engine_or_model_replacement(self):
        self.assertEqual(self.execute_capture()['returncode'],0)
        self.runtime()
        saved=broker.model_path(self.root,self.project).read_bytes()
        result=self.execute_capture();self.assertEqual(result['returncode'],0,result)
        self.assertTrue(json.loads(result['stdout'])['existing'])
        self.assertEqual(len(self.native_builds),1)
        self.assertEqual(broker.model_path(self.root,self.project).read_bytes(),saved)

    def test_wrong_completed_output_never_mints(self):
        self.tag_id=OLD_ID
        result=self.execute_capture();self.assertEqual(result['returncode'],78,result)
        self.assertEqual(self.receipts(),[])
        with self.assertRaisesRegex(broker.BrokerError,'no build replay'):
            self.execute_capture()
        self.assertEqual(len(self.native_builds),1)

    def test_failed_cancelled_and_timeout_never_mint_even_with_metadata(self):
        for code in (19,124,130,137):
            self.native_exit=code
            result=self.execute_capture(self.args(str(uuid.uuid4())))
            self.assertEqual(result['returncode'],code,result)
            self.assertEqual(self.receipts(),[])

    def test_unknown_nonterminal_and_other_service_metadata_never_mint(self):
        mutations=[lambda m:{},lambda m:{'db':m['app']},
                   lambda m:{'app':{**m['app'],'status':'running'}},
                   lambda m:{'app':{**m['app'],'buildx.build.ref':'not-a-native-ref'}},
                   lambda m:{'app':{**m['app'],'image.name':'foreign:tag'}},
                   lambda m:{'app':{**m['app'],'containerimage.descriptor':{'digest':OLD_ID,'mediaType':'application/vnd.oci.image.index.v1+json','size':1}}}]
        for mutate in mutations:
            self.metadata_mutation=mutate
            result=self.execute_capture(self.args(str(uuid.uuid4())))
            self.assertEqual(result['returncode'],78,result)
            self.assertEqual(self.receipts(),[])

    def test_config_id_is_a_distinct_allowed_local_engine_identity(self):
        self.tag_id=CONFIG_ID
        self.assertEqual(self.execute_capture()['returncode'],0)
        record=self.record()
        self.assertEqual(record['image_id'],CONFIG_ID)
        self.assertEqual(record['engine_id_role'],'config-descriptor')
        self.assertEqual(record['output_index_digest'],NEW_ID)

    def test_native_attested_index_without_config_digest_is_admitted_by_output_only(self):
        def native_index(value):
            value['app'].pop('containerimage.config.digest')
            return value
        self.metadata_mutation=native_index
        self.check_bake_parser=True
        result=self.execute_capture();self.assertEqual(result['returncode'],0,result)
        record=self.record();self.assertIsNone(record['config_digest'])
        self.assertEqual(record['image_id'],NEW_ID)
        self.assertEqual(record['engine_id_role'],'output-descriptor')

    def test_missing_config_never_admits_config_foreign_null_or_failed_identity(self):
        def native_index(value):
            value['app'].pop('containerimage.config.digest')
            return value
        self.metadata_mutation=native_index
        for identity in (CONFIG_ID,OLD_ID,None,'not-an-id'):
            self.tag_id=identity
            result=self.execute_capture(self.args(str(uuid.uuid4())))
            self.assertEqual(result['returncode'],78,result)
            self.assertEqual(self.receipts(),[])

    def test_config_digest_optional_only_when_absent_on_an_index(self):
        for value in (None,'','wrong','sha256:'+'g'*64):
            self.metadata_mutation=lambda m,v=value:{'app':{**m['app'],'containerimage.config.digest':v}}
            self.assertEqual(self.execute_capture(self.args(str(uuid.uuid4())))['returncode'],78)
            self.assertEqual(self.receipts(),[])
        def manifest_without_config(value):
            value['app'].pop('containerimage.config.digest')
            value['app']['containerimage.descriptor']['mediaType']='application/vnd.oci.image.manifest.v1+json'
            return value
        self.metadata_mutation=manifest_without_config
        self.assertEqual(self.execute_capture(self.args(str(uuid.uuid4())))['returncode'],78)
        self.assertEqual(self.receipts(),[])

    def test_metadata_rejection_retains_phase_without_private_payload(self):
        self.metadata_mutation=lambda m:{'app':{**m['app'],'private-payload':'synthetic-private-marker'}}
        self.assertEqual(self.execute_capture()['returncode'],78)
        ledger=next(broker.MODEL_DIR.glob('*/successful-builds/*/attempts/*.json'))
        value=json.loads(ledger.read_bytes())
        self.assertEqual(value['state'],'completed-unqualified')
        self.assertEqual(value['failure_stage'],'metadata-schema')
        self.assertEqual(value['failure_predicate'],'metadata.allowed-fields')
        self.assertEqual(value['native_returncode'],0)
        self.assertNotIn('synthetic-private-marker',ledger.read_text())
        with self.assertRaisesRegex(broker.BrokerError,'no build replay'):self.execute_capture()
        self.assertEqual(len(self.native_builds),1)

    def test_manifest_and_config_roles_are_not_collapsed(self):
        def manifest(value):
            value['app']['containerimage.descriptor']['mediaType']='application/vnd.oci.image.manifest.v1+json'
            return value
        self.metadata_mutation=manifest
        self.assertEqual(self.execute_capture()['returncode'],0)
        record=self.record();self.assertIsNone(record['output_index_digest'])
        self.assertEqual(record['platform_manifest_digest'],NEW_ID)
        self.assertNotEqual(record['config_digest'],NEW_ID)

    def test_print_output_extension_and_multiple_targets_deny_before_engine(self):
        for mutate in (
            lambda c:{**c,'variable':{'unsafe':{}}},
            lambda c:{**c,'target':{**c['target'],'foreign':c['target']['app']}},
            lambda c:{**c,'target':{'app':{**c['target']['app'],'output':['type=local,dest=/outside']}}},
            lambda c:{**c,'target':{'app':{**c['target']['app'],'secret':['outside']}}},
            lambda c:{**c,'target':{'app':{**c['target']['app'],'args':{'EXPR':'${file("/outside")}'}}}},
            lambda c:{**c,'target':{'app':{**c['target']['app'],'labels':{'%{ if true }':'literal'}}}},
        ):
            self.config_mutation=mutate
            result=self.execute_capture(self.args(str(uuid.uuid4())))
            self.assertEqual(result['returncode'],78,result)
            self.assertEqual(self.native_builds,[])

    def test_forbidden_modes_and_caller_metadata_paths_deny_before_native_build(self):
        for tail in (['--print','app'],['--check','app'],['--push','app'],['--builder','foreign','app'],
                     ['--metadata-file','/tmp/caller','app'],['app','db'],[]):
            args=self.args();args=args[:args.index('build')+1]+tail
            with self.assertRaises(broker.BrokerError):self.execute_capture(args)
        self.assertEqual(self.native_builds,[])
        with self.assertRaises(broker.BrokerError):self.execute_capture(['buildx','bake','app'])

    def test_wrong_token_and_sibling_claim_fail_before_native_build(self):
        with self.assertRaises(broker.BrokerError):
            broker.handle_request({**self.request,'token':'wrong','args':self.args()},self.key)
        self.assertEqual(self.renders,[])
        self.assertEqual(self.execute_capture()['returncode'],0)
        sibling=self.root/'sibling';sibling.mkdir()
        args=self.args(str(uuid.uuid4()));args[args.index('--project-directory')+1]=str(sibling)
        with self.assertRaises(broker.BrokerError):self.execute_capture(args)
        self.assertEqual(len(self.native_builds),1)

    def test_operation_binding_conflict_does_not_rebuild(self):
        self.assertEqual(self.execute_capture()['returncode'],0)
        args=self.args();args[args.index('--no-cache')]='--no-cache=false'
        with self.assertRaises(broker.BrokerError):self.execute_capture(args)
        self.assertEqual(len(self.native_builds),1)

    def test_receipt_cas_conflict_is_not_overwritten(self):
        original=self.command
        def concurrent(argv,cwd,**kwargs):
            result=original(argv,cwd,**kwargs)
            if argv[0]=='/usr/libexec/docker/cli-plugins/docker-buildx' and argv[1]=='bake':
                directory=fixture.operations['capture_directory'](broker,self.root,self.root)
                (directory/(hashlib.sha256(self.tag.encode()).hexdigest()+'.json')).write_text('{"external-change":true}')
            return result
        with mock.patch.object(broker,'run_command',side_effect=concurrent):
            self.assertEqual(self.execute_capture()['returncode'],78)
        self.assertEqual(json.loads(self.receipts()[0].read_text()),{'external-change':True})

    def test_audit_failure_prevents_engine_and_no_replay_after_completion_failure(self):
        with mock.patch.object(broker,'audit_compose',side_effect=broker.BrokerError('private audit unavailable')):
            with self.assertRaises(broker.BrokerError):self.execute_capture()
        self.assertEqual(self.native_builds,[])
        original=broker.audit_compose
        def unavailable(*args,**kwargs):
            if args[6].startswith('ok:'):raise broker.BrokerError('private completion audit unavailable')
            return original(*args,**kwargs)
        with mock.patch.object(broker,'audit_compose',side_effect=unavailable):
            self.assertEqual(self.execute_capture()['returncode'],78)
        with self.assertRaisesRegex(broker.BrokerError,'no build replay'):
            self.execute_capture()
        self.assertEqual(len(self.native_builds),1)

    def test_real_wrapper_client_native_parsers_and_unchanged_auth(self):
        self.check_bake_parser = True
        endpoint=self.base/'capture.sock'
        with broker.ThreadedUnixServer(str(endpoint),broker.BrokerHandler) as server:
            server.broker_key=self.key
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':str(self.base),
                     'KANDEV_AGENT_GUARD_ACTIVE':'1','KANDEV_AGENT_GUARD_SCOPE':'project',
                     'KANDEV_TASK_DOCKER_ACCESS':'restricted','COMPOSE_PROJECT_NAME':self.project,
                     'KANDEV_AGENT_DOCKER_ROOT':str(self.root),'KANDEV_AGENT_DOCKER_SOCKET':str(endpoint),
                     'KANDEV_AGENT_DOCKER_TOKEN':self.request['token']}
                result=subprocess.run(['/usr/local/bin/docker',*self.args()],cwd=self.root,env=env,input='',capture_output=True,text=True,timeout=15)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(self.record()['image_id'],NEW_ID)
                env['KANDEV_AGENT_DOCKER_TOKEN']='wrong'
                result=subprocess.run(['/usr/local/bin/docker',*self.args(str(uuid.uuid4()))],cwd=self.root,env=env,input='',capture_output=True,text=True,timeout=15)
                self.assertEqual(result.returncode,78)
                self.assertEqual(len(self.native_builds),1)
            finally:server.shutdown();thread.join(timeout=5);self.assertFalse(thread.is_alive())

    def test_tag_changes_between_identity_checks_never_mint(self):
        original=self.command
        def retarget(argv,cwd,**kwargs):
            if argv[1:3]==['image','inspect'] and self.image_queries:
                self.tag_id=OLD_ID
            return original(argv,cwd,**kwargs)
        with mock.patch.object(broker,'run_command',side_effect=retarget):
            self.assertEqual(self.execute_capture()['returncode'],78)
        self.assertEqual(self.receipts(),[])

    def test_busy_tag_lock_does_not_start_or_replay_a_build(self):
        with fixture.operations['build_receipt_lock'](broker,self.root,self.root,self.tag):
            with self.assertRaisesRegex(broker.BrokerError,'BUILD_CAPTURE_BUSY'):
                self.execute_capture()
        self.assertEqual(self.native_builds,[])

    def test_native_tool_change_fails_before_compilation(self):
        cls=fixture.operations['ComposeBuildCapture']
        operation=fixture.operations['Operations'](broker,self.root,self.root)
        with mock.patch.dict(cls.NATIVE_TOOLS,{'/usr/libexec/docker/cli-plugins/docker-compose':'0'*64}):
            with self.assertRaisesRegex(broker.BrokerError,'native tool differs'):
                cls(operation).handle(self.args())
        self.assertEqual(self.renders,[])
        self.assertEqual(self.native_builds,[])

    def test_explicit_no_pull_and_network_none_survive_native_compilation(self):
        self.overlay['services']['app']['build'].update(pull=False,network='none')
        self.overlay_file.write_text(json.dumps(self.overlay))
        args=self.args();args[args.index('--pull')]='--pull=false'
        self.assertEqual(self.execute_capture(args)['returncode'],0)
        target=self.last_native_config['target']['app']
        self.assertFalse(target.get('pull',False))
        self.assertEqual(target['network'],'none')

    def test_recorded_tag_is_preserved_before_another_build(self):
        self.assertEqual(self.execute_capture()['returncode'],0)
        before=self.receipts()[0].read_bytes()
        with self.assertRaisesRegex(broker.BrokerError,'fresh tag is required'):
            self.execute_capture(self.args(str(uuid.uuid4())))
        self.assertEqual(self.receipts()[0].read_bytes(),before)
        self.assertEqual(len(self.native_builds),1)

    def test_atomic_receipt_creation_does_not_clobber_a_last_instant_writer(self):
        original=os.link
        name=hashlib.sha256(self.tag.encode()).hexdigest()+'.json'
        def raced(source,destination,**kwargs):
            if Path(destination).name==name:
                Path(destination).write_text('{"concurrent-record":true}')
            return original(source,destination,**kwargs)
        with mock.patch.object(os,'link',side_effect=raced):
            self.assertEqual(self.execute_capture()['returncode'],78)
        self.assertEqual(json.loads(self.receipts()[0].read_bytes()),{'concurrent-record':True})


if __name__=='__main__':
    print(json.dumps({'candidate':config.candidate,'installed':config.installed,
        'broker_sha256':hashlib.sha256(fixture.BROKER.read_bytes()).hexdigest(),
        'operations_sha256':hashlib.sha256(fixture.OPS.read_bytes()).hexdigest(),
        'engine':'mocked only','parser':'actual installed Compose','real_builds':0,
        'owner_operations':0,'registry_contacts':0,'installs_restarts':0}),flush=True)
    suite=unittest.TestSuite(CaptureTests(name) for name in CaptureTests.__dict__ if name.startswith('test_'))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
