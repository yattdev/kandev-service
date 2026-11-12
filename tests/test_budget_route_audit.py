"""Escalation audit of existing dispatch boundaries, using AST-only fixtures.

No broker import, environment access, live token, kernel/socket operation, task
metadata or product execution. Synthetic HMAC values never leave this process.
"""
import ast
import hashlib
import hmac
from pathlib import Path
import types
import unittest
import test_test_worker as base

ROOT=base.ROOT
BROKER=ast.parse((ROOT/'scripts/kandev-agent-docker-broker').read_bytes())
OPS=ast.parse((ROOT/'scripts/kandev-agent-docker-operations.py').read_bytes())

def extract(tree,names,namespace):
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    assert len(nodes)==len(names)
    module=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0),*nodes],type_ignores=[])
    exec(compile(ast.fix_missing_locations(module),'<public-platform-functions>','exec'),namespace)
    return namespace

class Error(RuntimeError):pass

class Lock:
    def __init__(self):self.active=False
    def __enter__(self):assert not self.active;self.active=True
    def __exit__(self,*args):self.active=False

class RouteTests(base.OfflineCase):
    def broker_fixture(self):
        calls=[]
        def dispatch(path):
            calls.append(str(path));return {'handle':lambda *args: {'fixture_dispatch':True}}
        ns=extract(BROKER,{'handle_request','expected_token'},
            {'Path':Path,'hmac':hmac,'hashlib':hashlib,'BrokerError':Error,
             'compose_environment':lambda value:{},'is_within':lambda cwd,root:cwd==root,
             '__file__':str(ROOT/'scripts/kandev-agent-docker-broker'),
             'runpy':types.SimpleNamespace(run_path=dispatch),'SimpleNamespace':types.SimpleNamespace})
        request={'task_root':str(self.base),'cwd':str(self.base),'args':['synthetic-unrecognized-operation']}
        return ns,request,calls
    def test_missing_task_auth_cannot_enter_dynamic_loader(self):
        ns,request,calls=self.broker_fixture()
        with self.assertRaises(Error):ns['handle_request'](request,b'fixture-key-not-live')
        self.assertEqual(calls,[])
    def test_invalid_task_auth_cannot_enter_dynamic_loader(self):
        ns,request,calls=self.broker_fixture();request['token']='synthetic-invalid'
        with self.assertRaises(Error):ns['handle_request'](request,b'fixture-key-not-live')
        self.assertEqual(calls,[])
    def test_fixture_task_auth_enters_existing_ops_not_operator_gateway(self):
        ns,request,calls=self.broker_fixture();key=b'fixture-key-not-live'
        request['token']=ns['expected_token'](key,self.base)
        self.assertEqual(ns['handle_request'](request,key),{'fixture_dispatch':True})
        self.assertEqual(calls,[str(ROOT/'scripts/kandev-agent-docker-operations.py')])
    def native_fixture(self,*,uid=1000,different_hash=False):
        lock=Lock();events=[];source=b'public synthetic module bytes';digest=hashlib.sha256(source).hexdigest()
        original=types.SimpleNamespace(lock=lock)
        def handle(*args):
            self.assertFalse(lock.active);events.append('handler-outside-cache-lock');return {'fixture_only':True}
        adapter=types.SimpleNamespace(control_hash='other' if different_hash else digest,
            handle=handle,reject=lambda *args:events.append('reject-without-renewal'))
        original._registered_admission_v6=adapter
        class Peer:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def getsockopt(self,level,option,size=None):
                if option==10:return 1
                if option==11:return 2
                if option==12:
                    import struct
                    return struct.pack('3i',123,uid,1000)
                if option==77:return 99
                raise AssertionError('unexpected kernel mock')
        ns=extract(OPS,{'native_worker'},
            {'socket':types.SimpleNamespace(fromfd=lambda *a:Peer(),AF_UNIX=1,SOCK_STREAM=2,
                SOL_SOCKET=9,SO_DOMAIN=10,SO_TYPE=11,SO_PEERCRED=12),
             'struct':__import__('struct'),'select':types.SimpleNamespace(select=lambda *args:([],[],[])),
             'os':types.SimpleNamespace(getuid=lambda:1000,close=lambda fd:events.append('peer-handle-closed')),
             'Path':Path,'__file__':str(ROOT/'scripts/kandev-agent-docker-operations.py'),
             'hashlib':hashlib,'native_module_bytes':lambda p:source,'native_worker_error':lambda error:'fixture-denied'})
        broker=types.SimpleNamespace(TEST_WORKERS=original,KANDEV_DB=None,BrokerError=Error)
        stdin=types.SimpleNamespace(stream=types.SimpleNamespace(fileno=lambda:33))
        return ns,broker,stdin,events
    def test_existing_cache_lock_does_not_fence_handler_lifetime(self):
        ns,broker,stdin,events=self.native_fixture()
        result=ns['native_worker'](broker,self.base,self.base,['fixture-only'],stdin,registered=True)
        self.assertEqual(result,{'fixture_only':True})
        self.assertEqual(events,['handler-outside-cache-lock','peer-handle-closed'])
    def test_hash_replacement_is_rejected_without_cache_handover(self):
        ns,broker,stdin,events=self.native_fixture(different_hash=True)
        old=broker.TEST_WORKERS._registered_admission_v6
        with self.assertRaises(Error):ns['native_worker'](broker,self.base,self.base,['fixture-only'],stdin,registered=True)
        self.assertIs(broker.TEST_WORKERS._registered_admission_v6,old)
        self.assertEqual(events,['reject-without-renewal','peer-handle-closed'])
    def test_missing_peer_has_no_numeric_identity_fallback(self):
        ns,broker,stdin,events=self.native_fixture()
        with self.assertRaises(Error):ns['native_worker'](broker,self.base,self.base,['fixture-only'],None,registered=True)
        self.assertEqual(events,[])
    def test_foreign_kernel_peer_denied_before_adapter(self):
        ns,broker,stdin,events=self.native_fixture(uid=1001)
        with self.assertRaises(Error):ns['native_worker'](broker,self.base,self.base,['fixture-only'],stdin,registered=True)
        self.assertEqual(events,['peer-handle-closed'])
    def test_no_forbidden_live_attempt(self):self.assertEqual(base.FORBIDDEN_ATTEMPTS,[])

if __name__=='__main__':unittest.main()
