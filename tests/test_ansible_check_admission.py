"""Synthetic argv/source-safety/input admission. No Ansible/SSH/project execution."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('ansible_check',ROOT/'scripts/kandev-ansible-check.py')
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)

class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory(prefix='ansible-check-admission-');self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def request(self,repo='inno-staging',play='coup-docker-staging.yml',target='staging10'):
        return g.request(self.root/repo,['-i','inventory','-l',target,play,'--check'],self.root)
    def test_all_eight_closed_vectors(self):
        for repo,suffix,target in (('inno-staging','staging','staging10'),('inno-prod','prod','prod17')):
            for prefix in g.PLAYS:self.assertEqual(self.request(repo,prefix+'-'+suffix+'.yml',target)['target'],target)
    def test_wrong_limit_denied(self):
        with self.assertRaises(g.Denied):self.request(target='all')
    def test_wrong_inventory_denied(self):
        with self.assertRaises(g.Denied):g.request(self.root/'inno-staging',['-i','/tmp/foreign','-l','staging10','coup-docker-staging.yml','--check'],self.root)
    def test_missing_check_denied(self):
        with self.assertRaises(g.Denied):g.request(self.root/'inno-staging',['-i','inventory','-l','staging10','coup-docker-staging.yml'],self.root)
    def test_extra_vars_denied(self):
        with self.assertRaises(g.Denied):g.request(self.root/'inno-staging',['-i','inventory','-l','staging10','coup-docker-staging.yml','--check','-e','x=y'],self.root)
    def test_path_traversal_denied(self):
        with self.assertRaises(g.Denied):self.request(play='../coup-docker-staging.yml')
    def test_foreign_repo_denied(self):
        with self.assertRaises(g.Denied):self.request(repo='foreign')
    def test_cross_environment_play_denied(self):
        with self.assertRaises(g.Denied):self.request(play='coup-docker-prod.yml')
    def test_contract_has_no_execution_mode(self):self.assertEqual(g.request(self.root/'inno-staging',['--contract'],self.root)['mode'],'contract')
    def test_missing_caller_identity_denied(self):
        with self.assertRaises(g.Denied):g.caller({},self.root/'inno-staging',self.root)
    def test_wrong_session_denied(self):
        with self.assertRaises(g.Denied):g.caller({'KANDEV_TASK_ID':g.TASK,'KANDEV_SESSION_ID':'foreign'},self.root/'inno-staging',self.root)
    def test_unknown_configuration_denied_without_value_read(self):
        class Env(dict):
            def get(self,key,*args):
                if key.startswith('ANSIBLE_'):raise AssertionError('opaque value read')
                return super().get(key,*args)
        env=Env(KANDEV_TASK_ID=g.TASK,KANDEV_SESSION_ID=g.SESSION,ANSIBLE_CONFIG='synthetic-opaque')
        with self.assertRaises(g.Denied):g.caller(env,self.root/'inno-staging',self.root)
    def test_safe_read_only_preflight(self):g.safety([{'ansible.builtin.stat':{'path':'/fixture'}},{'ansible.builtin.slurp':{'src':'/fixture'},'no_log':True}])
    def test_slurp_without_no_log_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'ansible.builtin.slurp':{'src':'/fixture'}}])
    def test_child_no_log_false_overrides_parent_and_is_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'no_log':True,'block':[{'ansible.builtin.slurp':{'src':'/fixture'},'no_log':False}]}])
    def test_child_inherits_literal_no_log(self):
        g.safety([{'no_log':True,'block':[{'ansible.builtin.slurp':{'src':'/fixture'}}]}])
    def test_secret_comparison_without_no_log_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'ansible.builtin.assert':{'that':['secret.content | b64decode == x']}}])
    def test_skipped_deployment_block_allowed(self):g.safety([{'when':'not ansible_check_mode','block':[{'ansible.builtin.command':{'argv':['fixture-deploy']}}]}])
    def test_ungated_command_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'ansible.builtin.command':{'argv':['fixture-deploy']}}])
    def test_forced_check_false_denied_even_in_gated_block(self):
        with self.assertRaises(g.Denied):g.safety([{'when':'not ansible_check_mode','block':[{'ansible.builtin.command':'fixture','check_mode':False}]}])
    def test_lookup_denied_even_if_task_skipped(self):
        with self.assertRaises(g.Denied):g.safety([{'when':'not ansible_check_mode','block':[{'ansible.builtin.command':"{{ lookup('pipe','fixture') }}"}]}])
    def test_local_delegation_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'ansible.builtin.stat':{'path':'fixture'},'delegate_to':'localhost'}])
    def test_unknown_module_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'community.fixture.run':{}}])
    def test_dynamic_import_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'ansible.builtin.import_tasks':'{{ fixture }}'}])
    def test_magic_check_mode_variable_denied(self):
        with self.assertRaises(g.Denied):g.safety([{'ansible.builtin.assert':{'that':['true']},'vars':{'ansible_check_mode':False}}])
    def profile(self,data):
        folder=self.root/'private';folder.mkdir();raw=json.dumps(data).encode();p=folder/'input.json';p.write_bytes(raw);p.chmod(0o600)
        entry='inno-staging/coup-docker-staging.yml'
        profile={'state':'READY','input_ref':'private/input.json','required_names':['deployment_repo_url','deployment_revision'],'sha256':hashlib.sha256(raw).hexdigest()}
        return {'profiles':{entry:profile}},{'entry':entry,'kind':'co-up'}
    def test_unqualified_inputs_deny_without_reading_task_file(self):
        p={'profiles':{'fixture':{'state':'INPUTS_REQUIRED','missing_names':['deployment_revision'],'input_ref':'missing.json'}}}
        with self.assertRaises(g.Denied) as e:g.inputs(p,{'entry':'fixture'},self.root)
        self.assertEqual(e.exception.code,'CHECK_INPUTS_UNQUALIFIED')
    def test_valid_static_input_profile(self):
        p,s=self.profile({'deployment_repo_url':'https://example.invalid/fixture','deployment_revision':'a'*40})
        profile,raw=g.inputs(p,s,self.root);self.assertEqual(profile['state'],'READY');self.assertTrue(raw)
    def test_credentials_in_repo_url_denied(self):
        p,s=self.profile({'deployment_repo_url':'https://user:fixture@example.invalid/repo','deployment_revision':'a'*40})
        with self.assertRaises(g.Denied):g.inputs(p,s,self.root)
    def test_profile_cannot_override_check_mode(self):
        p,s=self.profile({'deployment_repo_url':'fixture','deployment_revision':'a'*40,'ansible_check_mode':False})
        with self.assertRaises(g.Denied):g.inputs(p,s,self.root)
    def test_profile_cannot_inject_lookup(self):
        p,s=self.profile({'deployment_repo_url':"{{ lookup('pipe','fixture') }}",'deployment_revision':'a'*40})
        with self.assertRaises(g.Denied):g.inputs(p,s,self.root)
    def test_private_profile_mode_denied(self):
        p,s=self.profile({'deployment_repo_url':'fixture','deployment_revision':'a'*40});(self.root/'private/input.json').chmod(0o644)
        with self.assertRaises(g.Denied):g.inputs(p,s,self.root)
    def test_private_profile_drift_denied(self):
        p,s=self.profile({'deployment_repo_url':'fixture','deployment_revision':'a'*40});(self.root/'private/input.json').write_bytes(b'{}')
        with self.assertRaises(g.Denied):g.inputs(p,s,self.root)
    def test_symlink_input_denied(self):
        p,s=self.profile({'deployment_repo_url':'fixture','deployment_revision':'a'*40});f=self.root/'private/input.json';f.unlink();f.symlink_to('/dev/null')
        with self.assertRaises(OSError):g.inputs(p,s,self.root)
    def test_ready_policy_cannot_activate_this_preflight_revision(self):
        p={'schema':'ansible-exact-host-check-v1','task_id':g.TASK,'session_id':g.SESSION,
           'workspace_id':g.WORKSPACE,'heads':g.HEADS,'host_dispatch_authorized':True,
           'profiles':{str(i):{'state':'READY'} for i in range(8)}}
        (self.root/'policy.json').write_text(json.dumps(p))
        with self.assertRaises(g.Denied) as error:g.read_policy(self.root)
        self.assertEqual(error.exception.code,'HOST_EXECUTION_NOT_ADMITTED_IN_THIS_REVISION')
    def test_policy_cannot_sneak_ready_profile_under_false_host_flag(self):
        p={'schema':'ansible-exact-host-check-v1','task_id':g.TASK,'session_id':g.SESSION,
           'workspace_id':g.WORKSPACE,'heads':g.HEADS,'host_dispatch_authorized':False,
           'profiles':{str(i):{'state':'READY' if i==0 else 'INPUTS_REQUIRED'} for i in range(8)}}
        (self.root/'policy.json').write_text(json.dumps(p))
        with self.assertRaises(g.Denied) as error:g.read_policy(self.root)
        self.assertEqual(error.exception.code,'HOST_EXECUTION_NOT_ADMITTED_IN_THIS_REVISION')

if __name__=='__main__':unittest.main()
