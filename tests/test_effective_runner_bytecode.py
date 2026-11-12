"""Public Maven bytecode-contract checks; no JVM/process/network invocation."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import unittest
import test_test_worker as base

HERE=base.ROOT/'docs/effective-runner-contract-93968b7f/audit1'

def decode_class(folder,record):
    encoded=(folder/record['base64_file']).read_bytes()
    if len(encoded)>700000:raise ValueError('class evidence bound')
    raw=base64.b64decode(encoded.rstrip(b'\n'),validate=True)
    if len(raw)!=record['class_bytes'] or hashlib.sha256(raw).hexdigest()!=record['class_sha256']:
        raise ValueError('class evidence differs')
    if len(raw)<10 or raw[:4]!=b'\xca\xfe\xba\xbe':raise ValueError('class format differs')
    return raw

class MavenBytecodeTests(base.OfflineCase):
    def setUp(self):
        super().setUp();self.receipt=json.loads((HERE/'inspection.json').read_bytes())
    def test_complete_encoded_classes_match_exact_public_jar_evidence(self):
        self.assertEqual(len(self.receipt['classes']),4)
        for record in self.receipt['classes'].values():
            raw=decode_class(HERE,record);self.assertGreater(len(raw),100)
            dump=(HERE/record['javap_file']).read_bytes()
            self.assertEqual(len(dump),record['javap_pin']['bytes'])
            self.assertEqual(hashlib.sha256(dump).hexdigest(),record['javap_pin']['sha256'])
        self.assertEqual(self.receipt['appliance_root_sha256'],'6981712eab14f816e580d98eb7c9021e3d42041bb9746db58ba7b2a1d0b4ba43')
        self.assertFalse(self.receipt['Maven_or_resolver_run'])
    def test_exact_class_versions_fit_java21_format_range(self):
        versions=[]
        for record in self.receipt['classes'].values():
            minor,major=struct.unpack('>HH',decode_class(HERE,record)[4:8]);versions.append((minor,major))
            self.assertEqual(minor,0);self.assertTrue(45<=major<=65)
        self.assertEqual(set(versions),{(0,52)})
    def test_default_repository_constructor_and_conditional_use_are_explicit(self):
        text=(HERE/'org_apache_maven_repository_RepositorySystem.class.javap.txt').read_text().split('  static {};')[1]
        fields=['String user.home','System.getProperty','Field userHome:','String .m2','Field userMavenConfigurationHome:','String repository','Field defaultUserLocalRepository:']
        positions=[text.index(value) for value in fields];self.assertEqual(positions,sorted(positions))
        pop=(HERE/'org_apache_maven_execution_DefaultMavenExecutionRequestPopulator.class.javap.txt').read_text()
        method=pop.split(' createLocalRepository(org.apache.maven.execution.MavenExecutionRequest)')[1].split('Exception table:')[0]
        self.assertIn('getLocalRepositoryPath',method);self.assertIn('StringUtils.isEmpty',method)
        self.assertIn('ifeq',method);self.assertIn('RepositorySystem.defaultUserLocalRepository',method)
        self.assertIn('MavenRepositorySystem.createLocalRepository',method)
    def test_settings_paths_and_project_override_sources_remain_visible(self):
        settings=(HERE/'org_apache_maven_cli_configuration_SettingsXmlConfigurationProcessor.class.javap.txt').read_text()
        for value in ['String user.home','String .m2','String settings.xml','String maven.conf','DEFAULT_USER_SETTINGS_FILE','DEFAULT_GLOBAL_SETTINGS_FILE']:
            self.assertIn(value,settings)
        cli=(HERE/'org_apache_maven_cli_MavenCli.class.javap.txt').read_text()
        for value in ['maven.repo.local','.mvn/maven.config','.mvn/extensions.xml','maven.ext.class.path']:
            self.assertIn(value,cli)
        self.assertEqual(self.receipt['tool_environment_names'],['LANG','LC_ALL','PATH'])
        self.assertFalse(self.receipt['opaque_native_environment_forwarded'])
    def test_corrupt_class_evidence_rejects_without_any_execution(self):
        record=next(iter(self.receipt['classes'].values()))
        target=self.base/record['base64_file'];target.write_bytes(b'not base64!\n')
        with self.assertRaises(ValueError):decode_class(self.base,record)
        target.write_bytes(base64.b64encode(b'changed public bytes')+b'\n')
        with self.assertRaises(ValueError):decode_class(self.base,record)
        self.assertEqual(base.FORBIDDEN_ATTEMPTS,[])

if __name__=='__main__':unittest.main()
