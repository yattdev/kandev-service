"""Source-bound public contract regressions; no JVM, VM, Docker or task lookup.

The sentinel test verifies filesystem cache resolution through the actual guest
mapping function, not dependency/provider completeness or native acceptance.
"""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import test_test_worker as base

HERE=base.ROOT/'docs/effective-runner-contract-93968b7f'
SPEC=importlib.util.spec_from_file_location('effective_runner_guest',base.ROOT/'scripts/kandev-test-worker-guest.py')
guest=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(guest)
ARGV=['mvn','-B','--no-transfer-progress','-Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest','test']
PINS={'scripts/kandev-test-worker-guest.py':'6ff0ded763107cb48988e6925cc36b6492316e4ab1bfb45dfe33a013702af3fc',
 'scripts/kandev-test-worker-entry.py':'29dd7b3a4053d9f1005d06bb8b616febc79ec7e35ff6d1c49cf41eec9d129243',
 'scripts/kandev-test-worker.py':'aa6e8d2236ed463ccabec7e2ea7c0bacb92f428b55cbd81921619749efc447f4'}


class ContractTests(base.OfflineCase):
    def request(self, root):return {'root':str(root),'cwd':str(root),'argv':list(ARGV),'timeout_seconds':60}
    def test_exact_public_sources_and_extracted_guest_match(self):
        for path,pin in PINS.items():
            original = HERE/'public/source/installed-worker.py.txt' if path == 'scripts/kandev-test-worker.py' else base.ROOT/path
            self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),pin)
        extracted=HERE/'public/guest/usr_local_lib_kandev_test-worker-guest.py.txt'
        self.assertEqual(extracted.read_bytes(),(base.ROOT/'scripts/kandev-test-worker-guest.py').read_bytes())

    def test_oci_index_to_config_and_appliance_chain(self):
        folder=HERE/'public/oci'
        index=(folder/'oci-index.json').read_bytes()
        self.assertEqual(hashlib.sha256(index).hexdigest(),'3dcc2d64d2a657220ffd341b02fbf286539c6b30d64a88b607f56b39bcdf0397')
        document=json.loads(index);amd=next(x for x in document['manifests'] if x.get('platform')=={'architecture':'amd64','os':'linux'})
        manifest=(folder/'oci-manifest.json').read_bytes();self.assertEqual('sha256:'+hashlib.sha256(manifest).hexdigest(),amd['digest'])
        config=(folder/'oci-config.json').read_bytes();self.assertEqual('sha256:'+hashlib.sha256(config).hexdigest(),json.loads(manifest)['config']['digest'])
        self.assertEqual(json.loads(config)['config'],{'User':'1000:1000','Env':['PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'],'Entrypoint':['python3','/usr/local/bin/kandev-test-worker-entry.py'],'WorkingDir':'/'})

    def test_platform_global_settings_have_no_private_or_active_profile_inputs(self):
        document=ET.fromstring((HERE/'public/guest/usr_share_java_maven-3_conf_settings.xml.txt').read_bytes())
        ns={'s':'http://maven.apache.org/SETTINGS/1.2.0'}
        for query in ('s:localRepository','s:profiles/s:profile','s:activeProfiles/s:activeProfile','s:servers/s:server','s:proxies/s:proxy'):
            self.assertEqual(document.findall(query,ns),[])
        mirrors=document.findall('s:mirrors/s:mirror',ns);self.assertEqual(len(mirrors),1)
        self.assertEqual(mirrors[0].find('s:id',ns).text,'maven-default-http-blocker')
        self.assertEqual(mirrors[0].find('s:blocked',ns).text,'true')

    def test_base_user_settings_rc_and_global_extensions_are_absent(self):
        records=json.loads((HERE/'public/inspection.json').read_bytes())['guest_files']
        for name in ('/home/worker/.m2/settings.xml','/home/worker/.mavenrc','/home/worker/.m2/toolchains.xml','/usr/local/etc/mavenrc'):
            self.assertEqual(records[name]['stat'],'');self.assertIn('File not found',records[name]['diagnostic'])
        extra=json.loads((HERE/'public/extra-inspection.json').read_bytes())
        for name in ('/usr/share/java/maven-3/lib/ext','/usr/share/java/maven-3/conf/extensions.xml','/.mvn','/data/.mvn','/data/tasks/.mvn'):
            self.assertEqual(extra[name]['stdout'],'');self.assertIn('File not found',extra[name]['stderr'])
        self.assertEqual(extra['/etc/passwd']['worker_entry_only'],'worker:x:1000:1000::/home/worker:/bin/sh')
        self.assertEqual((HERE/'public/guest/etc_mavenrc.txt').read_bytes(),b'M2_HOME="/usr/share/java/maven-3"\n')

    def test_guest_is_actual_alpine_jdk21_not_assumed_native_temurin(self):
        release=(HERE/'public/guest/usr_lib_jvm_java-21-openjdk_release.txt').read_text()
        for value in ('IMPLEMENTOR="Alpine"','JAVA_RUNTIME_VERSION="21.0.11+10-alpine-r0"','LIBC="musl"'):self.assertIn(value,release)
        env=guest.command_environment(self.request(self.base))
        self.assertEqual(env['JAVA_HOME'],'/usr/lib/jvm/java-21-openjdk')
        self.assertEqual(env['HOME'],'/home/worker')

    def test_runner_does_not_forward_environment_or_rewrite_argv(self):
        module=ast.parse((base.ROOT/'scripts/kandev-test-worker.py').read_text())
        run=next(n for c in module.body if isinstance(c,ast.ClassDef) and c.name=='Runner' for n in c.body if isinstance(n,ast.FunctionDef) and n.name=='run')
        header=next(n.value for n in ast.walk(run) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='header' for t in n.targets))
        self.assertEqual({k.value for k in header.keys},{'version','argv','root','cwd','source_bytes','source_sha256','timeout_seconds'})
        argv=next(value for key,value in zip(header.keys,header.values) if key.value=='argv')
        self.assertIsInstance(argv,ast.Name);self.assertEqual(argv.id,'argv')

    def test_native_opaque_environment_is_not_inherited_and_ryuk_stays_enabled(self):
        with mock.patch.dict(os.environ,{'MAVEN_OPTS':'opaque-synthetic','JAVA_TOOL_OPTIONS':'opaque-synthetic','MAVEN_ARGS':'opaque-synthetic','HTTP_PROXY':'opaque-synthetic','HOME':'/foreign-synthetic'},clear=False):
            env=guest.command_environment(self.request(self.base))
        self.assertEqual(set(env),{'PATH','HOME','USER','LOGNAME','LANG','JAVA_HOME','DOCKER_HOST','TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE','TESTCONTAINERS_HOST_OVERRIDE','TESTCONTAINERS_RYUK_DISABLED'})
        self.assertEqual(env['TESTCONTAINERS_RYUK_DISABLED'],'false')
        self.assertEqual(env['DOCKER_HOST'],'unix:///var/run/docker.sock')

    def test_sentinel_resolves_only_through_the_selected_task_repository(self):
        root=self.base/'root';cache=root/'.kandev-test-worker/maven-repository';cache.mkdir(parents=True)
        home=self.base/'guest-home';home.mkdir()
        sentinel=cache/'fixture/contract-sentinel/1/contract-sentinel-1.pom';sentinel.parent.mkdir(parents=True);sentinel.write_bytes(b'<project>public sentinel</project>')
        private=root/'.m2';private.mkdir();(private/'settings.xml').write_bytes(b'private-synthetic-never-open')
        def guard(event,args):
            if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
                path=os.fsdecode(args[0])
                if path==str(private) or path.startswith(str(private)+'/'):raise AssertionError('private fixture read')
        # Temporarily gate opens through the normal guest mapping function.
        original=Path.open
        def open_path(path,*args,**kwargs):guard('open',(path,));return original(path,*args,**kwargs)
        request=self.request(root);before=list(request['argv'])
        with mock.patch.object(Path,'open',open_path):
            self.assertTrue(guest.install_task_maven_cache(request,home,uid=os.getuid(),gid=os.getgid()))
            self.assertEqual((home/'.m2/repository/fixture/contract-sentinel/1/contract-sentinel-1.pom').read_bytes(),sentinel.read_bytes())
        self.assertEqual((home/'.m2/repository').resolve(),cache)
        self.assertFalse((home/'.m2/settings.xml').exists());self.assertEqual(request['argv'],before)

    def test_ambiguous_asset_or_foreign_link_repository_rejects(self):
        for scenario in ('preloaded','metadata-link','cache-link'):
            root=self.base/scenario;root.mkdir();home=root/'home';home.mkdir()
            metadata=root/'.kandev-test-worker';cache=metadata/'maven-repository'
            if scenario=='metadata-link':metadata.symlink_to(home,target_is_directory=True)
            else:
                metadata.mkdir()
                if scenario=='cache-link':cache.symlink_to(home,target_is_directory=True)
                else:cache.mkdir();(home/'.m2/repository').mkdir(parents=True)
            with self.assertRaises(guest.ProtocolError):guest.install_task_maven_cache(self.request(root),home,uid=os.getuid(),gid=os.getgid())

    def test_private_selection_rejected_without_opening_private_content(self):
        for name in ('.m2/settings.xml','.ssh/key','.kandev/credentials','.kandev-test-worker/private.json','.kandev-test-worker/maven-repository/.env'):
            with self.assertRaises(base.worker.WorkerError):base.worker.selected_path(name)
        self.assertEqual(base.worker.selected_path('.kandev-test-worker/maven-repository/org/fixture/1/fixture-1.pom'),['.kandev-test-worker','maven-repository','org','fixture','1','fixture-1.pom'])

    def test_popen_receives_unchanged_five_class_argv_without_repo_flag(self):
        request=self.request(self.base)
        class Stop(Exception):pass
        with mock.patch.object(guest.subprocess,'Popen',side_effect=Stop) as launch:
            with self.assertRaises(Stop):guest.run_command(request,uid=os.getuid(),gid=os.getgid())
        args=launch.call_args
        self.assertIs(args.args[0],request['argv']);self.assertEqual(args.args[0],ARGV)
        self.assertFalse(any(x.startswith('-Dmaven.repo.local') for x in args.args[0]))
        self.assertEqual(args.kwargs['env']['TESTCONTAINERS_RYUK_DISABLED'],'false')
        self.assertEqual(args.kwargs['cwd'],self.base)

    def test_real_launcher_keeps_project_config_as_explicit_owner_qualification(self):
        text=(HERE/'public/guest/usr_share_java_maven-3_bin_mvn.txt').read_text()
        self.assertIn('$HOME/.mavenrc',text);self.assertIn('/.mvn/jvm.config',text)
        self.assertIn('${MAVEN_ARGS} "$@"',text)
        self.assertIn('JAVACMD="$JAVA_HOME/bin/java"',text)
        self.assertIn('MAVEN_HOME=`cd "$MAVEN_HOME" && pwd`',text)
        self.assertEqual(base.FORBIDDEN_ATTEMPTS,[])


# The candidate below is immutable inert source, never an installed adapter.
CANDIDATE_SOURCE=HERE/'combined-budget-candidate.py.txt'
CANDIDATE_SHA='1e2cd6996ec33a80615b23549357da41c3dbf66a948184bb8545288686f9ea1d'


def candidate_module():
    import types
    raw=CANDIDATE_SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CANDIDATE_SHA:raise AssertionError('candidate source drift')
    module=types.ModuleType('uninstalled_budget_candidate');module.__file__=str(CANDIDATE_SOURCE)
    exec(compile(raw,str(CANDIDATE_SOURCE),'exec'),module.__dict__)
    return module


class BudgetCandidateTests(base.OfflineCase):
    def setUp(self):super().setUp();self.worker=candidate_module()
    def document(self,size=1,path='source.txt'):
        return {'files':[{'path':path,'bytes':size}],'directories':[]}
    def fixture(self):
        root=self.base/'source';root.mkdir();directory=root/'src';directory.mkdir()
        (directory/('é'*65+'.txt')).write_bytes(b'public UTF8 PAX fixture')
        provenance={'control_sha256':CANDIDATE_SHA,'policy_sha256':'b'*64}
        doc=self.worker.build_source_manifest(root,root,base.OWNER,ARGV,['src'],provenance)
        raw=json.dumps(doc,sort_keys=True).encode();(root/'control.json').write_bytes(raw)
        return root,doc,raw,provenance
    def test_exact_one_gib_boundary_and_one_byte_over_without_large_file(self):
        doc=self.document(512*1024**2-1024**2)
        with mock.patch.object(self.worker,'MAX_SOURCE',1<<60):
            account=self.worker.selected_combined_input_budget(doc,0)
        control=1024**3-account['combined_bytes'];self.assertTrue(0<=control<=16*1024**2)
        self.assertEqual(self.worker.selected_combined_input_budget(doc,control)['combined_bytes'],1024**3)
        with self.assertRaises(self.worker.WorkerError):self.worker.selected_combined_input_budget(doc,control+1)
    def test_actual_control_and_pax_archive_bytes_count_in_one_budget(self):
        root,doc,raw,provenance=self.fixture()
        selection=self.worker.load_source_manifest(root,'control.json',root,base.OWNER,ARGV,provenance)
        output=self.base/'source.tar';receipt=self.worker.seal_selected_source(root,output,selection)
        account=receipt['combined_input_budget']
        self.assertEqual(account['archive_bytes'],output.stat().st_size)
        self.assertEqual(account['control_bytes'],len(raw))
        self.assertEqual(account['combined_bytes'],account['content_bytes']+output.stat().st_size+len(raw))
        self.assertGreater(account['archive_bytes'],account['content_bytes'])
        self.assertFalse(receipt['whole_task_metadata_verified'])
        self.assertNotIn('whole_task_metadata_unchanged',receipt)
    def test_known_over_budget_manifest_denies_before_metadata_copy_or_job(self):
        root,doc,raw,provenance=self.fixture()
        limit=self.worker.selected_combined_input_budget(doc,len(raw))['combined_bytes']-1
        with mock.patch.object(self.worker,'MAX_SOURCE',limit), mock.patch.object(self.worker,'selected_metadata_identity') as metadata, mock.patch.object(self.worker.Runner,'reserve') as reserve:
            with self.assertRaises(self.worker.WorkerError):self.worker.load_source_manifest(root,'control.json',root,base.OWNER,ARGV,provenance)
            metadata.assert_not_called();reserve.assert_not_called()
    def test_stream_guard_rejects_and_removes_only_new_partial_archive(self):
        root,doc,raw,provenance=self.fixture()
        selection=self.worker.load_source_manifest(root,'control.json',root,base.OWNER,ARGV,provenance)
        output=self.base/'bounded.tar'
        # Exercise the inner streaming guard independently of the pre-admission predictor.
        with mock.patch.object(self.worker,'MAX_SOURCE',100):
            with self.assertRaises(self.worker.WorkerError):self.worker._seal_selected_source_v1(root,output,selection,metadata=lambda _: 'synthetic-identity',full_identity=self.worker.selected_stat,combined_bytes=90)
        self.assertFalse(output.exists())
        self.assertTrue((root/'control.json').is_file())
    def test_invalid_or_oversized_control_and_source_accounting_denies(self):
        for value in (True,-1,16*1024**2+1,'1'):
            with self.assertRaises(self.worker.WorkerError):self.worker.selected_combined_input_budget(self.document(),value)
        for size in (True,-1,'1'):
            with self.assertRaises(self.worker.WorkerError):self.worker.selected_combined_input_budget(self.document(size),1)
    def test_v4_whole_root_seal_behavior_and_fixed_limits_preserved(self):
        root=self.base/'root';root.mkdir();(root/'file.txt').write_bytes(b'public fixture')
        provenance={'control_sha256':'a'*64,'policy_sha256':'b'*64}
        doc=self.worker._build_source_manifest_v1(root,root,base.OWNER,ARGV,['file.txt'],provenance)
        (root/'control.json').write_text(json.dumps(doc))
        selection=self.worker._load_source_manifest_v1(root,'control.json',root,base.OWNER,ARGV,provenance)
        old=base.worker._seal_selected_source_v1(root,self.base/'old.tar',selection)
        new=self.worker.seal_selected_source(root,self.base/'candidate.tar',selection)
        self.assertEqual(old,new)
        with mock.patch.object(self.worker,'MAX_FILES',1), self.assertRaises(self.worker.WorkerError):
            self.worker.source_metadata_identity(root)
        self.assertEqual(self.worker.MAX_FILES,100000);self.assertEqual(self.worker.MAX_SOURCE,1024**3)
        self.assertEqual(self.worker.MAX_SELECTION_MANIFEST,16*1024**2)
    def test_historical_source_remains_bound_to_original_separate_caps(self):
        original = HERE/'public/source/installed-worker.py.txt'
        self.assertNotIn(b'def selected_combined_input_budget(', original.read_bytes())
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),PINS['scripts/kandev-test-worker.py'])
        self.assertEqual(base.FORBIDDEN_ATTEMPTS,[])

if __name__=='__main__':unittest.main()
