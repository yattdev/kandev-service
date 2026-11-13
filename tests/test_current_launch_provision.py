"""Synthetic registrar/descriptor tests; no real peer, task, DB or network."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
import types
import struct
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('current_launch', REPO/'scripts/kandev-current-launch.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
CONTROL = 'a' * 64
IDENTIFIER = '44444444-4444-4444-4444-444444444444'


class FakeRegistrar:
    def __init__(self, root, guard_fd):
        self.original = types.SimpleNamespace(lock=threading.RLock(), entries={},
                                               verify_retained=lambda *a:None)
        self.control_hash = 'b' * 64
        self.record = dict(id=IDENTIFIER, epoch='private-registry-epoch', root=str(root),
            root_identity=(root.stat().st_dev,root.stat().st_ino), pidfd=guard_fd,guard_pid=1234,guard_start=100,
            owner=dict(task_id=g.SCOPE['task_id'], workspace_id=g.SCOPE['workspace_id'],
                session_id=g.SCOPE['session_id'], execution_id='11111111-1111-1111-1111-111111111111',
                incarnation='22222222-2222-2222-2222-222222222222',
                environment_id='33333333-3333-3333-3333-333333333333',ownership_generation=1,
                private_canary='DO_NOT_EXPORT_PRIVATE_OWNER_FIELD'),
            token='DO_NOT_EXPORT_REGISTRATION_TOKEN')
        self.original.entries[IDENTIFIER]=self.record
        self.revoked=False;self.ambiguous=False;self.verifications=0;self.retained_calls=0
        self.hook=None

    def bind(self, root, pid, fd):
        if self.ambiguous or pid!=123 or self.revoked or not g.alive(fd):
            raise ValueError('PRIVATE_AUTHENTICATION_CANARY')
        return IDENTIFIER

    def verify(self, identifier, root, pid, fd):
        self.verifications+=1
        self.bind(root,pid,fd)
        if self.hook:self.hook(self.verifications)
        return self.original.entries[identifier]

    def retained(self, identifier, root, expected, guard_fd, root_fd):
        self.retained_calls+=1
        if self.revoked or not g.alive(guard_fd) or self.original.entries.get(identifier) is not expected:
            raise ValueError('PRIVATE_RETAINED_CANARY')
        if (os.fstat(root_fd).st_dev,os.fstat(root_fd).st_ino)!=tuple(expected['root_identity']):
            raise ValueError('root changed')
        return expected


class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='current-launch-synthetic-')
        self.base=Path(self.temp.name);self.root=self.base/'task';self.root.mkdir(mode=0o700)
        self.descriptors=[]
        self.peer_read,self.peer_write=self.pipe();self.guard_read,self.guard_write=self.pipe()
        self.peer=g.Peer(123,self.peer_read);self.now=0
        self.registrar=FakeRegistrar(self.root,self.guard_read)
        self.scope=dict(g.SCOPE,root=str(self.root))
        self.manager=g.Manager(self.registrar,self.scope,CONTROL,clock=lambda:self.now)

    def pipe(self):
        pair=os.pipe();self.descriptors.extend(pair);return pair

    def close_fd(self,fd):
        os.close(fd);self.descriptors.remove(fd)

    def tearDown(self):
        self.manager.close()
        for fd in self.descriptors:os.close(fd)
        self.temp.cleanup()
        self.assertFalse(self.base.exists())

    def issue(self):return self.manager.issue(self.root,self.peer)

    def test_export_closed_scalar_no_canary_registration_or_files(self):
        before=copy.deepcopy({k:v for k,v in self.registrar.record.items() if k!='owner'})
        out=self.manager.export(self.root,self.peer)
        self.assertEqual(set(out['owner']),set(g.OWNER));self.assertEqual(out['schema'],g.SCHEMA)
        self.assertTrue(out['current']);self.assertFalse(out['host_execution_authorized'])
        self.assertNotIn('DO_NOT_EXPORT',json.dumps(out));self.assertNotIn('private-registry-epoch',json.dumps(out))
        self.assertEqual(before,{k:v for k,v in self.registrar.record.items() if k!='owner'})
        self.assertEqual(list(self.root.iterdir()),[])

    def test_foreign_peer_and_ambiguous_registration_deny(self):
        for peer in (g.Peer(999,self.peer_read),):
            with self.assertRaises(g.Denied):self.manager.export(self.root,peer)
        self.registrar.ambiguous=True
        with self.assertRaises(g.Denied) as error:self.issue()
        self.assertNotIn('CANARY',str(error.exception));self.assertEqual(self.manager.tickets,{})

    def test_wrong_root_task_workspace_session_deny(self):
        other=self.base/'foreign';other.mkdir()
        with self.assertRaises(g.Denied):self.manager.export(other,self.peer)
        for key in ('task_id','workspace_id','session_id'):
            original=self.registrar.record['owner'][key]
            self.registrar.record['owner'][key]='99999999-9999-9999-9999-999999999999'
            with self.subTest(key=key),self.assertRaises(g.Denied):self.issue()
            self.registrar.record['owner'][key]=original

    def test_missing_and_invalid_owner_fields_deny(self):
        for key,value in (('incarnation',None),('ownership_generation',True),('execution_id','private-canary')):
            before=self.registrar.record['owner'][key];self.registrar.record['owner'][key]=value
            with self.subTest(key=key),self.assertRaises(g.Denied):self.issue()
            self.registrar.record['owner'][key]=before

    def test_concurrent_generation_drift_before_publication_denies(self):
        def drift(count):
            if count==2:self.registrar.record['owner']['ownership_generation']=2
        self.registrar.hook=drift
        with self.assertRaises(g.Denied):self.issue()
        self.assertEqual(self.manager.tickets,{})

    def test_replaced_registration_same_data_denies(self):
        def replace(count):
            if count==2:self.registrar.original.entries[IDENTIFIER]=dict(self.registrar.record)
        self.registrar.hook=replace
        with self.assertRaises(g.Denied):self.issue()
        self.assertEqual(self.manager.tickets,{})

    def test_dead_peer_and_revoked_guard_deny(self):
        self.close_fd(self.peer_write)
        with self.assertRaises(g.Denied):self.issue()
        self.assertEqual(self.manager.tickets,{})

    def test_guard_death_during_issue_closes_unpublished_handles(self):
        def die(count):
            if count==2:self.close_fd(self.guard_write)
        self.registrar.hook=die
        with self.assertRaises(g.Denied):self.issue()
        self.assertEqual(self.manager.tickets,{})

    def test_retained_root_and_guard_handles_closed_only_by_owner_release(self):
        result=self.issue();ticket=self.manager.tickets[result['lease_id']]
        root_fd,guard_fd=ticket['root_fd'],ticket['guard_fd']
        self.assertNotEqual(guard_fd,self.guard_read);self.assertFalse(os.get_inheritable(root_fd))
        self.assertFalse(os.get_inheritable(guard_fd));os.fstat(guard_fd)
        out=self.manager.release(result['lease_id'],self.root,self.peer)
        self.assertEqual(out['state'],'RELEASED');os.fstat(self.guard_read)
        for fd in (root_fd,guard_fd):
            with self.assertRaises(OSError):os.fstat(fd)

    def test_duplicate_lease_replay_and_release_replay_deny(self):
        result=self.issue()
        with self.assertRaises(g.Denied):self.issue()
        self.manager.release(result['lease_id'],self.root,self.peer)
        with self.assertRaises(g.Denied):self.manager.release(result['lease_id'],self.root,self.peer)

    def test_expiry_boundary_closes_handles_and_never_consumes(self):
        result=self.issue();root_fd=self.manager.tickets[result['lease_id']]['root_fd']
        self.now=g.TTL
        self.assertEqual(self.manager.status(result['lease_id'],self.root,self.peer)['state'],'EXPIRED')
        with self.assertRaises(OSError):os.fstat(root_fd)
        publisher=mock.Mock()
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publisher)
        publisher.assert_not_called()

    def test_existing_retention_tick_expires_idle_lease_without_caller(self):
        result=self.issue();fd=self.manager.tickets[result['lease_id']]['root_fd']
        self.now=g.TTL;self.manager.collect()
        self.assertEqual(self.manager.tickets[result['lease_id']]['state'],'EXPIRED')
        with self.assertRaises(OSError):os.fstat(fd)

    def test_old_registrar_without_new_api_cannot_issue_unusable_lease(self):
        del self.registrar.original.verify_retained
        with self.assertRaises(g.Denied) as error:self.issue()
        self.assertEqual(str(error.exception),'RETAINED_REGISTRAR_API_UNAVAILABLE')
        self.assertEqual(self.manager.tickets,{})

    def test_root_replacement_denies_before_any_publisher(self):
        result=self.issue();self.root.rename(self.base/'retained');self.root.mkdir(mode=0o700)
        publisher=mock.Mock()
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publisher)
        publisher.assert_not_called()

    def test_symlink_or_group_writable_root_denies(self):
        self.root.chmod(0o770)
        with self.assertRaises(g.Denied):self.issue()
        self.root.chmod(0o700);self.root.rename(self.base/'retained');self.root.symlink_to(self.base/'retained')
        with self.assertRaises(g.Denied):self.issue()

    def test_consume_once_uses_duplicate_fd_under_original_lock(self):
        result=self.issue();seen=[]
        def publish(fd):
            self.assertTrue(self.registrar.original.lock._is_owned());seen.append(fd)
            f=os.open('own-synthetic-publication',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400,dir_fd=fd)
            os.write(f,b'fixture');os.close(f)
        out=self.manager.consume_retained(result['lease_id'],publish)
        self.assertEqual(out['state'],'CONSUMED');self.assertEqual(len(seen),1)
        self.assertEqual((self.root/'own-synthetic-publication').read_bytes(),b'fixture')
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publish)
        self.assertEqual(len(seen),1);self.assertGreaterEqual(self.registrar.retained_calls,3)

    def test_peer_can_exit_but_retained_use_never_spoofs_peer_pid(self):
        result=self.issue();self.close_fd(self.peer_write)
        with mock.patch.object(self.registrar,'bind',side_effect=AssertionError('no substituted peer')):
            out=self.manager.consume_retained(result['lease_id'],lambda fd:None)
        self.assertEqual(out['state'],'CONSUMED')

    def test_revoked_registration_and_changed_generation_deny_retained_use(self):
        result=self.issue();self.registrar.revoked=True;publisher=mock.Mock()
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publisher)
        publisher.assert_not_called();self.registrar.revoked=False
        self.registrar.record['owner']['ownership_generation']=2
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publisher)
        publisher.assert_not_called()

    def test_in_place_guard_identity_drift_is_not_hidden_by_record_reference(self):
        result=self.issue();publisher=mock.Mock()
        self.registrar.record['guard_start']+=1
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publisher)
        publisher.assert_not_called()

    def test_failed_effect_is_unknown_and_blocks_new_lease_without_retry(self):
        result=self.issue();publisher=mock.Mock(side_effect=RuntimeError('PRIVATE_CANARY'))
        with self.assertRaises(g.Denied) as error:self.manager.consume_retained(result['lease_id'],publisher)
        self.assertEqual(str(error.exception),'PROVISION_OUTCOME_UNKNOWN_NO_REPLAY')
        self.assertEqual(self.manager.status(result['lease_id'],self.root,self.peer)['state'],'UNKNOWN_NO_REPLAY')
        with self.assertRaises(g.Denied):self.issue()
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],publisher)
        self.assertEqual(publisher.call_count,1)

    def test_post_effect_generation_drift_is_unknown_not_success(self):
        result=self.issue()
        def drift(fd):self.registrar.record['owner']['ownership_generation']=2
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],drift)
        self.assertEqual(self.manager.tickets[result['lease_id']]['state'],'UNKNOWN_NO_REPLAY')

    def test_expiry_during_effect_is_unknown_and_closes_handles(self):
        result=self.issue()
        def slow(fd):self.now=g.TTL
        with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],slow)
        ticket=self.manager.tickets[result['lease_id']]
        self.assertEqual(ticket['state'],'UNKNOWN_NO_REPLAY');self.assertNotIn('root_fd',ticket)

    def test_publisher_closed_or_reused_borrow_cannot_report_success_or_close_foreign_fd(self):
        result=self.issue();foreign=[]
        def faulty(fd):
            os.close(fd)
            other=os.open(self.base/'unrelated-fixture',os.O_WRONLY|os.O_CREAT,0o600)
            foreign.append(other)
        try:
            with self.assertRaises(g.Denied):self.manager.consume_retained(result['lease_id'],faulty)
            os.fstat(foreign[0])
            self.assertEqual(self.manager.tickets[result['lease_id']]['state'],'UNKNOWN_NO_REPLAY')
            with self.assertRaises(g.Denied):self.issue()
        finally:
            for fd in foreign:os.close(fd)

    def test_cleanup_error_after_effect_is_unknown_and_not_retried(self):
        result=self.issue();borrowed=[];real_close=os.close
        def publisher(fd):borrowed.append(fd)
        def fail_close(fd):
            if borrowed and fd==borrowed[0]:raise OSError('synthetic-close-unknown')
            return real_close(fd)
        try:
            with mock.patch.object(g.os,'close',side_effect=fail_close),self.assertRaises(g.Denied):
                self.manager.consume_retained(result['lease_id'],publisher)
            self.assertEqual(self.manager.tickets[result['lease_id']]['state'],'UNKNOWN_NO_REPLAY')
            with self.assertRaises(g.Denied):self.issue()
        finally:
            for fd in borrowed:real_close(fd)

    def test_capacity_is_bounded_without_touching_original_registry(self):
        before=self.registrar.original.entries.copy()
        with mock.patch.object(g,'MAX_LEASES',1):
            result=self.issue();self.manager.release(result['lease_id'],self.root,self.peer)
            with self.assertRaises(g.Denied):self.issue()
        self.assertEqual(before,self.registrar.original.entries)

    def test_closed_argv_no_identity_override_or_public_consume(self):
        for args in ([],['lease',g.SCOPE['session_id']],['export','--root','/foreign'],
                     ['consume',IDENTIFIER],['register'],['status','../foreign']):
            with self.subTest(args=args),self.assertRaises(g.Denied):g.dispatch(self.manager,self.root,self.peer,args)

    def test_attach_retains_tickets_and_forbids_silent_control_handover(self):
        first=g.attach(self.registrar,self.scope,CONTROL)
        try:
            result=first.issue(self.root,self.peer)
            self.assertIs(first,g.attach(self.registrar,self.scope,CONTROL))
            self.assertIn(result['lease_id'],first.tickets)
            with self.assertRaises(g.Denied):g.attach(self.registrar,self.scope,'c'*64)
        finally:first.close()

    def test_shutdown_closes_only_own_handles_and_never_reopens(self):
        result=self.issue();fd=self.manager.tickets[result['lease_id']]['root_fd']
        self.manager.close();os.fstat(self.guard_read)
        with self.assertRaises(OSError):os.fstat(fd)
        with self.assertRaises(g.Denied):self.issue()

    def fake_connection(self,uid=None,pidfd=True):
        outer=self
        class Connection:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def getsockopt(self,level,option,*args):
                if option==g.socket.SO_DOMAIN:return g.socket.AF_UNIX
                if option==g.socket.SO_TYPE:return g.socket.SOCK_STREAM
                if option==g.socket.SO_PEERCRED:return struct.pack('3i',123,os.getuid() if uid is None else uid,os.getgid())
                if option==77:
                    if not pidfd:raise OSError('unsupported synthetic kernel')
                    return os.dup(outer.peer_read)
                raise AssertionError('unexpected socket option')
        return Connection()

    def test_kernel_peer_requires_original_pidfd_and_closes_only_its_duplicate(self):
        with mock.patch.object(g.socket,'fromfd',return_value=self.fake_connection()),\
             mock.patch.object(g.os,'pidfd_open',side_effect=AssertionError('numeric fallback')):
            with g.kernel_peer(types.SimpleNamespace(fileno=lambda:5)) as peer:
                self.assertEqual(peer.pid,123);fd=peer.pidfd;os.fstat(fd)
            with self.assertRaises(OSError):os.fstat(fd)
        os.fstat(self.peer_read)

    def test_kernel_peer_wrong_uid_or_missing_pidfd_denies_without_fallback(self):
        for connection in (self.fake_connection(uid=os.getuid()+1),self.fake_connection(pidfd=False)):
            with mock.patch.object(g.socket,'fromfd',return_value=connection),\
                 mock.patch.object(g.os,'pidfd_open',side_effect=AssertionError('numeric fallback')),\
                 self.assertRaises(g.Denied):
                with g.kernel_peer(types.SimpleNamespace(fileno=lambda:5)):pass

    def test_actual_operations_two_loads_retain_namespace_peer_type_and_tickets(self):
        source=(REPO/'docs/current-launch-provision-cd17684f/operations-candidate.py.txt').read_bytes()
        ops=types.ModuleType('synthetic_ops');ops.__file__='/synthetic/kandev-agent-docker-operations.py'
        exec(compile(source,ops.__file__,'exec'),ops.__dict__)
        module_source=(REPO/'scripts/kandev-current-launch.py').read_bytes().replace(
            repr(g.SCOPE['root']).encode(),repr(str(self.root)).encode())
        worker_source=b'class RegisteredLaunches:\n def __new__(cls, original, control_hash): return original.test_adapter\n'
        self.registrar.original.test_adapter=self.registrar
        def control(path):return module_source if path.name=='kandev-current-launch.py' else worker_source
        broker=types.SimpleNamespace(TEST_WORKERS=types.SimpleNamespace(launches=self.registrar.original),BrokerError=RuntimeError)
        stdin=types.SimpleNamespace(stream=types.SimpleNamespace(fileno=lambda:5))
        with mock.patch.object(ops,'native_module_bytes',side_effect=control),\
             mock.patch.object(g.socket,'fromfd',side_effect=lambda *args:self.fake_connection()):
            first=json.loads(ops.current_launch_maintenance(broker,self.root,['lease'],stdin)['stdout'])
            second=json.loads(ops.current_launch_maintenance(broker,self.root,['status',first['lease_id']],stdin)['stdout'])
            self.assertEqual(second['state'],'ISSUED')
            third=json.loads(ops.current_launch_maintenance(broker,self.root,['release',first['lease_id']],stdin)['stdout'])
            self.assertEqual(third['state'],'RELEASED')
        self.registrar.original._current_launch_provision_v1.close()


class ActualRegistrarApiTests(LeaseTests):
    # Do not inherit the generic test set a second time: loader below selects
    # only this class's own api_* methods for its additional regressions.
    def setUp(self):
        super().setUp()
        path=REPO/'docs/current-launch-provision-cd17684f/worker-registrar-candidate.py.txt'
        self.worker=types.ModuleType('retained_registrar_candidate');self.worker.__file__=str(path)
        exec(compile(path.read_bytes(),str(path),'exec'),self.worker.__dict__)
        self.original=self.worker.Launches('synthetic-never-opened-db')
        record=self.registrar.record;record['epoch']=self.original.epoch
        self.original.entries[IDENTIFIER]=record
        self.stack=__import__('contextlib').ExitStack()
        self.stack.enter_context(mock.patch.object(self.worker,'process',return_value={'start':100}))
        self.stack.enter_context(mock.patch.object(self.worker,'ancestry',return_value={1234:{'start':100}}))
        self.stack.enter_context(mock.patch.object(self.worker,'metadata',return_value=copy.deepcopy(record['owner'])))
        self.root_fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY);self.descriptors.append(self.root_fd)

    def tearDown(self):
        self.stack.close();super().tearDown()

    def api_valid_existing_registration_returns_same_record_without_peer_substitution(self):
        result=self.original.verify_retained(IDENTIFIER,self.root,self.registrar.record,self.guard_read,self.root_fd)
        self.assertIs(result,self.registrar.record)
        self.worker.metadata.assert_called_once()

    def api_generation_drift_denies(self):
        self.worker.metadata.return_value=dict(self.registrar.record['owner'],ownership_generation=2)
        with self.assertRaises(self.worker.WorkerError):
            self.original.verify_retained(IDENTIFIER,self.root,self.registrar.record,self.guard_read,self.root_fd)

    def api_replaced_record_or_wrong_root_descriptor_denies(self):
        self.original.entries[IDENTIFIER]=dict(self.registrar.record)
        with self.assertRaises(self.worker.WorkerError):
            self.original.verify_retained(IDENTIFIER,self.root,self.registrar.record,self.guard_read,self.root_fd)
        self.original.entries[IDENTIFIER]=self.registrar.record
        other=self.base/'other';other.mkdir();fd=os.open(other,os.O_RDONLY|os.O_DIRECTORY)
        try:
            with self.assertRaises(self.worker.WorkerError):
                self.original.verify_retained(IDENTIFIER,self.root,self.registrar.record,self.guard_read,fd)
        finally:os.close(fd)

    def api_guard_death_and_start_reuse_deny(self):
        self.worker.process.return_value={'start':101}
        with self.assertRaises(self.worker.WorkerError):
            self.original.verify_retained(IDENTIFIER,self.root,self.registrar.record,self.guard_read,self.root_fd)
        self.worker.process.return_value={'start':100};self.close_fd(self.guard_write)
        with self.assertRaises(self.worker.WorkerError):
            self.original.verify_retained(IDENTIFIER,self.root,self.registrar.record,self.guard_read,self.root_fd)


def load_tests(loader, standard_tests, pattern):
    suite=loader.loadTestsFromTestCase(LeaseTests)
    for name in ActualRegistrarApiTests.__dict__:
        if name.startswith('api_'):suite.addTest(ActualRegistrarApiTests(name))
    return suite


if __name__=='__main__':unittest.main()
