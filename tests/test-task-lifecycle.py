#!/usr/bin/env python3
"""Kernel-peer and source-bound synthetic acceptance, isolated from live data."""
import argparse
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock
import uuid

parser = argparse.ArgumentParser()
parser.add_argument('--installed', action='store_true')
parser.add_argument('--isolated', action='store_true')
parser.add_argument('--source-root', default=str(Path(__file__).resolve().parents[1]))
config, remaining = parser.parse_known_args()
ROOT = Path(config.source_root)

if not config.isolated:
    bootstrap = '''import os,sys,shutil
from pathlib import Path
script=Path('/tmp/lifecycle-fixture.py');script.write_bytes(sys.stdin.buffer.read())
if '--installed' not in sys.argv:
 destination=Path('/fixture-platform/scripts');destination.mkdir(parents=True)
 for name in ('kandev-agent-docker-broker','kandev-agent-docker-operations.py','kandev-test-worker.py'):
  target=destination/name;shutil.copyfile('/fixture-inputs/'+name,target);target.chmod(0o555)
 for name in ('docker','kandev-agent-docker-client'):
  target=Path('/usr/local/bin')/name;shutil.copyfile('/fixture-inputs/'+name,target);target.chmod(0o555)
backend=Path('/app/apps/backend/bin/kandev')
shutil.copyfile('/usr/bin/python3',backend);backend.chmod(0o555)
os.execv(str(backend),['__backend','-I',str(script),'--isolated',*sys.argv[1:]])
'''
    argv = ['bwrap', '--unshare-user', '--uid', '0', '--gid', '0', '--unshare-net',
            '--tmpfs', '/', '--ro-bind', '/usr', '/usr', '--ro-bind', '/lib', '/lib',
            '--ro-bind', '/lib64', '/lib64', '--ro-bind', '/bin', '/bin',
            '--ro-bind', '/proc', '/proc', '--dev', '/dev', '--dir', '/etc',
            '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache', '--dir', '/tmp',
            '--dir', '/run', '--dir', '/data/tasks', '--dir', '/app/apps/backend/bin',
            '--chdir', '/tmp', '--die-with-parent', '--clearenv',
            '--setenv', 'PATH', '/usr/local/bin:/usr/bin:/bin']
    if not config.installed:
        argv += ['--tmpfs', '/usr/local/bin', '--ro-bind', str(ROOT / 'docker-host-path-wrapper.sh'),
                 '/fixture-inputs/docker', '--ro-bind', str(ROOT / 'scripts/kandev-agent-docker-client'),
                 '/fixture-inputs/kandev-agent-docker-client']
        for name in ('kandev-agent-docker-broker','kandev-agent-docker-operations.py','kandev-test-worker.py'):
            argv += ['--ro-bind', str(ROOT/'scripts'/name), '/fixture-inputs/'+name]
    argv += ['/usr/bin/python3', '-I', '-c', bootstrap, '--source-root', '/fixture-platform']
    if config.installed:
        argv.append('--installed')
    result = subprocess.run(argv, input=Path(__file__).read_bytes())
    raise SystemExit(result.returncode)

sys.argv = [sys.argv[0], *remaining]
BROKER = Path('/usr/local/bin/kandev-agent-docker-broker') if config.installed else ROOT / 'scripts/kandev-agent-docker-broker'
OPS = Path('/usr/local/bin/kandev-agent-docker-operations.py') if config.installed else ROOT / 'scripts/kandev-agent-docker-operations.py'
loader = importlib.machinery.SourceFileLoader('lifecycle_broker', str(BROKER))
spec = importlib.util.spec_from_loader(loader.name, loader)
broker = importlib.util.module_from_spec(spec)
loader.exec_module(broker)
operations = runpy.run_path(str(OPS))
Lifecycle = operations['TaskLifecycle']


def uid(number):
    return str(uuid.UUID(int=number))


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='lifecycle-fixture-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = Path('/data/tasks') / ('coordinator-' + uuid.uuid4().hex)
        self.root.mkdir()
        self.addCleanup(self.root.rmdir)
        self.database = self.base / 'fixture.db'
        with sqlite3.connect(self.database) as db:
            db.executescript('''
                CREATE TABLE workspaces(id TEXT PRIMARY KEY,name TEXT,owner_id TEXT);
                CREATE TABLE tasks(id TEXT PRIMARY KEY,workspace_id TEXT,archived_at TEXT,
                    workflow_id TEXT,workflow_step_id TEXT,state TEXT,updated_at TEXT);
                CREATE TABLE task_plans(task_id TEXT PRIMARY KEY,content TEXT);
                CREATE TABLE task_environments(id TEXT,task_id TEXT,workspace_path TEXT,
                    task_dir_name TEXT,status TEXT,ownership_generation INTEGER);
                CREATE TABLE task_sessions(id TEXT,task_id TEXT,task_environment_id TEXT,
                    state TEXT,queue_incarnation_id TEXT,workspace_path TEXT);
                CREATE TABLE executors_running(task_id TEXT,session_id TEXT,agent_execution_id TEXT,
                    pid INTEGER,local_pid INTEGER,status TEXT,runtime TEXT,worktree_path TEXT,metadata TEXT);
                CREATE TABLE repositories(id TEXT,workspace_id TEXT,local_path TEXT,deleted_at TEXT);
                CREATE TABLE task_repositories(task_id TEXT,repository_id TEXT);
            ''')
            db.executemany('INSERT INTO workspaces VALUES(?,?,?)', [
                (uid(1),'own','user-a'),(uid(2),'foreign same owner','user-a'),(uid(3),'foreign','user-b')])
            db.executemany('INSERT INTO tasks VALUES(?,?,?,?,?,?,?)', [
                (uid(10),uid(1),None,uid(100),uid(101),'IN_PROGRESS','2026-11-25T00:00:00Z'),
                (uid(11),uid(1),None,uid(100),uid(101),'CREATED','2026-11-25T00:00:00Z'),
                (uid(12),uid(1),'2026-11-24T00:00:00Z',uid(100),uid(102),'COMPLETED','2026-11-24T00:00:00Z'),
                (uid(13),uid(2),None,uid(200),uid(201),'CREATED','2026-11-25T00:00:00Z'),
                (uid(14),uid(3),None,uid(300),uid(301),'CREATED','2026-11-25T00:00:00Z')])
            db.execute('INSERT INTO task_plans VALUES(?,?)',(uid(12),'retained-plan-content-must-not-be-read'))
            db.execute('INSERT INTO task_environments VALUES(?,?,?,?,?,?)',
                       (uid(20),uid(10),str(self.root),self.root.name,'ready',1))
            db.execute('INSERT INTO task_sessions VALUES(?,?,?,?,?,?)',
                       (uid(30),uid(10),uid(20),'RUNNING',uid(40),str(self.root)))
            db.execute('INSERT INTO executors_running VALUES(?,?,?,?,?,?,?,?,?)',
                       (uid(10),uid(30),uid(50),os.getpid(),os.getpid(),'running','standalone',str(self.root),'{}'))
            db.execute('INSERT INTO repositories VALUES(?,?,?,NULL)',(uid(60),uid(1),broker.COORDINATOR_REPOSITORY))
            db.execute('INSERT INTO task_repositories VALUES(?,?)',(uid(10),uid(60)))
        for name,value in [('KANDEV_DB',self.database),('COORDINATOR_AUDIT_LOG',self.base/'audit.jsonl')]:
            patch = mock.patch.object(broker,name,value)
            patch.start();self.addCleanup(patch.stop)
        self.queries = []
        original_db = broker.kandev_db
        def database():
            result = original_db()
            result.set_trace_callback(self.queries.append)
            return result
        patch = mock.patch.object(broker,'kandev_db',side_effect=database)
        patch.start();self.addCleanup(patch.stop)
        patch = mock.patch.object(broker,'run_command',side_effect=AssertionError('unexpected engine/process operation'))
        self.commands = patch.start();self.addCleanup(patch.stop)
        self.b = SimpleNamespace(**vars(broker))

    def sql(self,statement,parameters=()):
        with sqlite3.connect(self.database) as db:
            db.execute(statement,parameters)

    def snapshot(self):
        with sqlite3.connect(self.database) as db:
            return '\n'.join(db.iterdump())

    def execute(self,number=11,args=None,root=None):
        left,right = socket.socketpair()
        with left,right,right.makefile('rb') as stream:
            return Lifecycle(self.b,root or self.root,broker.FramedInput(stream)).handle(args or [uid(number)])

    def code(self,result):
        self.assertEqual(result['returncode'],78)
        return json.loads(result['stdout'])['error']['code']

    def assert_no_target_query(self):
        self.assertFalse(any('AS has_plan' in q for q in self.queries))

    def tearDown(self):
        self.commands.assert_not_called()

    def test_active_planless_read_preserves_all_tables(self):
        before = self.snapshot();result = self.execute();data = json.loads(result['stdout'])
        self.assertEqual(result['returncode'],0)
        self.assertEqual(data['lifecycle'],'active')
        self.assertEqual(data['plan'],{'status':'absent','code':'PLAN_NOT_FOUND'})
        self.assertLessEqual(len(result['stdout'].encode()),4096)
        self.assertEqual(before,self.snapshot())

    def test_archived_plan_is_retained_without_content_read(self):
        before = self.snapshot();result = self.execute(12);data = json.loads(result['stdout'])
        self.assertEqual(result['returncode'],0)
        self.assertEqual(data['lifecycle'],'archived')
        self.assertEqual(data['plan'],{'status':'present','code':None})
        self.assertNotIn('retained-plan-content',result['stdout'])
        self.assertEqual(before,self.snapshot())
        self.assertFalse(any('SELECT content' in q for q in self.queries))

    def test_missing_and_both_foreign_workspaces_are_identically_masked(self):
        missing = self.execute(999)
        self.assertEqual(self.code(missing),'TASK_NOT_FOUND_OR_INACCESSIBLE')
        self.assertEqual(json.loads(missing['stdout'])['error']['deletion_evidence'],'unproven')
        self.assertEqual(missing,self.execute(13));self.assertEqual(missing,self.execute(14))

    def test_missing_socket_peer_denies_before_target(self):
        self.assertEqual(self.code(Lifecycle(self.b,self.root,None).handle([uid(11)])),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_exited_original_peer_pidfd_denies_before_target(self):
        listener = socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        with listener:
            endpoint = str(self.base/'exited.sock');listener.bind(endpoint);listener.listen(1)
            child = subprocess.Popen(['/usr/bin/python3','-I','-c',
                'import socket,sys;s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1])',endpoint])
            connection,_ = listener.accept();child.wait(timeout=5)
            with connection,connection.makefile('rb') as stream:
                result = Lifecycle(self.b,self.root,broker.FramedInput(stream)).handle([uid(11)])
        self.assertEqual(self.code(result),'ACCESS_DENIED');self.assert_no_target_query()

    def test_malformed_target_and_identity_override_are_rejected(self):
        for args in (['not-a-uuid'],[uid(11),'--session-id',uid(30)]):
            self.assertEqual(self.code(self.execute(args=args)),'INVALID_ARGUMENT')
        self.assert_no_target_query()

    def test_ordinary_task_denied_before_target(self):
        self.sql('UPDATE repositories SET local_path=?',('/data/home/Code/ordinary',))
        self.assertEqual(self.code(self.execute()),'ACCESS_DENIED');self.assert_no_target_query()

    def test_other_launch_pid_denied_before_target(self):
        self.sql('UPDATE executors_running SET pid=999999999,local_pid=999999999')
        self.assertEqual(self.code(self.execute()),'ACCESS_DENIED');self.assert_no_target_query()

    def test_revoked_session_denied_before_target(self):
        self.sql("UPDATE task_sessions SET state='COMPLETED'")
        self.assertEqual(self.code(self.execute()),'ACCESS_DENIED');self.assert_no_target_query()

    def test_mismatched_session_environment_denied_before_target(self):
        self.sql('UPDATE task_sessions SET task_environment_id=?',(uid(999),))
        self.assertEqual(self.code(self.execute()),'ACCESS_DENIED');self.assert_no_target_query()

    def test_ambiguous_launch_has_no_sole_session_fallback(self):
        self.sql('INSERT INTO task_sessions SELECT ?,task_id,task_environment_id,state,?,workspace_path FROM task_sessions',(uid(31),uid(41)))
        self.sql('INSERT INTO executors_running SELECT task_id,?,?,pid,local_pid,status,runtime,worktree_path,metadata FROM executors_running',(uid(31),uid(51)))
        self.assertEqual(self.code(self.execute()),'ACCESS_DENIED');self.assert_no_target_query()

    def native_shared_controller(self, scenario='valid'):
        """Real installed guard + private controller/backend; no auth mocks."""
        canonical = Path(broker.COORDINATOR_REPOSITORY)
        canonical.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git','init','-q',str(canonical)],check=True)
        self.addCleanup(shutil.rmtree, canonical)
        subprocess.run(['git','-C',str(canonical),'-c','user.name=Fixture',
                        '-c','user.email=fixture@example.invalid','commit','-qm','fixture','--allow-empty'],check=True)
        checkout = self.root/'coordinator'
        subprocess.run(['git','-C',str(canonical),'worktree','add','-qb',self.root.name,str(checkout)],check=True)
        self.addCleanup(shutil.rmtree, checkout)
        self.sql('CREATE TABLE task_workspace_folders(task_id TEXT,local_path TEXT)')
        for table in ('task_sessions','task_environments'):
            self.sql('UPDATE '+table+' SET workspace_path=?',(str(checkout),))
        self.sql('UPDATE executors_running SET worktree_path=?,metadata=?',
                 (str(checkout),json.dumps({'original_workspace_path':str(checkout)})))
        self.sql('INSERT INTO task_sessions SELECT ?,task_id,task_environment_id,state,?,workspace_path FROM task_sessions',
                 (uid(31),uid(41)))
        self.sql('INSERT INTO executors_running SELECT task_id,?,?,pid,local_pid,status,runtime,worktree_path,metadata FROM executors_running',
                 (uid(31),uid(51)))
        if scenario=='guard_drift':
            guard=Path('/usr/local/bin/kandev-agent-guard');original=guard.read_bytes()
            def restore_guard():
                guard.chmod(0o755);guard.write_bytes(original);guard.chmod(0o555)
            self.addCleanup(restore_guard)
            guard.chmod(0o755);guard.write_bytes(original+b'\n');guard.chmod(0o555)
        key=b'private-native-fixture-key'
        endpoint=self.root/'native.sock'
        child_code = '''import os,subprocess,json
if os.environ.get('FIXTURE_SCENARIO')=='spoof_client':
 os.environ.update(KANDEV_SESSION_ID='00000000-0000-0000-0000-00000000001f',KANDEV_INSTANCE_ID='00000000-0000-0000-0000-000000000033')
r=subprocess.run(['/usr/local/bin/docker','kandev','task-lifecycle',os.environ['FIXTURE_TARGET']],capture_output=True,text=True,timeout=10)
print(json.dumps({'returncode':r.returncode,'stdout':r.stdout,'stderr':r.stderr}),flush=True)
'''
        controller_code = '''import os,subprocess,sys
sys.stdin.readline()
command=['/usr/local/bin/kandev-agent-guard','--','/usr/bin/python3','-I','-c',sys.argv[1]]
if os.environ.get('FIXTURE_SCENARIO')=='untrusted_parent':
 command=['/usr/bin/python3','-I','-c','import subprocess,sys;sys.exit(subprocess.call(sys.argv[1:]))',*command]
sys.exit(subprocess.call(command))
'''
        env={**os.environ,'HOME':'/data/home','KANDEV_TASK_ID':uid(10),'KANDEV_SESSION_ID':uid(30),'KANDEV_INSTANCE_ID':uid(50),
             'KANDEV_DB':str(self.database),'KANDEV_COORDINATOR_SCOPE_AUDIT_LOG':str(self.base/'scope.jsonl'),
             'KANDEV_AGENT_GUARD_ACTIVE':'1','KANDEV_AGENT_GUARD_SCOPE':'project',
             'KANDEV_AGENT_DOCKER_ROOT':str(self.root),'KANDEV_AGENT_DOCKER_SOCKET':str(endpoint),
             'KANDEV_AGENT_DOCKER_TOKEN':broker.expected_token(key,self.root),
             'FIXTURE_TARGET':uid(13) if scenario=='foreign' else uid(12),'FIXTURE_SCENARIO':scenario}
        if scenario=='wrong_execution':env['KANDEV_INSTANCE_ID']=uid(51)
        if scenario=='missing_ids':env.pop('KANDEV_INSTANCE_ID')
        if scenario=='wrong_workspace':env['KANDEV_WORKSPACE_ID']=uid(2)
        with broker.ThreadedUnixServer(str(endpoint),broker.BrokerHandler) as server:
            server.broker_key=key
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            child=None
            try:
                child=subprocess.Popen(['/usr/local/bin/agentctl','-I','-c',controller_code,child_code],
                    cwd=checkout,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                self.sql('UPDATE executors_running SET pid=?,local_pid=?',(child.pid,child.pid))
                if scenario=='duplicate_exact':
                    self.sql('INSERT INTO executors_running SELECT * FROM executors_running WHERE session_id=?',(uid(30),))
                before=self.snapshot()
                stdout,stderr=child.communicate('go\n',timeout=15)
                self.assertEqual(child.returncode,0,stderr)
                self.assertEqual(stderr,'')
                self.assertEqual(before,self.snapshot())
                return json.loads(stdout)
            finally:
                if child is not None and child.poll() is None:
                    child.kill();child.communicate(timeout=5)
                server.shutdown();thread.join(timeout=5)
                endpoint.unlink(missing_ok=True)

    def test_native_shared_controller_uses_original_exact_guard(self):
        result=self.native_shared_controller()
        self.assertEqual(result['returncode'],0,result)
        audit=json.loads((self.base/'audit.jsonl').read_text().splitlines()[-1])
        self.assertEqual(audit['session_id'],uid(30));self.assertEqual(audit['execution_id'],uid(50))

    def test_native_client_environment_cannot_choose_other_launch(self):
        result=self.native_shared_controller('spoof_client')
        self.assertEqual(result['returncode'],0,result)
        audit=json.loads((self.base/'audit.jsonl').read_text().splitlines()[-1])
        self.assertEqual(audit['session_id'],uid(30));self.assertEqual(audit['execution_id'],uid(50))

    def test_native_wrong_execution_denied(self):
        self.assertEqual(self.code(self.native_shared_controller('wrong_execution')),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_native_missing_ids_denied(self):
        self.assertEqual(self.code(self.native_shared_controller('missing_ids')),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_native_duplicate_exact_launch_denied(self):
        self.assertEqual(self.code(self.native_shared_controller('duplicate_exact')),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_native_untrusted_parent_denied(self):
        self.assertEqual(self.code(self.native_shared_controller('untrusted_parent')),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_native_wrong_workspace_denied(self):
        self.assertEqual(self.code(self.native_shared_controller('wrong_workspace')),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_native_guard_drift_denied(self):
        self.assertEqual(self.code(self.native_shared_controller('guard_drift')),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_native_foreign_workspace_remains_masked(self):
        result=self.native_shared_controller('foreign')
        self.assertEqual(self.code(result),'TASK_NOT_FOUND_OR_INACCESSIBLE')
        self.assertEqual(json.loads(result['stdout'])['error']['deletion_evidence'],'unproven')

    def test_wrong_registered_root_denied_before_target(self):
        self.assertEqual(self.code(self.execute(root=Path('/data/tasks/unregistered-fixture'))),'ACCESS_DENIED')
        self.assert_no_target_query()

    def test_archived_caller_denied_before_target(self):
        self.sql('UPDATE tasks SET archived_at=? WHERE id=?',('2026-01-01',uid(10)))
        self.assertEqual(self.code(self.execute()),'ACCESS_DENIED');self.assert_no_target_query()

    def test_real_validator_pin_drift_is_unavailable(self):
        with mock.patch.object(Lifecycle,'VALIDATOR_SHA256','0'*64):
            self.assertEqual(self.code(self.execute()),'METADATA_UNAVAILABLE')
        self.assert_no_target_query()

    def test_real_validator_custody_rejects_writable_copy(self):
        source = OPS.with_name('kandev-test-worker.py').read_bytes()
        candidate = self.base/'writable-validator.py';candidate.write_bytes(source);candidate.chmod(0o666)
        with self.assertRaises(broker.BrokerError):
            broker.load_worker_control(candidate)

    def test_caller_storage_fault_is_not_missing(self):
        self.sql('DROP TABLE executors_running')
        self.assertEqual(self.code(self.execute()),'METADATA_UNAVAILABLE');self.assert_no_target_query()

    def test_target_storage_fault_is_not_missing(self):
        self.sql('DROP TABLE task_plans')
        self.assertEqual(self.code(self.execute()),'METADATA_UNAVAILABLE')
        original = Lifecycle.target
        def remove_and_read(instance, *args):
            self.database.unlink()
            return original(instance, *args)
        with mock.patch.object(Lifecycle, 'target', remove_and_read):
            self.assertEqual(self.code(self.execute()), 'METADATA_UNAVAILABLE')

    def test_caller_revocation_during_read_discards_result(self):
        original = Lifecycle.target
        def revoke(instance,*args):
            result=original(instance,*args);self.sql("UPDATE task_sessions SET state='COMPLETED'");return result
        with mock.patch.object(Lifecycle,'target',revoke):
            self.assertEqual(self.code(self.execute()),'ACCESS_DENIED')

    def test_incarnation_change_during_read_discards_result(self):
        original = Lifecycle.target
        def change(instance,*args):
            result=original(instance,*args);self.sql('UPDATE task_sessions SET queue_incarnation_id=?',(uid(42),));return result
        with mock.patch.object(Lifecycle,'target',change):
            self.assertEqual(self.code(self.execute()),'ACCESS_DENIED')

    def test_projection_bound(self):
        self.sql('UPDATE tasks SET state=? WHERE id=?',('x'*5000,uid(11)))
        self.assertEqual(self.code(self.execute()),'METADATA_UNAVAILABLE')

    def test_audit_failure_is_typed_and_does_not_leak_path(self):
        directory=self.base/'audit-directory';directory.mkdir()
        with mock.patch.object(broker,'COORDINATOR_AUDIT_LOG',directory):
            result=self.execute()
        self.assertEqual(self.code(result),'METADATA_UNAVAILABLE')
        self.assertNotIn(str(self.base),result['stdout']+result['stderr'])

    def test_full_wrapper_hmac_pidfd_and_metadata_path(self):
        key=b'synthetic-lifecycle-key-not-a-production-credential'
        endpoint=self.base/'broker.sock'
        with broker.ThreadedUnixServer(str(endpoint),broker.BrokerHandler) as server:
            server.broker_key=key
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                env={**os.environ,'KANDEV_AGENT_GUARD_ACTIVE':'1','KANDEV_AGENT_GUARD_SCOPE':'project',
                    'KANDEV_AGENT_DOCKER_ROOT':str(self.root),'KANDEV_AGENT_DOCKER_SOCKET':str(endpoint),
                    'KANDEV_AGENT_DOCKER_TOKEN':broker.expected_token(key,self.root)}
                result=subprocess.run(['/usr/local/bin/docker','kandev','task-lifecycle',uid(12)],
                    cwd=self.root,env=env,input='',capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(json.loads(result.stdout)['lifecycle'],'archived')
                self.assertEqual(result.stderr,'')
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
                    connection.settimeout(5);connection.connect(str(endpoint))
                    payload={'task_root':str(self.root),'cwd':str(self.root),
                        'token':broker.expected_token(key,self.root),
                        'args':['kandev','task-lifecycle',uid(11)],
                        'peer_pid':999999999,'session_id':uid(999),'workspace_id':uid(2)}
                    connection.sendall(json.dumps(payload).encode()+b'\n'+b'\0'*4)
                    connection.shutdown(socket.SHUT_WR)
                    response=bytearray()
                    while True:
                        data=connection.recv(4096)
                        if not data:break
                        response.extend(data)
                    reply=json.loads(response)
                    self.assertEqual(reply['returncode'],0)
                    self.assertEqual(json.loads(reply['stdout'])['workspace_id'],uid(1))
                audit=json.loads((self.base/'audit.jsonl').read_text().splitlines()[-1])
                self.assertEqual(audit['session_id'],uid(30))
                env['KANDEV_AGENT_DOCKER_TOKEN']='wrong';self.queries.clear()
                result=subprocess.run(['/usr/local/bin/docker','kandev','task-lifecycle',uid(12)],
                    cwd=self.root,env=env,input='',capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,78);self.assert_no_target_query()
            finally:
                server.shutdown();thread.join(timeout=5);self.assertFalse(thread.is_alive())


if __name__=='__main__':
    print(json.dumps({'installed':config.installed,'broker_sha256':hashlib.sha256(BROKER.read_bytes()).hexdigest(),
        'operations_sha256':hashlib.sha256(OPS.read_bytes()).hexdigest(),
        'fixture':'private namespaces; live /data /run /app hidden; copied public interpreter backend',
        'authorization_mocks':0,'live_task_operations':0,'real_engine_calls':0,'restarts':0}),flush=True)
    unittest.main(verbosity=2)
