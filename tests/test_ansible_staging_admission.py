"""Offline staging-boundary regressions. No Ansible, SSH or task invocation."""
import hashlib
import importlib.util
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('staging', REPO/'scripts/kandev-ansible-staging-admission.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


class StagingAdmission(unittest.TestCase):
    def setUp(self):
        self.owner = dict(task_id=g.TASK, session_id=g.SESSION, workspace_id=g.WORKSPACE,
            root=g.ROOT, execution_id='11111111-1111-1111-1111-111111111111',
            incarnation='22222222-2222-2222-2222-222222222222',
            environment_id='33333333-3333-3333-3333-333333333333', ownership_generation=1)
        self.files = {name:b'public synthetic fixture\n' for name in g.SOURCE}
        self.pins = {name:hashlib.sha256(raw).hexdigest() for name, raw in self.files.items()}

    def admit(self, **changes):
        args = dict(cwd=g.CWD, argv=list(g.CHECK), approved=self.owner,
            current=self.owner, head=g.HEAD, expected=self.pins, observed=self.files)
        args.update(changes)
        return g.admit(**args)

    def test_missing_all_six_settings_does_not_block_check_admission(self):
        self.assertEqual(self.admit()['mode'], 'check')
        self.assertEqual(self.admit()['settings'], {})

    def test_contract_is_read_only_and_not_installation_claim(self):
        result = self.admit(argv=['--contract'])
        self.assertEqual(result['mode'], 'contract')
        self.assertFalse(result['executor_installed'])
        self.assertFalse(result['production_authorized'])

    def test_production_and_argv_escape_vectors(self):
        vectors = [[], ['--version'], list(g.CHECK)+['--diff'],
            list(g.CHECK)+['-e','ansible_check_mode=false'], ['--discover-staging-metadata','prod17']]
        for value in ('prod17', 'all', '*', 'staging10:prod17', g.HOST, 'staging10,prod17'):
            vector = list(g.CHECK); vector[3] = value; vectors.append(vector)
        for value in ('coup-docker-prod.yml','../inno-prod/coup-docker-prod.yml',
                      '/tmp/coup-docker-staging.yml','inatrace-backend-staging.yml'):
            vector = list(g.CHECK); vector[4] = value; vectors.append(vector)
        for vector in vectors:
            with self.subTest(vector=vector), self.assertRaises(g.Denied):self.admit(argv=vector)

    def test_wrong_cwd_including_production_denied(self):
        for cwd in (g.ROOT, g.ROOT+'/inno-prod', g.CWD+'/', '/tmp/inno-staging'):
            with self.subTest(cwd=cwd), self.assertRaises(g.Denied):self.admit(cwd=cwd)

    def test_predecessor_session_never_reused(self):
        other = dict(self.owner, session_id='af32a1d0-da84-453d-94ab-cb9769725719')
        with self.assertRaises(g.Denied):self.admit(approved=other, current=other)

    def test_wrong_task_root_workspace_denied(self):
        for key, value in (('task_id', self.owner['execution_id']), ('root', '/data/tasks/other'),
                           ('workspace_id', self.owner['execution_id'])):
            other = dict(self.owner, **{key:value})
            with self.subTest(key=key), self.assertRaises(g.Denied):g.launch(other)

    def test_execution_incarnation_environment_generation_drift_denied(self):
        for key, value in (('execution_id', self.owner['incarnation']),
                ('incarnation', self.owner['execution_id']), ('environment_id', self.owner['execution_id']),
                ('ownership_generation', 2)):
            with self.subTest(key=key), self.assertRaises(g.Denied):
                self.admit(current=dict(self.owner, **{key:value}))

    def test_incomplete_or_untyped_launch_denied(self):
        cases = [None, {}, dict(self.owner, ownership_generation=True),
                 dict(self.owner, execution_id='unknown'), dict(self.owner, unexpected='private')]
        for case in cases:
            with self.subTest(case=type(case)), self.assertRaises(g.Denied):g.launch(case)

    def test_stale_source_head_denied(self):
        with self.assertRaises(g.Denied):self.admit(head='a5274a6e4fd70fff061dc9092acd89b423ad7c40')

    def test_changed_inventory_and_source_bytes_denied(self):
        for name in g.SOURCE:
            with self.subTest(name=name), self.assertRaises(g.Denied):
                self.admit(observed=dict(self.files, **{name:b'changed'}))

    def test_missing_or_added_control_drift_denied(self):
        omitted = dict(self.files); omitted.pop('inventory')
        for files in (omitted, dict(self.files, **{'group_vars/all.yml':b'private'})):
            with self.assertRaises(g.Denied):self.admit(observed=files)

    def test_generated_inventory_has_no_production_or_settings(self):
        self.assertEqual(g.inventory(), ('[staging]\nstaging10 ansible_host='+g.HOST+'\n').encode())
        self.assertNotIn(b'prod', g.inventory())
        self.assertNotIn(b'ansible_password', g.inventory())

    def test_unknown_setting_keys_and_secret_bodies_denied(self):
        for key in ('ansible_host','ansible_user','ansible_ssh_common_args','ansible_check_mode',
                    'APP_KEY','password','deployment_revision','deployment_repo_url','lookup'):
            with self.subTest(key=key), self.assertRaises(g.Denied):g.settings({key:'opaque'})

    def test_settings_are_optional_not_fabricated(self):
        self.assertEqual(g.settings({}), {})
        self.assertEqual(g.settings({'coup_loopback_port':12345}), {'coup_loopback_port':12345})

    def test_invalid_and_production_networks_denied(self):
        for value in ('example-production','example-prod','example-staging;id', '{{ fixture }}', 'a'*64+'-staging'):
            with self.subTest(value=value), self.assertRaises(g.Denied):
                g.settings({'co_up_inatrace_network_name':value})

    def test_non_path_injection_and_source_overlap_denied(self):
        for value in ('/','../private','/tmp//x','/tmp/../x','/opt/production/env',
                '/tmp/{{x}}','/tmp/x\n', '/opt/co-up-inatrace/staging/co-up/source',
                '/opt/co-up-inatrace/staging/co-up/source/commit/file'):
            with self.subTest(value=value), self.assertRaises(g.Denied):
                g.settings({'coup_runtime_env_file':value})

    def test_port_bounds_and_types(self):
        for value in (1024,65535):self.assertEqual(g.settings({'coup_loopback_port':value})['coup_loopback_port'],value)
        for value in (True,1023,65536,'8080','{{8080}}'):
            with self.subTest(value=value), self.assertRaises(g.Denied):g.settings({'coup_loopback_port':value})

    def test_discovery_without_site_settings_is_bounded_metadata_only(self):
        self.assertEqual(set(g.discovery_references({}, {})), {'project_directory','compose_reference'})
        self.assertEqual(self.admit(argv=['--discover-staging-metadata'])['mode'],'discovery')

    def test_reference_grammar_is_not_target_authorization(self):
        approved = {'coup_runtime_env_file':'/fixture/approved-staging.env'}
        for value in ('/etc/shadow', '/srv/prod-data/env', '/fixture/other-staging.env'):
            with self.subTest(value=value), self.assertRaises(g.Denied):
                g.discovery_references({'coup_runtime_env_file':value}, approved)
        self.assertEqual(g.discovery_references(approved, approved)['coup_runtime_env_file'],
                         approved['coup_runtime_env_file'])

    def test_discovery_does_not_claim_actual_port_or_network(self):
        row = dict(exists=True,isreg=True,isdir=False,islnk=False)
        out = g.discovery_projection({'coup_runtime_env_file':row},
                                     {'coup_runtime_env_file':'/fixture/approved.env'})
        self.assertEqual(out['network_runtime_status'],'UNKNOWN')
        self.assertEqual(out['port_runtime_status'],'UNKNOWN')
        self.assertFalse(out['configuration_contents_read'])

    def test_discovery_refuses_secret_fields_unbounded_inventory_and_links(self):
        row = dict(exists=True,isreg=True,isdir=False,islnk=False)
        cases = [{'unexpected':row}, {'coup_runtime_env_file':dict(row,content='secret')},
                 {'coup_runtime_env_file':dict(row,islnk=True)},
                 {'coup_runtime_env_file':dict(row,exists='true')}]
        for case in cases:
            with self.assertRaises(g.Denied):g.discovery_projection(case,
                {'coup_runtime_env_file':'/fixture/approved.env'})

    def test_projection_rejects_unobserved_reference_and_contradictory_stat(self):
        expected = {'coup_runtime_env_file':'/fixture/approved.env'}
        cases = [{}, {'coup_runtime_env_file':dict(exists=False,isreg=True,isdir=False,islnk=False)},
                 {'coup_runtime_env_file':dict(exists=True,isreg=True,isdir=True,islnk=False)},
                 {'coup_runtime_env_file':dict(exists=True,isreg=False,isdir=False,islnk=False)}]
        for case in cases:
            with self.assertRaises(g.Denied):g.discovery_projection(case, expected)


if __name__ == '__main__':unittest.main()
