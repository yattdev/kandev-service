"""Fictitious descriptor-root provision cases. No native admission or hosts.

The fixed production root and baseline hash are replaced only inside the test
copy with a temporary fixture path/hash. This is not a production lease or
original-caller acceptance proof.
"""
import base64
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('provision_checked_ansible',ROOT/'scripts/provision-ansible-check.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class Tests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory(prefix='ansible-check-provision-');self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def fixture(self):
        root=self.root/'task';root.mkdir()
        base=root/p.BASE;base.mkdir()
        admission={'task_id':p.TASK,'session_id':p.SESSION,'task_root':str(root),'files':{'inno-staging/fixture.yml':'unused'}}
        raw=json.dumps(admission).encode();(base/'admission.json').write_bytes(raw)
        policy=json.dumps({'host_dispatch_authorized':False,'profiles':{str(i):{'state':'INPUTS_REQUIRED'} for i in range(8)}}).encode()
        names={'guard.py','bin/ansible-playbook','ansible.cfg','ssh_config','known_hosts','inventory-inno-staging.ini','inventory-inno-prod.ini','policy.json','PUBLIC-CONTRACT.md','view/inno-staging/fixture.yml'}
        files={name:p.encoded(policy if name=='policy.json' else b'public fixture\n',0o500 if name=='bin/ansible-playbook' else 0o400) for name in names}
        data={'request_id':p.REQUEST,'task_id':p.TASK,'session_id':p.SESSION,'target_root':str(root),'target_name':p.CAP_NAME,'files':files}
        code=p.PROVISION.replace(p.TASK_ROOT,str(root)).replace(p.BASE_SHA,hashlib.sha256(raw).hexdigest())
        code=code.replace('==1000','==os.getuid()')
        return root,data,code
    def run_writer(self,data,code):
        output=io.StringIO()
        with mock.patch('sys.stdin',io.StringIO(json.dumps(data))),redirect_stdout(output):exec(compile(code,'<fixture-provision>','exec'),{'__name__':'fixture_provision'})
        return json.loads(output.getvalue())
    def test_new_descriptor_bound_capability_has_exact_files_modes_and_no_host_activation(self):
        root,data,code=self.fixture();record=self.run_writer(data,code)
        self.assertFalse(record['host_dispatch_authorized']);self.assertEqual(record['original_caller_acceptance'],'NOT_RUN')
        self.assertFalse(record['existing_files_modified']);self.assertEqual((root/p.CAP_NAME/'guard.py').stat().st_mode&0o777,0o400)
        self.assertEqual((root/p.CAP_NAME/'bin/ansible-playbook').stat().st_mode&0o777,0o500)
        self.assertEqual((root/p.CAP_NAME/'view').stat().st_mode&0o777,0o500)
    def test_existing_directory_rejects_no_overwrite(self):
        root,data,code=self.fixture();self.run_writer(data,code)
        before=(root/p.CAP_NAME/'guard.py').read_bytes()
        with self.assertRaises(FileExistsError):self.run_writer(data,code)
        self.assertEqual((root/p.CAP_NAME/'guard.py').read_bytes(),before)
    def test_foreign_task_denied_before_creation(self):
        root,data,code=self.fixture();data['task_id']='foreign'
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
        self.assertFalse((root/p.CAP_NAME).exists())
    def test_foreign_session_denied(self):
        root,data,code=self.fixture();data['session_id']='foreign'
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
    def test_alternative_target_directory_denied(self):
        root,data,code=self.fixture();data['target_name']='other'
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
    def test_host_dispatch_flag_cannot_be_enabled_by_this_provision_operation(self):
        root,data,code=self.fixture();raw=json.dumps({'host_dispatch_authorized':True,'profiles':{str(i):{'state':'READY'} for i in range(8)}}).encode();data['files']['policy.json']=p.encoded(raw,0o400)
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
        self.assertFalse((root/p.CAP_NAME).exists())
    def test_corrupt_payload_denied_before_creation(self):
        root,data,code=self.fixture();data['files']['guard.py']['sha256']='0'*64
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
        self.assertFalse((root/p.CAP_NAME).exists())
    def test_extra_or_traversal_file_denied(self):
        root,data,code=self.fixture();data['files']['../outside']=p.encoded(b'fixture',0o400)
        with self.assertRaises(RuntimeError):self.run_writer(data,code)
        self.assertFalse((root/p.CAP_NAME).exists())
    def test_inventory_repeated_membership_merges_only_consistent_binding(self):
        host,groups=p.inventory(b'[one]\nfixture ansible_host=example.invalid\n[two]\nfixture\n','fixture')
        self.assertEqual(host,'example.invalid');self.assertEqual(groups,['one','two'])
    def test_inventory_conflicting_host_binding_denied(self):
        with self.assertRaises(RuntimeError):p.inventory(b'[one]\nfixture ansible_host=one.invalid\n[two]\nfixture ansible_host=two.invalid\n','fixture')
    def test_inventory_connection_or_ssh_override_denied(self):
        with self.assertRaises(RuntimeError):p.inventory(b'[one]\nfixture ansible_host=example.invalid ansible_ssh_common_args=fixture\n','fixture')
    def test_registered_ingress_results_are_not_external_inputs(self):
        source={'inno-staging/tasks/inatrace-origin-preflight.yml':b'- ansible.builtin.assert:\n    that: [inatrace_browser_origin]\n',
                'inno-staging/tasks/inatrace-ingress-preflight.yml':b'- ansible.builtin.stat:\n    path: "{{ inatrace_tls_path }}"\n  register: inatrace_tls_stats\n- ansible.builtin.assert:\n    that: [inatrace_tls_stats.stat.exists]\n'}
        names=p.required_names('inno-staging/inatrace-ingress-staging.yml',[{}],source)
        self.assertNotIn('inatrace_tls_stats',names)
        self.assertIn('inatrace_tls_path',names)
        self.assertIn('inatrace_browser_origin',names)
    def test_named_file_replacement_during_provision_is_detected(self):
        root,data,code=self.fixture()
        needle=' for (parent,leaf),(before,contents) in created.items():'
        injected=" os.unlink('guard.py',dir_fd=capfd)\n fd=os.open('guard.py',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o400,dir_fd=capfd)\n os.write(fd,b'replaced')\n os.close(fd)\n"
        with self.assertRaises(RuntimeError):self.run_writer(data,code.replace(needle,injected+needle))
    def test_named_receipt_replacement_during_provision_is_detected(self):
        root,data,code=self.fixture()
        needle=' for (parent,leaf),(before,contents) in created.items():'
        injected=" os.unlink('provision.json',dir_fd=capfd)\n os.symlink('/dev/null','provision.json',dir_fd=capfd)\n"
        with self.assertRaises(OSError):self.run_writer(data,code.replace(needle,injected+needle))
    def test_named_directory_replacement_during_provision_is_detected(self):
        root,data,code=self.fixture()
        needle=' for sub,fd in dirs.items():'
        injected=" os.rename('bin','old-bin',src_dir_fd=capfd,dst_dir_fd=capfd)\n os.mkdir('bin',0o700,dir_fd=capfd)\n"
        with self.assertRaises(RuntimeError):self.run_writer(data,code.replace(needle,injected+needle))

if __name__=='__main__':unittest.main()
