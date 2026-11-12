"""Canonical combined-input and preserving-loader regressions.

Synthetic fixtures only. OfflineCase rejects live networking, dispatch and
process reads. No private application input or application acceptance is used.
"""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import socket
import struct
import threading
import types
import unittest
from unittest import mock
import test_test_worker as base
import test_effective_runner_contract as historical

worker = base.worker
spec = importlib.util.spec_from_file_location('combined_guest', base.ROOT/'scripts/kandev-test-worker-guest.py')
guest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guest)


class CanonicalBudgetTests(historical.BudgetCandidateTests):
    def setUp(self):
        base.OfflineCase.setUp(self)
        self.worker = worker

    def test_direct_runner_rejects_before_preflight_reservation_or_resources(self):
        runner = types.SimpleNamespace(reserve=mock.Mock())
        selection = {'document': {'version': 2, **self.document(600*1024**2)}, 'identity': [0, 0, 0, 100]}
        validate = mock.Mock()
        with mock.patch.object(worker.Runner, 'preflight') as preflight:
            with self.assertRaisesRegex(worker.WorkerError, 'combined input'):
                worker.Runner.run(runner, base.OWNER, self.base, self.base, ['mvn','test'], validate, selection=selection)
            runner.reserve.assert_not_called()
            preflight.assert_not_called()
            validate.assert_not_called()

    def test_selected_cache_is_required_for_maven_without_mapping_other_paths(self):
        own = {'files': [{'path': '.kandev-test-worker/maven-repository/org/example.jar'}]}
        self.assertTrue(worker.selected_maven_cache(own, ['mvn','test']))
        for path in ('.m2/repository/example.jar', 'other-task/maven-repository/example.jar', 'src/example.java'):
            with self.assertRaisesRegex(worker.WorkerError, 'task-owned Maven cache'):
                worker.selected_maven_cache({'files':[{'path':path}]},['mvn','test'])
        self.assertFalse(worker.selected_maven_cache({'files':[{'path':'src/a.py'}]},['python3','src/a.py']))

    def test_guest_cache_conflicts_are_rejected_without_merge(self):
        root=self.base/'task';home=self.base/'home'
        cache=root/'.kandev-test-worker/maven-repository';cache.mkdir(parents=True)
        (cache/'selected.jar').write_bytes(b'public selected fixture')
        occupied=home/'.m2/repository';occupied.mkdir(parents=True)
        (occupied/'sentinel').write_bytes(b'public preloaded fixture')
        with self.assertRaisesRegex(guest.ProtocolError,'ambiguous_maven_cache'):
            guest.install_task_maven_cache({'root':str(root)},home,os.getuid(),os.getgid())
        self.assertEqual((occupied/'sentinel').read_bytes(),b'public preloaded fixture')
        self.assertFalse((occupied/'selected.jar').exists())


class CapabilityTests(base.OfflineCase):
    def policy(self):
        return {'runner_image':worker.APPROVED_RUNNER_CONTRACT['runner']['oci_index_id'],
                'runner_manifest_sha256':worker.APPROVED_RUNNER_CONTRACT['runner']['runner_manifest_sha256'],
                'max_workers':2,'timeout_seconds':1800,'retention_seconds':86400}

    def test_read_only_contract_reports_exact_loaded_revision_and_immutable_tools(self):
        service=types.SimpleNamespace(control_hash='a'*64)
        provenance={'policy_sha256':'b'*64,'selected_policy_sha256':'c'*64}
        with mock.patch.object(worker,'native_file_hash',return_value='a'*64):
            report=worker.worker_capabilities(service,self.policy(),base.OWNER,provenance,True)
        self.assertTrue(report['read_only']);self.assertTrue(report['loaded_matches_installed'])
        self.assertEqual(report['owner'],base.OWNER)
        self.assertEqual(report['control_sha256'],'a'*64)
        self.assertEqual(report['policy_sha256'],'b'*64)
        self.assertEqual(report['limits']['combined_input_bytes'],1073741824)
        self.assertEqual(report['limits']['records'],100000)
        self.assertEqual(report['limits']['path_bytes'],16777216)
        self.assertEqual(report['runner_contract']['toolchain']['maven_version'],'3.9.9')
        self.assertEqual(report['runner_contract']['toolchain']['java_version'],'21.0.11+10-alpine-r0')
        self.assertFalse(report['isolation']['host_docker_socket'])
        self.assertFalse(report['isolation']['host_home'])
        self.assertFalse(report['application_tests_run'])

    def test_unqualified_runner_never_inherits_another_runner_contract(self):
        with mock.patch.object(worker,'native_file_hash',return_value='a'*64):
            result=worker.worker_capabilities(types.SimpleNamespace(control_hash='a'*64),
                {**self.policy(),'runner_image':'sha256:'+'f'*64},base.OWNER,{'policy_sha256':'b'*64},True)
        self.assertFalse(result['runner_contract_qualified']);self.assertIsNone(result['runner_contract'])

    def test_loaded_hash_drift_is_reported_as_drift(self):
        with mock.patch.object(worker,'native_file_hash',return_value='f'*64):
            result=worker.worker_capabilities(types.SimpleNamespace(control_hash='a'*64),self.policy(),base.OWNER,{'policy_sha256':'b'*64},True)
        self.assertFalse(result['loaded_matches_installed'])
        self.assertEqual(result['installed_control_sha256'],'f'*64)

    def test_bootstrap_requires_matching_selected_activation(self):
        with mock.patch.object(worker,'load_policy',return_value=self.policy()), \
             mock.patch.object(worker,'native_file_hash',return_value='a'*64), \
             mock.patch.object(worker,'load_selected_policy',return_value='c'*64) as selected:
            result=worker.installation_preflight()
            self.assertTrue(result['enabled']);self.assertEqual(result['control_sha256'],'a'*64)
            selected.assert_called_once_with(worker.SELECTED_POLICY,worker.POLICY,'a'*64)
            selected.side_effect=worker.WorkerError('selected source mode is not activated')
            with self.assertRaises(worker.WorkerError):worker.installation_preflight()

    def test_disabled_distribution_default_is_supported_without_activation(self):
        with mock.patch.object(worker,'load_policy',side_effect=worker.WorkerError('disabled')), \
             mock.patch.object(worker,'read_record',return_value={'version':1,'enabled':False}), \
             mock.patch.object(worker,'load_selected_policy') as selected:
            self.assertEqual(worker.installation_preflight(),{'version':1,'enabled':False})
            selected.assert_not_called()


class RevisionLoaderTests(base.OfflineCase):
    SOURCE = b'''SELECTED_POLICY='synthetic-selected-policy'
def load_selected_policy(path, policy, control):
    if policy != 'synthetic-policy': raise ValueError('mismatched synthetic policy')
    return 'synthetic-policy-hash'
class ExistingRegisteredService:
    def __init__(self, original, database, control_hash, protocol_generation):
        self.original=original
        self.control_hash=control_hash
    def handle(self, root, cwd, args, pid, peer_fd):
        return {'returncode':0,'loaded':self.control_hash}
'''

    @contextlib.contextmanager
    def fixture(self):
        namespace=runpy.run_path(str(base.ROOT/'scripts/kandev-agent-docker-operations.py'))
        old=types.SimpleNamespace(control_hash='a'*64)
        registrar=object()
        original=types.SimpleNamespace(lock=threading.RLock(),launches=registrar,
            policy_path='synthetic-policy',_registered_admission_v6=old)
        broker=types.SimpleNamespace(TEST_WORKERS=original,KANDEV_DB='fixture',BrokerError=worker.WorkerError)
        peer=mock.MagicMock()
        peer.__enter__.return_value=peer
        def option(level,key,*args):
            if key==socket.SO_DOMAIN:return socket.AF_UNIX
            if key==socket.SO_TYPE:return socket.SOCK_STREAM
            if key==socket.SO_PEERCRED:return struct.pack('3i',123,1000,1000)
            if key==77:return 400
            raise AssertionError('unexpected socket option')
        peer.getsockopt.side_effect=option
        source=[self.SOURCE]
        with mock.patch.dict(namespace['native_worker'].__globals__,{'native_module_bytes':lambda path:source[0]}), \
             mock.patch.object(namespace['socket'],'fromfd',return_value=peer), \
             mock.patch.object(namespace['os'],'getuid',return_value=1000), \
             mock.patch.object(namespace['os'],'close'), \
             mock.patch.object(namespace['select'],'select',return_value=([],[],[])):
            stdin=types.SimpleNamespace(stream=types.SimpleNamespace(fileno=lambda:999))
            def call():return namespace['handle'](broker,self.base,self.base,['kandev-worker-v6-registered','capabilities'],stdin)
            yield source,original,old,registrar,call

    def test_revision_change_retains_original_registrar_and_old_adapter(self):
        with self.fixture() as (source,original,old,registrar,call):
            first=call();self.assertEqual(first,call())
            source[0]+=b'\n# second reviewed synthetic revision\n'
            second=call();self.assertNotEqual(first['loaded'],second['loaded'])
            self.assertIs(original._registered_admission_v6,old)
            self.assertIs(original.launches,registrar)
            slots=[value for key,value in vars(original).items() if key.startswith('_registered_admission_v6_')]
            self.assertEqual(len(slots),2)
            self.assertTrue(all(slot.original is original for slot in slots))

    def test_mismatched_policy_denies_without_replacing_old_cache(self):
        with self.fixture() as (_source,original,old,_registrar,call):
            original.policy_path='wrong-policy'
            with self.assertRaises(worker.WorkerError):call()
            self.assertIs(original._registered_admission_v6,old)
            self.assertFalse(any(key.startswith('_registered_admission_v6_') for key in vars(original)))

    def test_revision_retention_is_bounded_and_same_revision_is_reusable(self):
        with self.fixture() as (source,original,old,_registrar,call):
            for index in range(8):
                source[0]=self.SOURCE+('# revision %d\n'%index).encode();call();call()
            source[0]=self.SOURCE+b'# revision nine\n'
            with self.assertRaises(worker.WorkerError):call()
            self.assertIs(original._registered_admission_v6,old)


class BrokerBootstrapTests(base.OfflineCase):
    def test_captured_hash_must_match_bootstrap_before_service_construction(self):
        module = runpy.run_path(str(base.ROOT/'scripts/kandev-agent-docker-broker'))
        factory = mock.Mock(return_value=types.SimpleNamespace())
        bootstrap = mock.Mock(return_value={'enabled': True, 'control_sha256': 'b'*64})
        captured = {'installation_preflight': bootstrap, 'Service': factory}
        with mock.patch.dict(module['configured_worker_service'].__globals__, {
                'load_worker_control': lambda path: (captured, 'a'*64)}):
            with self.assertRaisesRegex(module['BrokerError'], 'before service construction'):
                module['configured_worker_service']('synthetic-path', 'synthetic-db')
            factory.assert_not_called()
            bootstrap.return_value = {'enabled': True, 'control_sha256': 'a'*64}
            service = module['configured_worker_service']('synthetic-path', 'synthetic-db')
            self.assertEqual(service.control_hash, 'a'*64)
            factory.assert_called_once_with('synthetic-db')


if __name__=='__main__':unittest.main()
