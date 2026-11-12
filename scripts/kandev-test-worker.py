#!/usr/bin/python3
"""Backend-owned disposable KVM test workers. No host Docker API is delegated."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import selectors
import socket
import socketserver
import sqlite3
import stat
import struct
import subprocess
import sys
import tarfile
import threading
import time
import uuid

VERSION = 1
CONTROL = '/run/kandev-agent-docker/worker-control.sock'
POLICY = '/etc/kandev/test-workers.json'
STATE = '/data/test-workers'
GUARD = '/usr/local/bin/kandev-agent-guard'
ACTIVE_SESSIONS = ('CREATED', 'STARTING', 'RUNNING', 'WAITING_FOR_INPUT')
ACTIVE_EXECUTIONS = ('starting', 'prepared', 'running', 'ready')
ID = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
IMAGE = re.compile(r'^sha256:[0-9a-f]{64}$')
MAX_SOURCE = 1024 ** 3
MAX_FILES = 100000
MAX_OUTPUT = 32 * 1024 ** 2
MAX_HEADER = 16384
MAX_COMMAND = 65536
MAX_ARCHIVE = MAX_SOURCE + 64 * 1024 ** 2
MAX_LEASES = 4096
MAX_LAUNCH_METADATA = 256 * 1024
ADMISSION_LOCK = threading.RLock()
NATIVE_BINARY_LOCK = threading.RLock()
NATIVE_BINARY_CACHE = {}


class WorkerError(RuntimeError):
    """Messages are fixed, content-free errors suitable for the caller."""


def require(condition, message):
    if not condition:
        raise WorkerError(message)


def decode(data):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate worker field')
            result[key] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=pairs)
    except (ValueError, UnicodeError):
        raise WorkerError('invalid worker record') from None


def read_record(path, limit=MAX_HEADER * 16):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size <= limit,
                'worker record exceeds custody limit')
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'worker record exceeds custody limit')
    return decode(data)


def atomic_json(path, record):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.parent / ('.' + uuid.uuid4().hex)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(record, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def process(pid):
    """Kernel process identity, not an environment or caller claim."""
    try:
        directory = Path('/proc') / str(pid)
        raw = (directory / 'stat').read_text()
        fields = raw[raw.rfind(')') + 2:].split()
        return {'pid': pid, 'ppid': int(fields[1]), 'start': int(fields[19]),
                'mnt': os.readlink(directory / 'ns/mnt'),
                'pidns': os.readlink(directory / 'ns/pid'),
                'userns': os.readlink(directory / 'ns/user'),
                'exe': os.stat(directory / 'exe'),
                'cwd': os.readlink(directory / 'cwd'),
                'argv': (directory / 'cmdline').read_bytes().split(b'\0')[:-1]}
    except (OSError, ValueError, IndexError):
        raise WorkerError('worker launch process is unavailable') from None


def ancestry(pid):
    result = {}
    for _ in range(128):
        require(pid not in result, 'invalid worker process ancestry')
        current = process(pid)
        result[pid] = current
        # All required native provenance ends at the installed backend. Its
        # root-owned init/supervisor parent is outside the caller's authority
        # and may be intentionally unreadable to the service UID.
        if b'__backend' in current.get('argv', [])[:3]:
            trusted = Path('/app/apps/backend/bin/kandev').stat()
            executable = current.get('exe')
            if (executable is not None and trusted.st_uid in (0, os.getuid()) and not trusted.st_mode & 0o022
                    and (executable.st_dev, executable.st_ino) == (trusted.st_dev, trusted.st_ino)):
                return result
        if current['ppid'] <= 0 or current['ppid'] == pid:
            return result
        pid = current['ppid']
    raise WorkerError('worker process ancestry exceeds limit')


def metadata(database, root, hints=None, ancestors=None, registering=False, native=None):
    """Resolve only the requesting task's exact active launch and incarnation."""
    root = Path(root)
    require(root.parent == Path('/data/tasks') and re.fullmatch(r'[A-Za-z0-9_-]+', root.name),
            'test workers require a registered task root')
    hints = hints or {}
    task_hint, session_hint = hints.get('task_id', ''), hints.get('session_id', '')
    workspace_hint = hints.get('workspace_id', '')
    require(not any((task_hint, session_hint, workspace_hint)) or
            (ID.fullmatch(task_hint) and ID.fullmatch(session_hint)
             and (not workspace_hint or ID.fullmatch(workspace_hint))), 'invalid worker launch binding')
    with sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True, timeout=5) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute('''
            SELECT t.id AS task_id,t.workspace_id,s.id AS session_id,
                   s.queue_incarnation_id AS incarnation,e.id AS environment_id,
                   e.ownership_generation,x.agent_execution_id AS execution_id,x.pid,x.local_pid,
                   x.status AS execution_status,
                   e.workspace_path AS environment_workspace_path,
                   s.workspace_path AS session_workspace_path,
                   CASE WHEN length(CAST(x.metadata AS BLOB))<=? THEN
                    CASE WHEN json_valid(x.metadata) THEN
                     CASE WHEN json_type(x.metadata)='object' THEN
                       CASE WHEN json_type(x.metadata,'$.original_workspace_path') IS NULL
                         THEN x.worktree_path
                         WHEN json_type(x.metadata,'$.original_workspace_path')='text'
                         THEN json_extract(x.metadata,'$.original_workspace_path')
                       END
                     END
                    END
                   END AS launch_workspace_path,
                   CASE WHEN length(CAST(x.metadata AS BLOB))<=? THEN
                     CASE WHEN json_valid(x.metadata) THEN
                       json_type(x.metadata,'$.original_workspace_path')
                     END
                   END AS execution_path_type
            FROM task_environments e JOIN tasks t ON t.id=e.task_id
            JOIN task_sessions s ON s.task_id=t.id AND s.task_environment_id=e.id
            JOIN executors_running x ON x.task_id=t.id AND x.session_id=s.id
            WHERE e.task_dir_name=? AND t.archived_at IS NULL
              AND e.status IN ('creating','ready')
              AND s.state IN ('CREATED','STARTING','RUNNING','WAITING_FOR_INPUT')
              AND x.status IN ('starting','prepared','running','ready')
              AND x.runtime='standalone'
              AND (SELECT count(*) FROM json_each(
                  CASE WHEN length(CAST(x.metadata AS BLOB))>? THEN '{}'
                    WHEN json_valid(x.metadata) THEN x.metadata ELSE '{}' END)
                   WHERE key='original_workspace_path') <= 1
            LIMIT 65
            ''', (MAX_LAUNCH_METADATA, MAX_LAUNCH_METADATA, root.name, MAX_LAUNCH_METADATA)).fetchall()
    require(len(rows) <= 64, 'worker launch inventory exceeds limit')
    eligible = []
    for row in rows:
        row = dict(row)
        path = row['launch_workspace_path']
        if not isinstance(path, str) or os.path.normpath(path) != path:
            continue
        if path != str(root) and not path.startswith(str(root) + '/'):
            continue
        if row['execution_path_type'] is not None and (
                path != row['environment_workspace_path'] or path != row['session_workspace_path']):
            continue
        if task_hint and (row['task_id'] != task_hint or row['session_id'] != session_hint):
            continue
        if workspace_hint and row['workspace_id'] != workspace_hint:
            continue
        if native is not None and (row['execution_id'] != native['execution_id']
                or row['local_pid'] != native['controller_pid']
                or row['execution_status'] not in ('running', 'ready')):
            continue
        pids = {int(row[key] or 0) for key in ('pid', 'local_pid')} - {0}
        if ancestors is not None and pids and not pids.intersection(ancestors):
            continue
        # Missing launch PIDs are accepted only at the trusted pre-sandbox
        # registration event, with an exact native task/session pair.
        if not pids and (not registering or not task_hint or row['execution_status'] != 'starting'):
            continue
        if not all(isinstance(row[key], str) and ID.fullmatch(row[key]) for key in (
                'task_id', 'workspace_id', 'session_id', 'incarnation', 'environment_id', 'execution_id')):
            continue
        if type(row['ownership_generation']) is not int or row['ownership_generation'] < 1:
            continue
        eligible.append(row)
    require(len(eligible) == 1, 'worker launch is not uniquely authenticated')
    owner = {key: eligible[0][key] for key in (
        'task_id', 'workspace_id', 'session_id', 'incarnation', 'environment_id',
        'ownership_generation', 'execution_id')}
    if eligible[0]['execution_path_type'] is not None:
        owner['execution_workspace_path'] = eligible[0]['launch_workspace_path']
    return owner


def native_launch_ids(data):
    """Select only managed nonsecret IDs; never retain other environment fields."""
    require(isinstance(data, bytes) and len(data) <= 1024 * 1024, 'native launch environment exceeds limit')
    keys = {b'KANDEV_TASK_ID': 'task_id', b'KANDEV_SESSION_ID': 'session_id',
            b'KANDEV_INSTANCE_ID': 'execution_id', b'KANDEV_WORKSPACE_ID': 'workspace_id'}
    result = {}
    for entry in data.split(b'\0'):
        key, separator, value = entry.partition(b'=')
        if key in keys:
            name = keys[key]
            require(separator and name not in result, 'native launch identity is ambiguous')
            try:
                text = value.decode('ascii')
            except UnicodeError:
                raise WorkerError('native launch identity is invalid') from None
            require(ID.fullmatch(text), 'native launch identity is invalid')
            result[name] = text
    require({'task_id', 'session_id', 'execution_id'} <= set(result), 'native launch identity is incomplete')
    return result


def native_file_hash(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
                and info.st_nlink == 1 and info.st_size <= 1024 * 1024,
                'native admission control is not trusted')
        data = stream.read(1024 * 1024 + 1)
    require(len(data) <= 1024 * 1024, 'native admission control exceeds limit')
    return hashlib.sha256(data).hexdigest()


def native_boot_id():
    value = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    require(ID.fullmatch(value), 'native boot identity is unavailable')
    return value


def native_process_identity(record):
    return {key: record[key] for key in ('pid', 'start', 'mnt', 'pidns', 'userns')} | {
        'exe_device': record['exe'].st_dev, 'exe_inode': record['exe'].st_ino}


def native_state_hidden(peer_pid, directory):
    native_backend_readonly(peer_pid)
    paths = {Path(directory)}
    host_data = os.environ.get('KANDEV_HOST_DATA_DIR')
    if host_data:
        paths.add(Path(host_data) / 'test-workers')
    for path in paths:
        outer = path.stat()
        inside = Path('/proc') / str(peer_pid) / 'root' / path.relative_to('/')
        try:
            inner = inside.stat()
        except FileNotFoundError:
            continue
        require((inner.st_dev, inner.st_ino) != (outer.st_dev, outer.st_ino),
                'native guard exposes worker control state')


def native_backend_readonly(peer_pid):
    info = os.statvfs('/proc/' + str(peer_pid) + '/root/app/apps/backend/bin/kandev')
    require(info.f_flag & os.ST_RDONLY, 'native guard exposes a writable backend')


def native_backend_custody(record, path='/app/apps/backend/bin/kandev'):
    """Hash the running inode once per fingerprint; a changed fingerprint is
    still compared against the immutable operator receipt on every use."""
    with NATIVE_BINARY_LOCK:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid in (0, os.getuid())
                    and not info.st_mode & 0o022 and info.st_nlink == 1
                    and info.st_size <= 512 * 1024 * 1024
                    and (info.st_dev, info.st_ino) == (record['exe'].st_dev, record['exe'].st_ino),
                    'native backend custody differs')
            def fingerprint(value):
                return [value.st_dev, value.st_ino, value.st_uid, value.st_mode,
                        value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns]
            pinned = fingerprint(info)
            key = tuple(pinned)
            digest = NATIVE_BINARY_CACHE.get(key)
            if digest is None:
                hasher, total = hashlib.sha256(), 0
                while True:
                    block = stream.read(1024 * 1024)
                    if not block:
                        break
                    total += len(block)
                    require(total <= 512 * 1024 * 1024, 'native backend exceeds custody limit')
                    hasher.update(block)
                require(total == info.st_size, 'native backend size changed')
                digest = hasher.hexdigest()
            require(fingerprint(os.fstat(stream.fileno())) == pinned
                    and fingerprint(os.stat(path, follow_symlinks=False)) == pinned,
                    'native backend changed during custody verification')
            if len(NATIVE_BINARY_CACHE) >= 16:
                NATIVE_BINARY_CACHE.clear()
            NATIVE_BINARY_CACHE[key] = digest
            return {'sha256': digest, 'fingerprint': pinned}


def native_executable(record, path, allow_service_owner=False):
    info = Path(path).stat()
    require(info.st_uid in ((0, os.getuid()) if allow_service_owner else (0,)) and not info.st_mode & 0o022
            and (record['exe'].st_dev, record['exe'].st_ino) == (info.st_dev, info.st_ino),
            'native launcher executable is not trusted')


def native_binding_snapshot(database, root, anchor_pid, broker_pid=None, policy_path=POLICY):
    """Read-only structural evidence; not a caller operation or an acceptance."""
    broker = process(os.getpid() if broker_pid is None else broker_pid)
    chain = ancestry(anchor_pid)
    anchor = chain.get(anchor_pid)
    require(anchor is not None, 'native outer launcher is unavailable')
    native_executable(anchor, '/usr/bin/bwrap')
    require(all(anchor[k] == broker[k] for k in ('mnt', 'pidns', 'userns')),
            'native launcher is not in the outer namespaces')
    controller = chain.get(anchor['ppid'])
    require(controller is not None, 'native controller is unavailable')
    native_executable(controller, '/usr/local/bin/agentctl')
    backend = chain.get(controller['ppid'])
    require(backend is not None and b'__backend' in backend['argv'][:3],
            'native controller is not backend owned')
    native_executable(backend, '/app/apps/backend/bin/kandev', allow_service_owner=True)
    require(all(controller[k] == broker[k] == backend[k] for k in ('mnt', 'pidns', 'userns')),
            'native controller namespace differs')
    with open('/proc/' + str(anchor_pid) + '/environ', 'rb') as stream:
        ids = native_launch_ids(stream.read(1024 * 1024 + 1))
    owner = metadata(database, root, ids, chain, native={
        'execution_id': ids['execution_id'], 'controller_pid': controller['pid']})
    require(owner['execution_id'] == ids['execution_id'] and 'execution_workspace_path' in owner,
            'native execution has no exact upstream workspace proof')
    workspace_identity = execution_workspace_identity(owner['execution_workspace_path'], root)
    cwd_identity = os.stat('/proc/' + str(anchor_pid) + '/cwd')
    require(anchor['cwd'] == owner['execution_workspace_path']
            and (cwd_identity.st_dev, cwd_identity.st_ino) == workspace_identity,
            'native launch workspace differs')
    root_identity = execution_workspace_identity(str(root), root)
    return {'version': 2, 'boot_id': native_boot_id(), 'owner': owner, 'root': str(root),
            'root_identity': list(root_identity), 'workspace_identity': list(workspace_identity),
            'anchor': native_process_identity(anchor), 'controller': native_process_identity(controller),
            'backend': native_process_identity(backend) | {'custody': native_backend_custody(backend)},
            'broker': native_process_identity(broker),
            'control_sha256': native_file_hash(__file__),
            'transport_sha256': native_file_hash(Path(__file__).with_name('kandev-agent-docker-operations.py')),
            'client_sha256': native_file_hash(Path(__file__).with_name('kandev-agent-docker-client')),
            'selected_policy_sha256': native_file_hash(SELECTED_POLICY),
            'policy_sha256': native_file_hash(policy_path)}


class AcceptedNativeLaunches:
    """A finite explicit operator grant; native callers cannot create or renew it."""
    def __init__(self, database, directory, control_hash):
        self.database, self.directory, self.control_hash = database, Path(directory), control_hash
        self.entries = {}
        self.lock = threading.RLock()

    def receipt(self, root):
        directory = self.directory / 'native-bindings'
        require(directory.resolve(strict=True) == directory, 'native acceptance directory is not canonical')
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            require(info.st_uid == 0 and not info.st_mode & 0o022, 'native acceptance directory is not protected')
            name = hashlib.sha256(os.fsencode(str(root))).hexdigest() + '.v6.json'
            record_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(record_fd, 'rb') as stream:
                info = os.fstat(stream.fileno())
                require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
                        and info.st_nlink == 1 and info.st_size <= MAX_HEADER,
                        'native acceptance record is not protected')
                raw = stream.read(MAX_HEADER + 1)
        finally:
            os.close(fd)
        require(len(raw) <= MAX_HEADER, 'native acceptance exceeds limit')
        record = decode(raw)
        require(isinstance(record, dict) and set(record) == {
            'version', 'acceptance_id', 'accepted', 'accepted_at', 'expires_at', 'binding'},
            'native acceptance schema differs')
        require(record['version'] == 6 and type(record['accepted']) is bool
                and isinstance(record['acceptance_id'], str) and ID.fullmatch(record['acceptance_id'])
                and type(record['accepted_at']) in (int, float) and type(record['expires_at']) in (int, float)
                and 0 < record['expires_at'] - record['accepted_at'] <= 86400,
                'native acceptance is invalid or expired')
        return record

    def revoked(self, record):
        return self.directory / 'native-binding-revocations' / (record['acceptance_id'] + '.json')

    def revoke_owned(self, root, peer_pid, original_peer_fd=None):
        """Only the accepted process's actual descendants can revoke its grant."""
        with self.lock:
            require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                    'native socket peer exited before revocation')
            records = [entry['receipt'] for entry in self.entries.values()]
            try:
                records.append(self.receipt(root))
            except (WorkerError, OSError, ValueError):
                pass
            chain = ancestry(peer_pid)
            for record in records:
                binding = record.get('binding', {})
                if not isinstance(binding, dict):
                    continue
                expected = binding.get('anchor', {})
                anchor = chain.get(expected.get('pid'))
                if (binding.get('root') == str(root) and anchor is not None
                        and native_process_identity(anchor) == expected):
                    require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                            'native socket peer exited before revocation')
                    atomic_json(self.revoked(record), {'version': 2, 'revoked': True})

    def bind(self, root, peer_pid, original_peer_fd=None):
        with self.lock:
            require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                    'native socket peer exited')
            try:
                record = self.receipt(root)
            except (WorkerError, OSError, ValueError):
                self.revoke_owned(root, peer_pid, original_peer_fd)
                raise WorkerError('native acceptance is unavailable') from None
            require(not self.revoked(record).exists(), 'native acceptance was revoked')
            require(isinstance(record['binding'], dict), 'native acceptance binding is invalid')
            anchor_expected = record['binding'].get('anchor', {})
            chain = ancestry(peer_pid)
            anchor = chain.get(anchor_expected.get('pid'))
            # Foreign callers cannot invalidate another native process's receipt.
            require(anchor is not None and native_process_identity(anchor) == anchor_expected,
                    'native caller is not the accepted process descendant')
            peer = chain.get(peer_pid)
            require(peer is not None and peer['mnt'] != anchor['mnt'] and peer['userns'] != anchor['userns'],
                    'native caller has no guarded namespace boundary')
            native_state_hidden(peer_pid, self.directory)
            fd = os.pidfd_open(anchor['pid'])
            try:
                try:
                    require(record['accepted'] is True and record['accepted_at'] <= time.time() < record['expires_at'],
                            'native acceptance expired')
                    snapshot = native_binding_snapshot(self.database, root, anchor['pid'])
                    require(snapshot['control_sha256'] == self.control_hash
                            and snapshot == record['binding'], 'native acceptance no longer matches')
                    require(not select.select([fd], [], [], 0)[0]
                            and process(anchor['pid'])['start'] == anchor['start'], 'native launcher changed')
                    require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                            'native socket peer exited during admission')
                except (WorkerError, OSError, ValueError, sqlite3.Error):
                    require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                            'native socket peer exited before revocation')
                    atomic_json(self.revoked(record), {'version': 2, 'revoked': True})
                    raise WorkerError('native acceptance was revoked') from None
                lease_id = record['acceptance_id']
                old = self.entries.get(lease_id)
                if old is not None:
                    if old['receipt'] != record:
                        self.revoke_owned(root, peer_pid, original_peer_fd)
                        raise WorkerError('native acceptance changed after binding')
                    return lease_id
                require(len(self.entries) < MAX_LEASES, 'native binding inventory exceeds limit')
                self.entries[lease_id] = {'receipt': record, 'owner': snapshot['owner'], 'pidfd': fd}
                fd = None
                return lease_id
            finally:
                if fd is not None:
                    os.close(fd)

    def verify(self, lease_id, root, peer_pid, original_peer_fd=None):
        with self.lock:
            require(lease_id in self.entries, 'native binding is unavailable')
            lease = self.entries[lease_id]
            require(not select.select([lease['pidfd']], [], [], 0)[0], 'native launcher exited')
            require(self.bind(root, peer_pid, original_peer_fd) == lease_id, 'native acceptance changed')
            return lease


class ExistingNativeService:
    """Use the original supervisor, runner and ledger without restarting it."""
    def __init__(self, original, database, control_hash, *, protocol_generation):
        require(type(protocol_generation) is int and protocol_generation == 6, 'native protocol generation differs')
        self.original, self.control_hash = original, control_hash
        self.directory, self.policy_path = original.directory, original.policy_path
        self.launches = AcceptedNativeLaunches(database, self.directory, control_hash)

    @property
    def recovered(self):
        return self.original.recovered

    def runner(self):
        return self.original.runner()

    def run_worker(self, runner, owner, root, cwd, command, valid, images, selection):
        # Execute the reviewed extension on the original supervisor's runner
        # object; reservation, locks, ledger, Docker and cleanup remain original.
        return Runner.run(runner, owner, root, cwd, command, valid, images,
                          lambda *args: Runner.prepare(runner, *args), selection=selection)

    def reject(self, root, peer_pid, original_peer_fd):
        self.launches.revoke_owned(root, peer_pid, original_peer_fd)

    def handle(self, root, cwd, args, peer_pid, original_peer_fd):
        require(original_peer_fd is not None, 'native socket peer identity is unavailable')
        require(not select.select([original_peer_fd], [], [], 0)[0], 'native socket peer exited')
        if args in (['--help'], ['help']):
            return worker_help()
        require(args and args[0] in ('probe', 'capabilities', 'preflight', 'manifest', 'run', 'status', 'receive'), 'invalid native worker operation')
        lease_id = self.launches.bind(root, peer_pid, original_peer_fd)
        return Service.handle(self, {'test_worker_lease': lease_id}, root, cwd, args, peer_pid, original_peer_fd)


def execution_workspace_identity(path, root):
    require(isinstance(path, str) and '\0' not in path and len(os.fsencode(path)) <= 4096,
            'worker execution workspace is invalid')
    try:
        resolved = Path(path).resolve(strict=True)
        require(str(resolved) == path and (resolved == root or root in resolved.parents),
                'worker execution workspace is not canonical and task owned')
        info = resolved.stat(follow_symlinks=False)
        require(stat.S_ISDIR(info.st_mode), 'worker execution workspace is not a directory')
        return info.st_dev, info.st_ino
    except (OSError, RuntimeError):
        raise WorkerError('worker execution workspace is unavailable') from None


class RegisteredLaunches:
    """Use an existing trusted registration; never mint or renew authority."""
    def __init__(self, original, control_hash):
        self.original, self.control_hash = original, control_hash

    def check_peer(self, peer_fd):
        require(peer_fd is not None and not select.select([peer_fd], [], [], 0)[0],
                'native socket peer exited')
        require(native_file_hash(__file__) == self.control_hash, 'registered worker control changed')

    def matching(self, root, peer_pid):
        chain = ancestry(peer_pid)
        with self.original.lock:
            eligible = []
            for identifier, lease in self.original.entries.items():
                if lease.get('root') != str(root):
                    continue
                anchor = chain.get(lease.get('guard_pid'))
                if anchor is not None and anchor['start'] == lease.get('guard_start'):
                    eligible.append(identifier)
            require(len(eligible) == 1, 'registered worker caller is not uniquely bound')
            peer, anchor = chain[peer_pid], chain[self.original.entries[eligible[0]]['guard_pid']]
            require(peer['mnt'] != anchor['mnt'] and peer['userns'] != anchor['userns'],
                    'registered worker caller has no guarded namespace boundary')
            return eligible[0]

    def bind(self, root, peer_pid, peer_fd):
        self.check_peer(peer_fd)
        identifier = self.matching(root, peer_pid)
        self.verify(identifier, root, peer_pid, peer_fd)
        return identifier

    def verify(self, identifier, root, peer_pid, peer_fd=None):
        self.check_peer(peer_fd)
        # Preserve the original registrar's pidfd, root inode, task/session/
        # incarnation/environment/workspace and live metadata checks verbatim.
        with self.original.lock:
            require(self.matching(root, peer_pid) == identifier, 'registered worker registration changed')
            result = self.original.verify(identifier, root, peer_pid)
        self.check_peer(peer_fd)
        return result


class ExistingRegisteredService(ExistingNativeService):
    def __init__(self, original, database, control_hash, *, protocol_generation):
        require(type(protocol_generation) is int and protocol_generation == 6, 'native protocol generation differs')
        self.original, self.control_hash = original, control_hash
        self.directory, self.policy_path = original.directory, original.policy_path
        self.launches = RegisteredLaunches(original.launches, control_hash)

    def reject(self, root, peer_pid, original_peer_fd):
        # Refusing this extension cannot revoke another registrar's grant.
        pass

    def handle(self, root, cwd, args, peer_pid, original_peer_fd):
        self.launches.check_peer(original_peer_fd)
        if args in (['--help'], ['help']):
            return worker_help()
        require(args and args[0] in ('probe', 'capabilities', 'preflight', 'manifest', 'run', 'status', 'receive'), 'invalid native worker operation')
        identifier = self.launches.bind(root, peer_pid, original_peer_fd)
        return Service.handle(self, {'test_worker_lease': identifier}, root, cwd, args, peer_pid, original_peer_fd)


class Launches:
    """A trusted pre-sandbox event witnesses each launch and pins its process."""
    def __init__(self, database):
        self.database = database
        self.epoch = uuid.uuid4().hex
        self.entries = {}
        self.lock = threading.RLock()

    def collect(self):
        with self.lock:
            for key, lease in list(self.entries.items()):
                if select.select([lease['pidfd']], [], [], 0)[0]:
                    os.close(lease['pidfd'])
                    del self.entries[key]

    def register(self, request, peer):
        require(isinstance(request, dict) and set(request) <= {'root', 'task_id', 'session_id', 'workspace_id', 'guard_pid'},
                'invalid worker registration')
        pid, uid, _ = peer
        require(uid == os.getuid(), 'worker launcher identity rejected')
        require(hasattr(os, 'pidfd_open'), 'worker launch needs pidfd support')
        peer_fd, fd = os.pidfd_open(pid), None
        try:
            child, server = process(pid), process(os.getpid())
            require(all(child[key] == server[key] for key in ('mnt', 'pidns', 'userns')),
                    'worker registration requires the trusted outer launcher')
            python = Path('/usr/bin/python3').stat()
            helper = Path(__file__).stat()
            require((child['exe'].st_dev, child['exe'].st_ino) == (python.st_dev, python.st_ino)
                    and os.fsencode(__file__) in child['argv'][:3]
                    and helper.st_uid == 0 and not helper.st_mode & 0o022,
                    'worker registration helper is not trusted')
            guard_pid = request.get('guard_pid', child['ppid'])
            require(type(guard_pid) is int and guard_pid > 0 and guard_pid in ancestry(pid),
                    'worker guard is not an actual launcher ancestor')
            fd = os.pidfd_open(guard_pid)
            anchor = process(guard_pid)
            require(all(anchor[key] == server[key] for key in ('mnt', 'pidns', 'userns')),
                    'worker guard namespace is not trusted')
            require(os.fsencode(GUARD) in anchor['argv'][:3], 'worker registration requires the installed guard')
            trusted, shell = Path(GUARD).stat(), Path('/usr/bin/bash').stat()
            script_fd = os.stat('/proc/' + str(anchor['pid']) + '/fd/255')
            require(trusted.st_uid == 0 and not trusted.st_mode & 0o022
                    and (script_fd.st_dev, script_fd.st_ino) == (trusted.st_dev, trusted.st_ino)
                    and (anchor['exe'].st_dev, anchor['exe'].st_ino) == (shell.st_dev, shell.st_ino),
                    'worker guard executable is not trusted')
            root = Path(request.get('root', '')).resolve(strict=True)
            root_info = root.stat()
            root_identity = (root_info.st_dev, root_info.st_ino)
            cwd = Path(anchor['cwd']).resolve(strict=True)
            require(cwd == root or root in cwd.parents, 'worker launch escapes task root')
            chain = ancestry(anchor['pid'])
            owner = metadata(self.database, root, request, chain, registering=True)
            workspace_identity = None
            if 'execution_workspace_path' in owner:
                workspace_identity = execution_workspace_identity(owner['execution_workspace_path'], root)
                kernel_cwd = os.stat('/proc/' + str(anchor['pid']) + '/cwd')
                require(str(cwd) == owner['execution_workspace_path']
                        and (kernel_cwd.st_dev, kernel_cwd.st_ino) == workspace_identity,
                        'worker execution workspace differs from the trusted launcher')
            require(process(anchor['pid'])['start'] == anchor['start'] and not select.select([fd], [], [], 0)[0],
                    'worker launcher changed during admission')
            require(process(pid)['start'] == child['start'] and not select.select([peer_fd], [], [], 0)[0],
                    'worker registration process changed')
            require(ancestry(pid).get(guard_pid, {}).get('start') == anchor['start'],
                    'worker launcher lineage changed')
            current_root = root.stat()
            require((current_root.st_dev, current_root.st_ino) == root_identity,
                    'worker task root changed during admission')
            lease_id = str(uuid.uuid4())
            lease = {'id': lease_id, 'epoch': self.epoch, 'owner': owner,
                     'root': str(root), 'root_identity': root_identity,
                     'workspace_identity': workspace_identity,
                     'guard_pid': anchor['pid'], 'guard_start': anchor['start'], 'pidfd': fd}
            with self.lock:
                self.collect()
                require(len(self.entries) < MAX_LEASES, 'worker launch registry is full')
                self.entries[lease_id] = lease
            fd = None  # Registry owns this pidfd until revocation/collection.
            return lease_id
        finally:
            os.close(peer_fd)
            if fd is not None:
                os.close(fd)

    def verify(self, lease_id, root, peer_pid):
        with self.lock:
            lease = self.entries.get(lease_id)
            require(lease is not None and lease['epoch'] == self.epoch, 'worker launch lease is unavailable')
            require(lease['root'] == str(root), 'worker lease belongs to another task')
            require(not select.select([lease['pidfd']], [], [], 0)[0], 'worker launch was revoked')
            chain = ancestry(peer_pid)
            anchor = chain.get(lease['guard_pid'])
            require(anchor is not None and anchor['start'] == lease['guard_start'],
                    'worker lease does not belong to this process launch')
            current = metadata(self.database, root, lease['owner'], chain)
            require(current == lease['owner'], 'worker launch incarnation changed')
            if 'execution_workspace_path' in current:
                require(execution_workspace_identity(current['execution_workspace_path'], Path(root))
                        == lease['workspace_identity'], 'worker execution workspace changed')
            info = Path(root).stat()
            require((info.st_dev, info.st_ino) == lease['root_identity'], 'worker source root changed')
            return lease


def seal_source(root, destination):
    """Hash copied bytes, reject foreign links, then detect concurrent changes."""
    root = Path(root)
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    root_info = os.fstat(root_fd)
    inventory, count, total = {}, 0, 0
    def entries():
        for directory, dirs, files, descriptor in os.fwalk('.', follow_symlinks=False, dir_fd=root_fd):
            dirs.sort()
            files.sort()
            for name in sorted(dirs + files):
                relative = (Path(directory) / name).as_posix()
                require(len(os.fsencode(relative)) <= 4096 and len(Path(relative).parts) <= 64,
                        'worker source path exceeds limit')
                info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                yield relative, name, descriptor, info
    def identity(info):
        return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
                info.st_mtime_ns, info.st_ctime_ns, info.st_nlink)
    class BoundedWriter:
        def __init__(self, stream):
            self.stream, self.size, self.digest = stream, 0, hashlib.sha256()
        def tell(self):
            return self.size
        def write(self, data):
            require(self.size + len(data) <= MAX_ARCHIVE, 'worker archive byte limit exceeded')
            written = self.stream.write(data)
            require(written == len(data), 'worker archive write was incomplete')
            self.size += written
            self.digest.update(data)
            return written
    created = False
    try:
        output = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        created = True
        with os.fdopen(output, 'wb') as stream:
            writer = BoundedWriter(stream)
            with tarfile.open(fileobj=writer, mode='w', format=tarfile.PAX_FORMAT) as archive:
                for relative, name, parent, info in entries():
                    count += 1
                    require(count <= MAX_FILES, 'worker source file limit exceeded')
                    inventory[relative] = identity(info)
                    record = tarfile.TarInfo(relative)
                    record.mode = stat.S_IMODE(info.st_mode) & 0o777
                    record.uid = record.gid = 1000
                    if stat.S_ISDIR(info.st_mode):
                        record.type = tarfile.DIRTYPE
                        archive.addfile(record)
                    elif stat.S_ISREG(info.st_mode):
                        require(info.st_nlink == 1, 'worker source contains a hard link')
                        total += info.st_size
                        require(total <= MAX_SOURCE, 'worker source byte limit exceeded')
                        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
                        with os.fdopen(fd, 'rb') as stream:
                            require(identity(os.fstat(stream.fileno())) == identity(info), 'worker source changed')
                            record.size = info.st_size
                            archive.addfile(record, stream)
                            require(identity(os.fstat(stream.fileno())) == identity(info), 'worker source changed')
                    elif stat.S_ISLNK(info.st_mode):
                        link = os.readlink(name, dir_fd=parent)
                        require(not os.path.isabs(link), 'worker source requires relative symlinks')
                        target = os.path.normpath(str(Path(relative).parent / link))
                        require(target != '..' and not target.startswith('../'), 'worker source symlink escapes its task')
                        record.type, record.linkname = tarfile.SYMTYPE, link
                        archive.addfile(record)
                    else:
                        raise WorkerError('worker source contains a special file')
        require({relative: identity(info) for relative, _, _, info in entries()} == inventory,
                'worker candidate changed while sealing')
        current = root.stat(follow_symlinks=False)
        require((current.st_dev, current.st_ino) == (root_info.st_dev, root_info.st_ino),
                'worker source root changed while sealing')
        return {'bytes': writer.size, 'sha256': writer.digest.hexdigest(),
                'files': count, 'source_bytes': total,
                'identity_sha256': hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()}
    except BaseException:
        if created:
            Path(destination).unlink(missing_ok=True)
        raise
    finally:
        os.close(root_fd)


def source_identity(root):
    """Recheck candidate metadata without modifying or recopying its bytes."""
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    inventory, total = {}, 0
    try:
        for directory, dirs, files, parent in os.fwalk('.', follow_symlinks=False, dir_fd=fd):
            for name in sorted(dirs + files):
                relative = (Path(directory) / name).as_posix()
                require(len(os.fsencode(relative)) <= 4096 and len(Path(relative).parts) <= 64,
                        'worker candidate path exceeds limit')
                info = os.stat(name, dir_fd=parent, follow_symlinks=False)
                inventory[relative] = (info.st_dev, info.st_ino, info.st_mode, info.st_size,
                                       info.st_mtime_ns, info.st_ctime_ns, info.st_nlink)
                total += info.st_size if stat.S_ISREG(info.st_mode) else 0
                require(len(inventory) <= MAX_FILES and total <= MAX_SOURCE,
                        'worker candidate exceeds source limits')
        return hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
    finally:
        os.close(fd)


MAX_SELECTION_MANIFEST = 16 * 1024 * 1024


def selection_path(value):
    require(isinstance(value, str) and value and len(os.fsencode(value)) <= 4096
            and not value.startswith('/') and '\\' not in value
            and not any(ord(c) < 32 for c in value), 'invalid selected source path')
    parts = value.split('/')
    require(len(parts) <= 64 and all(p and p not in ('.', '..') for p in parts),
            'invalid selected source path')
    return parts


def selection_stat(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns, info.st_nlink)


def selection_open(root_fd, relative):
    parts = selection_path(relative)
    parent = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        return os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    except OSError:
        raise WorkerError('selected source is unavailable') from None
    finally:
        os.close(parent)


def selection_hash(fd, size):
    before = os.fstat(fd)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size,
            'selected source file differs')
    digest, count = hashlib.sha256(), 0
    while True:
        data = os.read(fd, min(65536, size - count + 1))
        if not data:
            break
        count += len(data)
        require(count <= size, 'selected source grew while reading')
        digest.update(data)
    require(count == size and selection_stat(os.fstat(fd)) == selection_stat(before),
            'selected source changed while reading')
    return digest.hexdigest(), selection_stat(before)


def source_metadata_identity(root):
    """Bounded whole-task METADATA equality, not a content/coverage claim."""
    inventory, path_bytes = {}, 0
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        root_before = selection_stat(os.fstat(root_fd)); inventory[''] = root_before
        pending = ['']
        while pending:
            relative = pending.pop()
            fd = os.dup(root_fd) if not relative else selection_open(root_fd, relative)
            try:
                before = selection_stat(os.fstat(fd))
                require(stat.S_ISDIR(os.fstat(fd).st_mode), 'candidate metadata directory differs')
                require(before == inventory[relative], 'candidate metadata directory changed before census')
                with os.scandir(fd) as entries:
                    for entry in entries:
                        path = relative + '/' + entry.name if relative else entry.name
                        selection_path(path)
                        path_bytes += len(os.fsencode(path))
                        require(len(inventory) < MAX_FILES and path_bytes <= MAX_SELECTION_MANIFEST,
                                'candidate metadata inventory exceeds limit')
                        info = entry.stat(follow_symlinks=False)
                        inventory[path] = selection_stat(info)
                        if stat.S_ISDIR(info.st_mode): pending.append(path)
                require(selection_stat(os.fstat(fd)) == before, 'candidate directory changed during census')
            finally: os.close(fd)
        require(selection_stat(os.fstat(root_fd)) == root_before
                and selection_stat(Path(root).stat(follow_symlinks=False)) == root_before,
                'candidate root changed during metadata census')
        return hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
    finally: os.close(root_fd)


def selection_parents(files, directories=()):
    parents, path_bytes = set(), 0
    def add(path):
        nonlocal path_bytes
        if path in parents:
            return
        encoded = len(os.fsencode(path))
        require(len(parents) + len(files) < MAX_FILES
                and path_bytes + encoded <= MAX_SELECTION_MANIFEST, 'selected archive member limit exceeded')
        parents.add(path); path_bytes += encoded
    for entry in [*files, *directories]:
        parts = selection_path(entry['path'])
        for i in range(1, len(parts)): add('/'.join(parts[:i]))
    for entry in directories: add(entry['path'])
    require(not parents.intersection(entry['path'] for entry in files), 'selected file is also a directory')
    require(len(parents) + len(files) <= MAX_FILES, 'selected archive member limit exceeded')
    return parents


def _build_source_manifest_v1(root, cwd, owner, argv, includes, provenance):
    require(isinstance(includes, list) and 1 <= len(includes) <= 256,
            'selected source includes exceed limit')
    require(isinstance(argv, list) and argv and all(isinstance(v, str) and '\0' not in v for v in argv)
            and len(json.dumps(argv).encode()) <= MAX_COMMAND, 'invalid selection command')
    files, directories, seen, total, path_bytes = [], [], set(), 0, 0
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        root_before = selection_stat(os.fstat(root_fd))
        def visit(relative):
            nonlocal total, path_bytes
            require(relative not in seen, 'selected source overlaps or repeats')
            seen.add(relative); path_bytes += len(os.fsencode(relative))
            require(len(seen) <= MAX_FILES and path_bytes <= MAX_SELECTION_MANIFEST, 'selected source inventory exceeds limit')
            fd = selection_open(root_fd, relative)
            try:
                info = os.fstat(fd)
                if stat.S_ISDIR(info.st_mode):
                    with os.scandir(fd) as entries:
                        for entry in entries:
                            child = relative + '/' + entry.name
                            selection_path(child)
                            visit(child)
                    require(selection_stat(os.fstat(fd)) == selection_stat(info), 'selected directory changed')
                    directories.append({'path': relative, 'identity': list(selection_stat(info))})
                    return
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                        'selected source must contain only regular files and directories')
                total += info.st_size
                require(len(files) < MAX_FILES and total <= MAX_SOURCE, 'selected source exceeds copy limit')
                digest, _ = selection_hash(fd, info.st_size)
                files.append({'path': relative, 'bytes': info.st_size, 'sha256': digest})
            finally:
                os.close(fd)
        for include in includes:
            selection_path(include)
            visit(include)
        require(files and selection_stat(os.fstat(root_fd)) == root_before
                and selection_stat(Path(root).stat(follow_symlinks=False)) == root_before,
                'selected source root changed')
        files.sort(key=lambda value: value['path'])
        parents = selection_parents(files, directories)
        relative_cwd = os.path.relpath(cwd, root)
        relative_cwd = '' if relative_cwd == '.' else relative_cwd
        require(not relative_cwd or relative_cwd in parents, 'selected input does not cover the working directory')
        document = {'version': 1, 'owner': dict(owner), 'root': str(root), 'cwd': relative_cwd,
                    'argv_sha256': hashlib.sha256(json.dumps(argv).encode()).hexdigest(),
                    **provenance, 'files': files, 'directories': sorted(directories, key=lambda value: value['path'])}
        require(len(json.dumps(document).encode()) <= MAX_SELECTION_MANIFEST, 'selection manifest exceeds limit')
        return document
    finally:
        os.close(root_fd)


def _load_source_manifest_v1(root, relative, cwd, owner, argv, provenance):
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = selection_open(root_fd, relative)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and info.st_size <= MAX_SELECTION_MANIFEST, 'invalid selection control')
            raw = stream.read(MAX_SELECTION_MANIFEST + 1)
            require(len(raw) <= MAX_SELECTION_MANIFEST
                    and selection_stat(os.fstat(stream.fileno())) == selection_stat(info),
                    'selection control changed')
        document = decode(raw)
        require(isinstance(document, dict) and set(document) == {
            'version', 'owner', 'root', 'cwd', 'argv_sha256', 'control_sha256', 'policy_sha256', 'files', 'directories'},
            'selection manifest schema differs')
        require(type(document['version']) is int and document['version'] == 1
                and isinstance(document['owner'], dict)
                and json.dumps(document['owner'], sort_keys=True) == json.dumps(owner, sort_keys=True)
                and document['root'] == str(root)
                and document['cwd'] == ('' if cwd == root else str(cwd.relative_to(root)))
                and document['argv_sha256'] == hashlib.sha256(json.dumps(argv).encode()).hexdigest()
                and all(document[key] == value for key, value in provenance.items()),
                'selection manifest binding differs')
        files, seen, total = document['files'], set(), 0
        require(isinstance(files, list) and 1 <= len(files) <= MAX_FILES, 'invalid selected file count')
        for entry in files:
            require(isinstance(entry, dict) and set(entry) == {'path', 'bytes', 'sha256'},
                    'selected file schema differs')
            selection_path(entry['path'])
            require(entry['path'] not in seen and entry['path'] != relative,
                    'selected source repeats or includes its control')
            seen.add(entry['path'])
            require(type(entry['bytes']) is int and entry['bytes'] >= 0
                    and isinstance(entry['sha256'], str) and re.fullmatch('[0-9a-f]{64}', entry['sha256']),
                    'selected file proof differs')
            total += entry['bytes']
            require(total <= MAX_SOURCE, 'selected source exceeds copy limit')
        directories = document['directories']
        require(isinstance(directories, list) and len(directories) + len(files) <= MAX_FILES,
                'invalid selected directory count')
        dir_seen = set()
        for entry in directories:
            require(isinstance(entry, dict) and set(entry) == {'path', 'identity'}, 'selected directory schema differs')
            selection_path(entry['path'])
            require(entry['path'] not in dir_seen and isinstance(entry['identity'], list)
                    and len(entry['identity']) == 7 and all(type(value) is int for value in entry['identity'])
                    and not (relative == entry['path'] or relative.startswith(entry['path'] + '/')),
                    'selected directory identity or control scope differs')
            dir_seen.add(entry['path'])
            directory_fd = selection_open(root_fd, entry['path'])
            try:
                require(stat.S_ISDIR(os.fstat(directory_fd).st_mode)
                        and selection_stat(os.fstat(directory_fd)) == tuple(entry['identity']),
                        'selected directory membership changed')
            finally: os.close(directory_fd)
        parents = selection_parents(files, directories)
        require(not document['cwd'] or document['cwd'] in parents, 'selection working directory is not covered')
        return {'document': document, 'path': relative, 'identity': selection_stat(info),
                'sha256': hashlib.sha256(raw).hexdigest()}
    finally:
        os.close(root_fd)


def _seal_selected_source_v1(root, destination, selection, metadata=None, full_identity=selection_stat, combined_bytes=None):
    metadata = source_metadata_identity if metadata is None else metadata
    root = Path(root)
    before = metadata(root)
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    created = False
    count, total = 0, 0
    class Writer:
        def __init__(self, stream):
            self.stream, self.size, self.digest = stream, 0, hashlib.sha256()
        def tell(self):
            return self.size
        def write(self, data):
            require(self.size + len(data) <= MAX_ARCHIVE, 'selected archive exceeds limit')
            if combined_bytes is not None:
                require(combined_bytes + self.size + len(data) <= MAX_SOURCE,
                        'selected combined input exceeds 1 GiB')
            written = self.stream.write(data)
            require(written == len(data), 'selected archive write failed')
            self.size += len(data); self.digest.update(data)
            return written
    try:
        control = selection_open(root_fd, selection['path'])
        try:
            require(full_identity(os.fstat(control)) == selection['identity'], 'selection control changed before copy')
        finally:
            os.close(control)
        files = selection['document']['files']
        directories = {entry['path']: tuple(entry['identity']) for entry in selection['document']['directories']}
        ancestor_identities = {entry['path']: tuple(entry['identity']) for entry in selection['document'].get('ancestors', [])}
        parents = selection_parents(files, selection['document']['directories'])
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        created = True
        with os.fdopen(fd, 'wb') as output:
            writer = Writer(output)
            with tarfile.open(fileobj=writer, mode='w', format=tarfile.PAX_FORMAT) as archive:
                for path in sorted(parents, key=lambda value: (value.count('/'), value)):
                    parent_fd = selection_open(root_fd, path)
                    try:
                        info = os.fstat(parent_fd)
                        require(stat.S_ISDIR(info.st_mode), 'selected parent is not a directory')
                        require(path not in ancestor_identities or selected_anchor(info) == ancestor_identities[path],
                                'selected ancestor changed before copy')
                        require(path not in directories or full_identity(info) == directories[path], 'selected directory changed before copy')
                        record = tarfile.TarInfo(path); record.type = tarfile.DIRTYPE
                        record.mode = stat.S_IMODE(info.st_mode) & 0o777; record.uid = record.gid = 1000
                        archive.addfile(record); count += 1
                    finally:
                        os.close(parent_fd)
                for entry in files:
                    source_fd = selection_open(root_fd, entry['path'])
                    with os.fdopen(source_fd, 'rb') as source:
                        info = os.fstat(source.fileno())
                        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                                and info.st_size == entry['bytes'], 'selected source file differs')
                        require('identity' not in entry or full_identity(info) == tuple(entry['identity']),
                                'selected source identity changed before copy')
                        class Reader:
                            def __init__(self): self.digest = hashlib.sha256()
                            def read(self, size):
                                data = source.read(size); self.digest.update(data); return data
                        reader = Reader()
                        record = tarfile.TarInfo(entry['path']); record.size = info.st_size
                        record.mode = stat.S_IMODE(info.st_mode) & 0o777; record.uid = record.gid = 1000
                        archive.addfile(record, reader)
                        require(reader.digest.hexdigest() == entry['sha256']
                                and full_identity(os.fstat(source.fileno())) == full_identity(info),
                                'selected source changed or digest differs')
                        count += 1; total += info.st_size
        require(metadata(root) == before, 'whole candidate metadata changed during selected copy')
        return {'bytes': writer.size, 'sha256': writer.digest.hexdigest(), 'files': count, 'source_bytes': total,
                'identity_sha256': before, 'whole_task_metadata_sha256': before,
                'source_scope': 'selected-files-v1', 'selection_manifest_sha256': selection['sha256'],
                'assurance': 'selected byte hashes plus whole-task metadata equality; owner coverage qualification required'}
    except BaseException:
        if created: Path(destination).unlink(missing_ok=True)
        raise
    finally:
        os.close(root_fd)


SELECTED_SCOPE = 'selected-closure-v2'
SELECTED_ACCOUNTING = 'selected-content+serialized-pax+control-v1'
SELECTED_POLICY = '/data/test-workers/activation/selected-source-v6.json'


def load_selected_policy(path=SELECTED_POLICY, base_policy=POLICY, control_hash=None):
    digest = native_file_hash(path)
    raw = read_record(path, MAX_HEADER)
    require(isinstance(raw, dict) and set(raw) == {
        'version', 'enabled', 'metadata_scope', 'base_policy_sha256', 'control_sha256', 'input_accounting'}
        and type(raw['version']) is int and raw['version'] == 1 and raw['enabled'] is True
        and raw['metadata_scope'] == SELECTED_SCOPE
        and raw['input_accounting'] == SELECTED_ACCOUNTING
        and raw['base_policy_sha256'] == native_file_hash(base_policy)
        and raw['control_sha256'] == (native_file_hash(__file__) if control_hash is None else control_hash)
        and native_file_hash(path) == digest, 'selected source mode is not activated')
    return digest


def selected_path(value, transit=False, control=False):
    parts = selection_path(value)
    private = {'.git', '.gitconfig', '.git-credentials', '.copilot', '.codex', '.claude',
               '.agents', '.ssh', '.aws', '.azure', '.config', '.gnupg', '.kube', '.docker',
               '.m2', '.netrc', '.npmrc', '.pypirc', '.kandev', 'settings-security.xml',
               'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519'}
    require(not any(p in private or p == '.env' or p.startswith('.env.')
                    or p.startswith('.support-') for p in parts), 'selected source contains a private path')
    if '.kandev-test-worker' in parts:
        require(parts[0] == '.kandev-test-worker' and (
            control and len(parts) == 2 and parts[1] != 'maven-repository'
            or not control and parts[1:2] == ['maven-repository'] or transit and len(parts) == 1),
            'selected source contains private worker state')
    return parts


def selected_stat(info):
    return (*selection_stat(info), info.st_uid, info.st_gid)


def selected_anchor(info):
    # Sibling activity changes ancestor size/timestamps/nlink. Ancestors are
    # traversed by name, never enumerated or asserted as whole-tree equality.
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid)


def selected_budget(paths):
    unique, size = set(), 0
    for path in paths:
        if path in unique:
            continue
        if path:
            selection_path(path)
        size += len(os.fsencode(path))
        require(len(unique) < MAX_FILES and size <= MAX_SELECTION_MANIFEST,
                'selected closure metadata budget exceeded')
        unique.add(path)
    return unique


def selected_layout(document, control=None):
    files, directories = document['files'], document['directories']
    parents = selection_parents(files, directories)
    paths = ['', *(entry['path'] for entry in files), *parents]
    if control is not None:
        parts = selection_path(control)
        paths.extend('/'.join(parts[:n]) for n in range(1, len(parts) + 1))
    if document.get('cwd'):
        paths.append(document['cwd'])
    return selected_budget(paths), parents


def selected_directory(root_fd, path):
    fd = os.dup(root_fd) if not path else selection_open(root_fd, path)
    try:
        info = os.fstat(fd)
        require(stat.S_ISDIR(info.st_mode), 'selected ancestor is not a directory')
        return selected_anchor(info)
    finally:
        os.close(fd)


def build_source_manifest(root, cwd, owner, argv, includes, provenance):
    require(isinstance(includes, list) and 1 <= len(includes) <= 256, 'selected source includes exceed limit')
    require(isinstance(argv, list) and argv and all(isinstance(v, str) and '\0' not in v for v in argv)
            and len(json.dumps(argv).encode()) <= MAX_COMMAND, 'invalid selection command')
    files, directories, seen, total, path_bytes = [], [], set(), 0, 0
    accounted = {''}
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        root_before = selected_anchor(os.fstat(root_fd))
        def visit(path):
            nonlocal total, path_bytes
            parts = selected_path(path)
            require(path not in seen, 'selected source overlaps or repeats')
            # Charge transit ancestors and the root before opening the next
            # selected node, using one operation-wide deduplicated budget.
            for count in range(1, len(parts) + 1):
                prefix = '/'.join(parts[:count])
                if prefix not in accounted:
                    encoded = len(os.fsencode(prefix))
                    require(len(accounted) < MAX_FILES and path_bytes + encoded <= MAX_SELECTION_MANIFEST,
                            'selected source inventory exceeds limit')
                    accounted.add(prefix); path_bytes += encoded
            seen.add(path)
            fd = selection_open(root_fd, path)
            try:
                info = os.fstat(fd)
                require(info.st_uid == root_before[3], 'selected source ownership differs')
                if stat.S_ISDIR(info.st_mode):
                    with os.scandir(fd) as entries:
                        for entry in entries:
                            visit(path + '/' + entry.name)
                    require(selected_stat(os.fstat(fd)) == selected_stat(info), 'selected directory changed')
                    directories.append({'path': path, 'identity': list(selected_stat(info))})
                else:
                    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                            'selected source must contain only regular files and directories')
                    total += info.st_size
                    require(total <= MAX_SOURCE, 'selected source exceeds copy limit')
                    digest, _ = selection_hash(fd, info.st_size)
                    require(selected_stat(os.fstat(fd)) == selected_stat(info), 'selected source ownership differs')
                    files.append({'path': path, 'bytes': info.st_size, 'sha256': digest,
                                  'identity': list(selected_stat(info))})
            finally:
                os.close(fd)
        for include in includes:
            visit(include)
        require(files, 'invalid selected file count')
        relative_cwd = '' if cwd == root else str(cwd.relative_to(root))
        document = {'version': 2, 'metadata_scope': SELECTED_SCOPE, 'owner': dict(owner),
                    'root': str(root), 'cwd': relative_cwd,
                    'argv_sha256': hashlib.sha256(json.dumps(argv).encode()).hexdigest(), **provenance,
                    'files': sorted(files, key=lambda e: e['path']),
                    'directories': sorted(directories, key=lambda e: e['path'])}
        _, parents = selected_layout(document)
        require(not relative_cwd or relative_cwd in parents, 'selected input does not cover the working directory')
        explicit = {entry['path'] for entry in directories}
        document['ancestors'] = [{'path': path, 'identity': list(selected_directory(root_fd, path))}
                                 for path in sorted({''} | (parents - explicit))]
        require(selected_anchor(os.fstat(root_fd)) == root_before
                and selected_anchor(Path(root).stat(follow_symlinks=False)) == root_before,
                'selected source root changed')
        require(len(json.dumps(document).encode()) <= MAX_SELECTION_MANIFEST, 'selection manifest exceeds limit')
        return document
    finally:
        os.close(root_fd)


def load_source_manifest(root, relative, cwd, owner, argv, provenance):
    selected_path(relative, control=True)
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = selection_open(root_fd, relative)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_SELECTION_MANIFEST
                    and info.st_uid == os.fstat(root_fd).st_uid, 'invalid selection control')
            raw = stream.read(MAX_SELECTION_MANIFEST + 1)
            require(len(raw) <= MAX_SELECTION_MANIFEST and selected_stat(os.fstat(stream.fileno())) == selected_stat(info),
                    'selection control changed')
        document = decode(raw)
        if isinstance(document, dict) and type(document.get('version')) is int and document['version'] == 1:
            return _load_source_manifest_v1(root, relative, cwd, owner, argv, provenance)
        require(isinstance(document, dict) and set(document) == {
            'version', 'metadata_scope', 'owner', 'root', 'cwd', 'argv_sha256', *provenance,
            'files', 'directories', 'ancestors'}, 'selection manifest schema differs')
        require(type(document['version']) is int and document['version'] == 2
                and document['metadata_scope'] == SELECTED_SCOPE and isinstance(document['owner'], dict)
                and json.dumps(document['owner'], sort_keys=True) == json.dumps(owner, sort_keys=True)
                and document['root'] == str(root) and document['cwd'] == ('' if cwd == root else str(cwd.relative_to(root)))
                and document['argv_sha256'] == hashlib.sha256(json.dumps(argv).encode()).hexdigest()
                and all(document[key] == value for key, value in provenance.items()), 'selection manifest binding differs')
        require(isinstance(document['files'], list) and 1 <= len(document['files']) <= MAX_FILES
                and isinstance(document['directories'], list) and len(document['directories']) <= MAX_FILES
                and isinstance(document['ancestors'], list) and len(document['ancestors']) <= MAX_FILES,
                'invalid selected file count')
        seen, total = set(), 0
        for entries, fields in ((document['files'], {'path', 'bytes', 'sha256', 'identity'}),
                                (document['directories'], {'path', 'identity'})):
            for entry in entries:
                require(isinstance(entry, dict) and set(entry) == fields, 'selected file schema differs')
                selected_path(entry['path'])
                require(entry['path'] not in seen and entry['path'] != relative, 'selected source repeats or includes its control')
                seen.add(entry['path'])
                require(isinstance(entry['identity'], list) and len(entry['identity']) == 9
                        and all(type(v) is int for v in entry['identity']), 'selected source identity differs')
                if 'bytes' in entry:
                    require(type(entry['bytes']) is int and entry['bytes'] >= 0
                            and isinstance(entry['sha256'], str) and re.fullmatch('[0-9a-f]{64}', entry['sha256']),
                            'selected file proof differs')
                    total += entry['bytes']
                    require(total <= MAX_SOURCE, 'selected source exceeds copy limit')
                else:
                    require(not relative.startswith(entry['path'] + '/'), 'selected directory identity or control scope differs')
        paths, parents = selected_layout(document, relative)
        explicit = {e['path'] for e in document['directories']}
        expected_ancestors = {''} | (parents - explicit)
        ancestors = {}
        for entry in document['ancestors']:
            require(isinstance(entry, dict) and set(entry) == {'path', 'identity'}
                    and isinstance(entry['path'], str) and entry['path'] not in ancestors
                    and isinstance(entry['identity'], list) and len(entry['identity']) == 5
                    and all(type(v) is int for v in entry['identity']), 'selected ancestor schema differs')
            if entry['path']:
                selected_path(entry['path'], transit=True)
            ancestors[entry['path']] = entry['identity']
        require(set(ancestors) == expected_ancestors and (not document['cwd'] or document['cwd'] in parents),
                'selected ancestor closure differs')
        extras = paths - seen - set(ancestors) - {relative}
        for path in extras:
            selected_path(path, transit=True)
        selection = {'document': document, 'path': relative, 'identity': selected_stat(info),
                     'sha256': hashlib.sha256(raw).hexdigest(),
                     'control_ancestors': {path: list(selected_directory(root_fd, path)) for path in extras}}
        selected_combined_input_budget(document, info.st_size)
        selected_metadata_identity(root, selection)
        return selection
    finally:
        os.close(root_fd)


def selected_metadata_identity(root, selection):
    """Only declared closure: no root/transit ancestor or omitted subtree scan."""
    document = selection['document']
    paths, _ = selected_layout(document, selection['path'])
    files = {e['path']: e for e in document['files']}
    directories = {e['path']: e for e in document['directories']}
    ancestors = {e['path']: e['identity'] for e in document['ancestors']} | selection['control_ancestors']
    members = {path: set() for path in directories}
    for path in (*files, *directories):
        parent, _, name = path.rpartition('/')
        if parent in members:
            members[parent].add(name)
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    inventory = {}
    try:
        for path in sorted(paths):
            if path in ancestors:
                actual = selected_directory(root_fd, path)
                require(actual == tuple(ancestors[path]), 'selected ancestor changed')
                inventory[path] = actual
                continue
            selected_path(path, control=path == selection['path'])
            fd = selection_open(root_fd, path)
            try:
                info = os.fstat(fd)
                require(info.st_uid == os.fstat(root_fd).st_uid, 'selected source ownership differs')
                if path in directories:
                    require(stat.S_ISDIR(info.st_mode) and selected_stat(info) == tuple(directories[path]['identity']),
                            'selected directory membership changed')
                    observed = set()
                    with os.scandir(fd) as entries:
                        for entry in entries:
                            selected_path(path + '/' + entry.name)
                            require(entry.name in members[path] and entry.name not in observed,
                                    'selected directory membership changed')
                            observed.add(entry.name)
                    require(observed == members[path] and selected_stat(os.fstat(fd)) == selected_stat(info),
                            'selected directory membership changed')
                else:
                    expected = selection['identity'] if path == selection['path'] else tuple(files[path]['identity'])
                    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and selected_stat(info) == tuple(expected),
                            'selected source file differs')
                    if path == selection['path']:
                        digest, _ = selection_hash(fd, info.st_size)
                        require(digest == selection['sha256'], 'selection control changed before copy')
                    else:
                        require(info.st_size == files[path]['bytes'], 'selected source file differs')
                        digest, _ = selection_hash(fd, info.st_size)
                        require(digest == files[path]['sha256'] and selected_stat(os.fstat(fd)) == selected_stat(info),
                                'selected source changed or digest differs')
                inventory[path] = selected_stat(info)
            finally:
                os.close(fd)
        require(selected_anchor(Path(root).stat(follow_symlinks=False)) == tuple(ancestors['']),
                'selected source root changed')
        return hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
    finally:
        os.close(root_fd)


def selected_combined_input_budget(document, control_bytes):
    """Exact PAX wire size plus selected bytes and actual manifest-control bytes.

    Called during manifest admission before any job reservation, and again at
    sealing. One cumulative budget; no caller-provided accounting is trusted.
    """
    require(type(control_bytes) is int and 0 <= control_bytes <= MAX_SELECTION_MANIFEST,
            'invalid selected control accounting')
    total, archive = 0, 0
    parents = selection_parents(document['files'], document['directories'])
    for path in sorted(parents, key=lambda value: (value.count('/'), value)):
        record = tarfile.TarInfo(path); record.type = tarfile.DIRTYPE
        record.uid = record.gid = 1000
        archive += len(record.tobuf(format=tarfile.PAX_FORMAT))
    for entry in document['files']:
        size = entry['bytes']
        require(type(size) is int and size >= 0, 'invalid selected source accounting')
        total += size
        record = tarfile.TarInfo(entry['path']); record.size = size
        record.uid = record.gid = 1000
        archive += len(record.tobuf(format=tarfile.PAX_FORMAT))
        archive += (size + tarfile.BLOCKSIZE - 1) // tarfile.BLOCKSIZE * tarfile.BLOCKSIZE
    archive += 2 * tarfile.BLOCKSIZE
    archive = (archive + tarfile.RECORDSIZE - 1) // tarfile.RECORDSIZE * tarfile.RECORDSIZE
    combined = total + archive + control_bytes
    require(combined <= MAX_SOURCE, 'selected combined input exceeds 1 GiB')
    return {'content_bytes': total, 'archive_bytes': archive,
            'control_bytes': control_bytes, 'combined_bytes': combined, 'limit_bytes': MAX_SOURCE}


def selected_maven_cache(document, command):
    selected = any(entry['path'].startswith('.kandev-test-worker/maven-repository/')
                   for entry in document['files'])
    if command and Path(command[0]).name in ('mvn', 'mvnw'):
        require(selected, 'selected Maven command requires the task-owned Maven cache')
    return selected


def seal_selected_source(root, destination, selection):
    if selection['document']['version'] == 1:
        return _seal_selected_source_v1(root, destination, selection)
    budget = selected_combined_input_budget(selection['document'], selection['identity'][3])
    before = selected_metadata_identity(root, selection)
    # Reuse the byte-copy implementation, with its census confined to the
    # already validated closure via an explicit callback, never global mutation.
    result = _seal_selected_source_v1(root, destination, selection,
        metadata=lambda _: selected_metadata_identity(root, selection), full_identity=selected_stat,
        combined_bytes=budget['content_bytes'] + budget['control_bytes'])
    require(result['identity_sha256'] == before, 'selected metadata changed during copy')
    result.pop('whole_task_metadata_sha256', None)
    result['combined_input_budget'] = dict(budget, archive_bytes=result['bytes'],
        combined_bytes=budget['content_bytes'] + result['bytes'] + budget['control_bytes'])
    result.update({'source_scope': SELECTED_SCOPE, 'metadata_scope': SELECTED_SCOPE,
                   'selected_metadata_sha256': before, 'whole_task_metadata_verified': False,
                   'assurance': 'selected byte hashes, declared directory membership and ancestor identity only; omitted subtrees unknown'})
    return result


class Ledger:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.instance_path = self.directory / 'instance.json'
        if not self.instance_path.exists():
            atomic_json(self.instance_path, {'instance': str(uuid.uuid4())})
        self.instance = read_record(self.instance_path)['instance']
        require(isinstance(self.instance, str) and ID.fullmatch(self.instance), 'invalid worker supervisor identity')

    def save(self, job):
        require(ID.fullmatch(job['id']), 'invalid worker job identity')
        require(job.get('instance') == self.instance, 'worker job belongs to another supervisor')
        atomic_json(self.directory / (job['id'] + '.json'), job)

    def jobs(self):
        for path in self.directory.glob('*.json'):
            if path.name == 'instance.json':
                continue
            require(not path.is_symlink(), 'worker ledger entry is invalid')
            job = read_record(path)
            require(path.stem == job.get('id') and job.get('instance') == self.instance,
                    'worker ledger ownership mismatch')
            yield job


class Docker:
    def __init__(self, executable='/usr/bin/docker'):
        self.executable = executable

    def command(self, args, timeout=30):
        code, output, _ = self.exchange(args, timeout=timeout, limit=1024 ** 2)
        require(code == 0, 'worker engine operation failed')
        try:
            return output.decode()
        except UnicodeError:
            raise WorkerError('invalid worker engine response') from None

    def exchange(self, args, timeout, limit, writer=None, valid=None, framed=False):
        """Bound pipes while reading; never buffer an unbounded child output."""
        child = subprocess.Popen([self.executable, *args], stdin=subprocess.PIPE if writer else subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env={'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': '/nonexistent'},
                                 bufsize=0, close_fds=True)
        errors = []
        def feed():
            try:
                writer(child.stdin)
            except BaseException:
                errors.append(True)
        feeder = threading.Thread(target=feed, daemon=True) if writer else None
        if feeder:
            feeder.start()
        streams = {child.stdout.fileno(): bytearray(), child.stderr.fileno(): bytearray()}
        poll = selectors.DefaultSelector()
        for stream in (child.stdout, child.stderr):
            os.set_blocking(stream.fileno(), False)
            poll.register(stream, selectors.EVENT_READ)
        deadline, next_check = time.monotonic() + timeout, 0
        try:
            while poll.get_map():
                now = time.monotonic()
                require(now < deadline, 'worker operation timed out')
                if valid and now >= next_check:
                    valid()
                    next_check = now + 1
                require(not errors, 'worker input transport failed')
                for key, _ in poll.select(0.2):
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        poll.unregister(key.fileobj)
                        continue
                    require(sum(map(len, streams.values())) + len(chunk) <= limit,
                            'worker output byte limit exceeded')
                    streams[key.fd].extend(chunk)
                    if framed and child.stdin and not child.stdin.closed:
                        output = streams[child.stdout.fileno()]
                        newline = output.find(b'\n')
                        require(newline >= 0 or len(output) <= MAX_HEADER,
                                'worker response header exceeds limit')
                        if newline >= 0:
                            require(newline <= MAX_HEADER, 'worker response header exceeds limit')
                            header = decode(output[:newline])
                            lengths = (header.get('stdout_bytes'), header.get('stderr_bytes'))
                            require(all(type(value) is int and value >= 0 for value in lengths)
                                    and sum(lengths) <= MAX_OUTPUT, 'invalid worker response length')
                            if len(output) >= newline + 1 + sum(lengths):
                                child.stdin.close()
            code = child.wait(timeout=max(1, deadline - time.monotonic()))
            if feeder:
                feeder.join(timeout=1)
                require(not feeder.is_alive() and not errors, 'worker input transport incomplete')
            return code, bytes(streams[child.stdout.fileno()]), bytes(streams[child.stderr.fileno()])
        finally:
            poll.close()
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
            if child.stdin:
                child.stdin.close()
            if feeder:
                feeder.join(timeout=1)
            child.stdout.close()
            child.stderr.close()

    def inspect(self, kind, name):
        result = decode(self.command([kind, 'inspect', name]))
        require(isinstance(result, list) and len(result) == 1, 'worker engine identity is ambiguous')
        return result[0]


def load_policy(path=POLICY):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
                and info.st_size <= MAX_HEADER, 'worker policy is not operator owned')
        raw = stream.read(MAX_HEADER + 1)
    require(len(raw) <= MAX_HEADER, 'worker policy exceeds limit')
    policy = decode(raw)
    require(isinstance(policy, dict) and set(policy) <= {
        'version', 'enabled', 'runner_image', 'network', 'max_workers', 'timeout_seconds',
        'retention_seconds', 'artifact_fetch_enabled', 'runner_manifest_sha256', 'approved_images'}, 'invalid worker policy schema')
    require(type(policy.get('version')) is int and policy.get('version') == VERSION and policy.get('enabled') is True,
            'isolated test workers are not activated')
    require(isinstance(policy.get('runner_image'), str) and IMAGE.fullmatch(policy['runner_image']),
            'worker image is not pinned')
    require(policy.get('network', 'none') == 'none', 'worker networking requires separate activation review')
    for key, default, minimum, maximum in (
            ('max_workers', 2, 1, 2), ('timeout_seconds', 1800, 30, 3600),
            ('retention_seconds', 86400, 60, 7 * 86400)):
        value = policy.get(key, default)
        require(type(value) is int and minimum <= value <= maximum, 'invalid worker policy limit')
        policy[key] = value
    require(type(policy.get('artifact_fetch_enabled', False)) is bool, 'invalid artifact policy')
    approved = policy.get('approved_images', {})
    require(isinstance(approved, dict) and len(approved) <= 64, 'invalid approved image policy')
    for reference, digest in approved.items():
        require(canonical_image(reference) == reference and isinstance(digest, str)
                and IMAGE.fullmatch(digest)
                and ('@' not in reference or reference.rsplit('@', 1)[1] == digest),
                'invalid approved image pin')
    require(not policy.get('artifact_fetch_enabled') or bool(approved),
            'image acquisition requires exact operator-reviewed pins')
    if 'runner_manifest_sha256' in policy:
        require(isinstance(policy['runner_manifest_sha256'], str)
                and re.fullmatch(r'[0-9a-f]{64}', policy['runner_manifest_sha256']),
                'invalid worker manifest pin')
    return policy


def canonical_image(reference):
    require(isinstance(reference, str) and len(reference) <= 300, 'invalid approved image reference')
    match = re.fullmatch(r'(?:docker\.io/)?(?:(library|testcontainers)/)?([a-z0-9]+(?:[._-][a-z0-9]+)*)'
        r'(?::([0-9][A-Za-z0-9_.-]{0,127}))?(?:@(sha256:[0-9a-f]{64}))?', reference)
    require(match is not None and (match[3] or match[4])
            and (not match[3] or match[3].lower() != 'latest'), 'image reference is outside approved source policy')
    return 'docker.io/' + (match[1] or 'library') + '/' + match[2] + (
        ':' + match[3] if match[3] else '') + ('@' + match[4] if match[4] else '')


def resource_labels(job, role):
    result = {'com.kandev.test-worker': '1', 'com.kandev.test-worker.instance': job['instance'],
              'com.kandev.test-worker.job': job['id'], 'com.kandev.test-worker.nonce': job['nonce'],
              'com.kandev.test-worker.role': role}
    result.update({'com.kandev.test-worker.' + key: str(value) for key, value in job['owner'].items()})
    return result


def label_args(labels):
    return [argument for key, value in sorted(labels.items()) for argument in ('--label', key + '=' + value)]


def runner_preflight(policy, docker):
    image = policy['runner_image']
    code, output, _ = docker.exchange(['image', 'inspect', image, '--format', '{{.Id}}'],
                                      timeout=10, limit=1024)
    require(code == 0 and output.strip() == image.encode(), 'worker runner image is unavailable')
    return {'runner_available': True, 'runner_image': image}


class Runner:
    """Only this supervisor creates, owns and deletes outer OCI resources."""
    def __init__(self, directory, policy, docker=None):
        self.ledger = Ledger(directory)
        self.policy, self.docker = policy, docker or Docker()
        self.lock = ADMISSION_LOCK

    def save(self, job, state=None):
        if state:
            job['state'] = state
        job['updated_at'] = time.time()
        self.ledger.save(job)

    def owned(self, job, role):
        record = job['containers'][role]
        info = self.docker.inspect('container', record.get('id') or record['name'])
        expected = resource_labels(job, role)
        require(all((info.get('Config', {}).get('Labels') or {}).get(k) == v for k, v in expected.items())
                and info.get('Image') == job['image']
                and (not record.get('id') or info.get('Id') == record['id']),
                'worker container ownership changed')
        return info

    def volume(self, job, role):
        record = job['volumes'][role]
        info = self.docker.inspect('volume', record['name'])
        require(info.get('Name') == record['name'] and info.get('Driver') == 'local'
                and not info.get('Options')
                and all((info.get('Labels') or {}).get(k) == v for k, v in resource_labels(job, role).items())
                and (not record.get('created_at') or info.get('CreatedAt') == record['created_at']),
                'worker volume ownership changed')
        return info

    def new_volume(self, job, role):
        name = 'kandev-tw-' + role + '-' + job['id']
        job['volumes'][role] = {'name': name}
        self.save(job)
        self.docker.command(['volume', 'create', *label_args(resource_labels(job, role)), name])
        info = self.volume(job, role)
        job['volumes'][role]['created_at'] = info['CreatedAt']
        self.save(job)
        return name

    def create(self, job, role, arguments):
        name = 'kandev-tw-' + role + '-' + job['id']
        job['containers'][role] = {'name': name}
        self.save(job)
        identifier = self.docker.command(['container', 'create', '--name', name,
                                        *label_args(resource_labels(job, role)), *arguments]).strip()
        require(re.fullmatch(r'[0-9a-f]{64}', identifier), 'worker create completion is unknown')
        job['containers'][role]['id'] = identifier
        self.save(job)
        self.owned(job, role)
        return identifier

    def initialize(self, job, role, volume):
        # A fixed trusted helper only prepares its new private directory. No
        # task input or source is present, and CHOWN is its sole capability.
        code = ("import os,json,hashlib; assert not os.listdir('/work'); os.chown('/work',1000,1000); "
                "s=os.statvfs('/work'); "
                "h=hashlib.sha256(open('/opt/kandev/appliance/manifest.json','rb').read(1048576)).hexdigest(); "
                "print(json.dumps({'free_bytes':s.f_bavail*s.f_frsize,'runner_manifest_sha256':h}))")
        helper = self.create(job, 'init-' + role, [
            '--network', 'none', '--read-only', '--cap-drop', 'ALL', '--cap-add', 'CHOWN',
            '--security-opt', 'no-new-privileges', '--user', '0:0', '--log-driver', 'none',
            '--memory', str(64 * 1024 ** 2), '--memory-swap', str(64 * 1024 ** 2), '--cpus', '1',
            '--pids-limit', '16', '--mount', 'type=volume,source=' + volume + ',target=/work,volume-nocopy',
            '--entrypoint', '/usr/bin/python3', job['image'], '-I', '-c', code])
        result = decode(self.docker.command(['container', 'start', '--attach', helper]))
        require(type(result.get('free_bytes')) is int and
                result['free_bytes'] >= self.policy['max_workers'] * 18 * 1024 ** 3,
                'insufficient reserved worker storage')
        if 'runner_manifest_sha256' in self.policy:
            require(result.get('runner_manifest_sha256') == self.policy['runner_manifest_sha256'],
                    'installed worker manifest differs from reviewed policy')

    def prove(self, job, identifier, assets=False):
        info = self.owned(job, 'vm')
        host, config = info.get('HostConfig') or {}, info.get('Config') or {}
        expected_mounts = {job['volumes']['work']['name']: ('/work', True)}
        if assets:
            expected_mounts[job['volumes']['assets']['name']] = ('/assets', False)
        mounts = info.get('Mounts') or []
        require(info['Id'] == identifier and config.get('User') == '1000:1000'
                and host.get('NetworkMode') == 'none' and host.get('ReadonlyRootfs') is True
                and not host.get('Privileged') and host.get('CapDrop') == ['ALL'] and not host.get('CapAdd')
                and len(host.get('SecurityOpt') or []) == 1
                and (host['SecurityOpt'][0] in ('no-new-privileges', 'no-new-privileges:true'))
                and host.get('Memory') == 4 * 1024 ** 3 and host.get('MemorySwap') == 4 * 1024 ** 3
                and host.get('NanoCpus') == 2 * 10 ** 9 and host.get('PidsLimit') == 128
                and host.get('LogConfig', {}).get('Type') == 'none'
                and not host.get('Binds') and not host.get('PortBindings') and not host.get('PublishAllPorts')
                and host.get('PidMode', '') == '' and host.get('IpcMode') == 'private'
                and host.get('CgroupnsMode') == 'private'
                and host.get('UsernsMode', '') == '' and not host.get('DeviceCgroupRules')
                and len(mounts) == len(expected_mounts)
                and all(m.get('Type') == 'volume' and m.get('Name') in expected_mounts
                        and (m.get('Destination'), m.get('RW')) == expected_mounts[m['Name']] for m in mounts),
                'effective worker containment configuration differs')
        devices = host.get('Devices') or []
        require(len(devices) == 1 and devices[0].get('PathOnHost') == '/dev/kvm'
                and devices[0].get('PathInContainer') == '/dev/kvm'
                and devices[0].get('CgroupPermissions') == 'rw' and not host.get('DeviceRequests'),
                'worker device confinement differs')
        return {'network': 'none', 'host_mounts': 0, 'host_socket': False, 'published_ports': 0,
                'memory_bytes': host['Memory'], 'nano_cpus': host['NanoCpus'], 'pids': host['PidsLimit'],
                'devices': ['/dev/kvm'], 'read_only_root': True, 'privileged': False}

    def cleanup(self, job):
        """No prefix pruning, adoption or deletion of a mismatched resource."""
        errors = []
        for role, record in reversed(list(job['containers'].items())):
            if record.get('removed'):
                continue
            try:
                info = self.owned(job, role)
                record['id'] = info['Id']
                self.save(job)
                self.docker.command(['container', 'rm', '--force', info['Id']])
                require(not self.docker.command(['container', 'ls', '-aq', '--filter', 'id=' + info['Id']]).strip(),
                        'worker removal completion is unknown')
                record['removed'] = True
                self.save(job)
            except (WorkerError, OSError, subprocess.SubprocessError):
                # A recorded immutable ID cannot reappear after deletion. A
                # successful exact-ID list proves absence; an engine error or
                # unknown create without an ID remains UNKNOWN and reserved.
                try:
                    require(bool(record.get('id')), 'worker create completion remains unknown')
                    absent = not self.docker.command(['container', 'ls', '-aq', '--filter', 'id=' + record['id']]).strip()
                    require(absent, 'worker resource still exists')
                    record['removed'] = True
                    self.save(job)
                except (WorkerError, OSError, subprocess.SubprocessError):
                    errors.append(role)
        if not errors:
            for role, record in reversed(list(job['volumes'].items())):
                if record.get('removed'):
                    continue
                try:
                    info = self.volume(job, role)
                    record['created_at'] = info['CreatedAt']
                    self.save(job)
                    self.docker.command(['volume', 'rm', record['name']])
                    remaining = self.docker.command(['volume', 'ls', '--format', '{{.Name}}',
                                                     '--filter', 'name=^' + record['name'] + '$'])
                    require(record['name'] not in remaining.splitlines(), 'worker volume removal is unknown')
                    record['removed'] = True
                    self.save(job)
                except (WorkerError, OSError, subprocess.SubprocessError):
                    try:
                        require(bool(record.get('created_at')), 'worker volume create remains unknown')
                        remaining = self.docker.command(['volume', 'ls', '--format', '{{.Name}}',
                                                         '--filter', 'name=^' + record['name'] + '$'])
                        require(record['name'] not in remaining.splitlines(), 'worker volume still exists')
                        record['removed'] = True
                        self.save(job)
                    except (WorkerError, OSError, subprocess.SubprocessError):
                        errors.append(role)
        job['cleaned'] = not errors
        self.save(job)
        return not errors

    def prune(self):
        jobs = sorted(self.ledger.jobs(), key=lambda job: job['created_at'])
        completed = [job for job in jobs if job.get('cleaned') and not job.get('in_progress')]
        remove = {job['id'] for job in completed if
                  time.time() - job.get('completed_at', job['created_at']) > self.policy.get('retention_seconds', 86400)}
        remove.update(job['id'] for job in completed[:max(0, len(jobs) - 32)]
                      if time.time() - job.get('completed_at', job['created_at']) >= 60)
        for job in completed:
            if job['id'] not in remove:
                continue
            directory = self.ledger.directory / job['id']
            if directory.exists():
                require(not directory.is_symlink(), 'worker result directory changed')
                files = list(directory.iterdir())
                require(all(path.name in ('source.tar', 'result.json') and path.is_file()
                            and not path.is_symlink() for path in files), 'worker result custody changed')
                for path in files:
                    path.unlink()
                directory.rmdir()
            (self.ledger.directory / (job['id'] + '.json')).unlink()

    def reserve(self, owner):
        with self.lock:
            self.prune()
            active = [j for j in self.ledger.jobs() if not j.get('cleaned')]
            require(len(active) < self.policy['max_workers'], 'isolated worker capacity is busy')
            require(not any(j['owner']['task_id'] == owner['task_id'] for j in active),
                    'this task already has an isolated worker')
            identifier = str(uuid.uuid4())
            job = {'id': identifier, 'instance': self.ledger.instance, 'nonce': secrets.token_hex(32),
                   'owner': dict(owner), 'image': self.policy['runner_image'], 'state': 'RESERVED',
                   'created_at': time.time(), 'containers': {}, 'volumes': {}, 'cleaned': False}
            job['in_progress'] = True
            self.save(job)
            return job

    def preflight(self):
        return runner_preflight(self.policy, self.docker)

    def run(self, owner, source, cwd, argv, valid, images=(), prepare=None, guest_root=None, selection=None):
        require(isinstance(argv, list) and argv and all(isinstance(v, str) and '\0' not in v for v in argv)
                and len(json.dumps(argv).encode()) <= MAX_COMMAND, 'invalid isolated worker command')
        if selection is not None and selection['document']['version'] == 2:
            selected_combined_input_budget(selection['document'], selection['identity'][3])
        valid()
        Runner.preflight(self)  # Read-only, before reservation/source copy or resource creation.
        job = self.reserve(owner)
        directory = self.ledger.directory / job['id']
        directory.mkdir(mode=0o700)
        archive = directory / 'source.tar'
        result = None
        try:
            valid()
            custody = (seal_selected_source(source, archive, selection) if selection is not None
                       else seal_source(source, archive))
            job['source'] = custody
            job['argv_sha256'] = hashlib.sha256(json.dumps(argv).encode()).hexdigest()
            self.save(job, 'SEALED')
            valid()
            work = self.new_volume(job, 'work')
            self.initialize(job, 'work', work)
            asset_arguments = []
            if images:
                require(prepare is not None and self.policy.get('artifact_fetch_enabled') is True,
                        'approved image artifact preparation is unavailable')
                assets = self.new_volume(job, 'assets')
                self.initialize(job, 'assets', assets)
                receipt = prepare(job, assets, images, valid)
                job['assets'] = receipt
                self.save(job)
                asset_arguments = ['--mount', 'type=volume,source=' + assets + ',target=/assets,readonly,volume-nocopy']
            valid()
            gid = str(os.stat('/dev/kvm').st_gid)
            arguments = [
                '--interactive', '--network', 'none', '--ipc', 'private', '--cgroupns', 'private',
                '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
                '--user', '1000:1000', '--group-add', gid, '--log-driver', 'none',
                '--memory', str(4 * 1024 ** 3), '--memory-swap', str(4 * 1024 ** 3),
                '--cpus', '2', '--pids-limit', '128', '--ulimit', 'fsize=12884901888:12884901888',
                '--device', '/dev/kvm:/dev/kvm:rw', '--tmpfs', '/tmp:rw,nosuid,nodev,size=33554432',
                '--mount', 'type=volume,source=' + work + ',target=/work,volume-nocopy',
                *asset_arguments, job['image']]
            if images:
                arguments += ['--assets-sha256', job['assets']['disk_sha256'],
                              '--assets-manifest-sha256', job['assets']['manifest_sha256']]
            identifier = self.create(job, 'vm', arguments)
            job['containment'] = self.prove(job, identifier, bool(images))
            self.save(job, 'RUNNING')
            header = {'version': 1, 'argv': argv, 'root': str(guest_root or source), 'cwd': str(cwd),
                      'source_bytes': custody['bytes'], 'source_sha256': custody['sha256'],
                      'timeout_seconds': self.policy['timeout_seconds']}
            def feed(stream):
                def write(data):
                    view = memoryview(data)
                    while view:
                        written = stream.write(view)
                        require(written is not None and written > 0, 'worker input transport failed')
                        view = view[written:]
                write(json.dumps(header).encode() + b'\n')
                with archive.open('rb') as data:
                    for chunk in iter(lambda: data.read(65536), b''):
                        write(chunk)
                stream.flush()  # Keep the control stream open through completion.
            code, output, _ = self.docker.exchange(['container', 'start', '--attach', '--interactive', identifier],
                timeout=self.policy['timeout_seconds'] + 120, limit=MAX_OUTPUT + MAX_HEADER,
                writer=feed, valid=valid, framed=True)
            require(code == 0 and b'\n' in output, 'worker completion is unknown')
            raw_header, body = output.split(b'\n', 1)
            require(len(raw_header) <= MAX_HEADER, 'worker response header exceeds limit')
            response = decode(raw_header)
            require(type(response.get('returncode')) is int and
                    type(response.get('stdout_bytes')) is int and type(response.get('stderr_bytes')) is int
                    and response['stdout_bytes'] >= 0 and response['stderr_bytes'] >= 0
                    and response['stdout_bytes'] + response['stderr_bytes'] == len(body),
                    'worker response framing is invalid')
            require(response.get('source_sha256') == custody['sha256'], 'worker source receipt differs')
            valid()
            unchanged = (((selected_metadata_identity(source, selection) if selection['document']['version'] == 2 else source_metadata_identity(source)) if selection is not None else source_identity(source))
                         == custody['identity_sha256'])
            out = body[:response['stdout_bytes']].decode('utf-8', errors='replace')
            err = body[response['stdout_bytes']:].decode('utf-8', errors='replace')
            result = {'returncode': response['returncode'], 'stdout': out, 'stderr': err,
                      'worker_receipt': {'job_id': job['id'], 'source': custody,
                                         'runner_image': job['image'], 'containment': job['containment'],
                                         'command_returncode': response['returncode'],
                                         'candidate_unchanged': unchanged,
                                         'requested_image_resolutions': job.get('requested_image_resolutions', []),
                                         'assets': job.get('assets'),
                                         'assurance': 'isolated process result; not cryptographic execution attestation'}}
            if selection is not None:
                result['worker_receipt'].pop('candidate_unchanged', None)
                result['worker_receipt'].update({'selected_bytes_verified': True, 'candidate_coverage_qualified': False,
                    'source_scope': custody['source_scope']})
                if selection['document']['version'] == 2:
                    result['worker_receipt'].update({'metadata_scope': SELECTED_SCOPE,
                        'selected_metadata_unchanged': unchanged, 'whole_task_metadata_verified': False})
                else:
                    result['worker_receipt']['whole_task_metadata_unchanged'] = unchanged
            if not unchanged:
                result['returncode'] = 78
                result['stderr'] += '\nThe source candidate changed; this result does not qualify the current candidate.\n'
            self.save(job, 'SUCCEEDED' if result['returncode'] == 0 else 'FAILED')
            return result
        except BaseException:
            self.save(job, 'UNKNOWN')
            raise
        finally:
            archive.unlink(missing_ok=True)
            cleaned = self.cleanup(job)
            if result is not None and not cleaned:
                result['returncode'] = 78
                result['stderr'] += '\nWorker resources require exact-owner reconciliation.\n'
                self.save(job, 'CLEANUP_REQUIRED')
            if result is not None:
                result['worker_receipt']['cleanup_verified'] = cleaned
                atomic_json(directory / 'result.json', result)
            job['completed_at'], job['in_progress'] = time.time(), False
            self.save(job)

    def recover(self):
        for job in self.ledger.jobs():
            if not job.get('cleaned'):
                self.save(job, 'UNKNOWN')
                self.cleanup(job)
            archive = self.ledger.directory / job['id'] / 'source.tar'
            if archive.exists():
                require(not archive.parent.is_symlink() and not archive.is_symlink(),
                        'worker source custody changed')
                archive.unlink()
            if job.get('in_progress'):
                job['completed_at'], job['in_progress'] = time.time(), False
                self.save(job)
        self.prune()

    def prepare(self, job, volume, images, valid):
        require(len(images) <= 4 and images, 'invalid approved image count')
        pinned, resolutions = [], []
        approved = self.policy.get('approved_images', {})
        for requested in images:
            image = canonical_image(requested)
            digest = approved.get(image)
            require(isinstance(digest, str) and IMAGE.fullmatch(digest),
                    'image pin is absent from operator-reviewed policy')
            resolved = image if '@' in image else image + '@' + digest
            resolutions.append({'requested': requested, 'canonical_reference': image,
                                'resolved_immutable_reference': resolved})
            if resolved not in pinned:
                pinned.append(resolved)
        job['requested_images'] = list(images)
        job['requested_image_resolutions'] = resolutions
        self.save(job)
        recipe = json.dumps({'version': 1, 'architecture': 'amd64', 'images': pinned},
                            sort_keys=True, separators=(',', ':')).encode()
        digest = hashlib.sha256(recipe).hexdigest()
        # This trusted gate runs before public acquisition. Task bytes and
        # credentials are never supplied to this separate networked helper.
        gate = """import os,runpy,sys
from pathlib import Path
s=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
assert s['NoNewPrivs'].strip()=='1' and s['Seccomp'].strip()=='2'
assert all(int(s[k].strip(),16)==0 for k in ('CapInh','CapPrm','CapEff','CapBnd','CapAmb'))
assert Path('/proc/self/attr/current').read_text().strip()=='docker-default (enforce)'
assert os.getuid()==1000 and os.getgid()==1000
c=Path('/sys/fs/cgroup')
assert (c/'memory.max').read_text().strip()=='3221225472'
assert (c/'memory.swap.max').read_text().strip()=='0'
q,p=(c/'cpu.max').read_text().split(); assert q!='max' and 0<int(q)<=int(p)
n=(c/'pids.max').read_text().strip(); assert n!='max' and 0<int(n)<=64
sys.argv=['/usr/local/bin/kandev-test-worker-artifacts.py',*sys.argv[1:]]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        helper = self.create(job, 'artifacts', [
            '--interactive', '--network', 'bridge', '--ipc', 'private', '--cgroupns', 'private',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--security-opt', 'apparmor=docker-default', '--user', '1000:1000', '--log-driver', 'none',
            '--memory', str(3 * 1024 ** 3), '--memory-swap', str(3 * 1024 ** 3), '--cpus', '1',
            '--pids-limit', '64', '--ulimit', 'fsize=4294967296:4294967296',
            '--tmpfs', '/scratch:rw,nosuid,nodev,size=2147483648',
            '--tmpfs', '/tmp:rw,nosuid,nodev,size=33554432',
            '--mount', 'type=volume,source=' + volume + ',target=/out,volume-nocopy',
            '--entrypoint', '/usr/bin/python3', job['image'],
            '-I', '-c', gate, 'build-disk',
            '--recipe', '-', '--recipe-sha256', digest, '--output', '/out/assets.ext4', '--scratch', '/scratch'])
        self.prove_artifacts(job, helper, volume)
        def feed(stream):
            view = memoryview(recipe)
            while view:
                written = stream.write(view)
                require(written is not None and written > 0, 'artifact input transport failed')
                view = view[written:]
            stream.close()
        code, output, _ = self.docker.exchange(['container', 'start', '--attach', '--interactive', helper],
                                               timeout=600, limit=MAX_HEADER, writer=feed, valid=valid)
        require(code == 0, 'approved image artifact preparation failed')
        result = decode(output)
        require(isinstance(result, dict) and result.get('version') == 1
                and result.get('recipe_sha256') == digest
                and type(result.get('disk_bytes')) is int and 0 < result['disk_bytes'] <= 4 * 1024 ** 3
                and all(re.fullmatch(r'[0-9a-f]{64}', result.get(key, ''))
                        for key in ('disk_sha256', 'manifest_sha256')),
                'artifact custody receipt is invalid')
        return result

    def prove_artifacts(self, job, identifier, volume):
        info = self.owned(job, 'artifacts')
        host, config = info.get('HostConfig') or {}, info.get('Config') or {}
        mounts = info.get('Mounts') or []
        require(info['Id'] == identifier and config.get('User') == '1000:1000'
                and host.get('NetworkMode') == 'bridge' and host.get('ReadonlyRootfs') is True
                and not host.get('Privileged') and host.get('CapDrop') == ['ALL'] and not host.get('CapAdd')
                and sorted(host.get('SecurityOpt') or []) == ['apparmor=docker-default', 'no-new-privileges']
                and host.get('Memory') == 3 * 1024 ** 3 and host.get('MemorySwap') == 3 * 1024 ** 3
                and host.get('NanoCpus') == 10 ** 9 and host.get('PidsLimit') == 64
                and host.get('LogConfig', {}).get('Type') == 'none'
                and not host.get('Binds') and not host.get('PortBindings') and not host.get('PublishAllPorts')
                and not host.get('VolumesFrom') and not host.get('Devices') and not host.get('DeviceRequests')
                and not host.get('DeviceCgroupRules') and host.get('PidMode', '') == ''
                and host.get('IpcMode') == 'private' and host.get('CgroupnsMode') == 'private'
                and host.get('UsernsMode', '') == '' and host.get('UTSMode', '') == ''
                and host.get('Ulimits') == [{'Name': 'fsize', 'Hard': 4294967296, 'Soft': 4294967296}]
                and host.get('Tmpfs') == {'/scratch': 'rw,nosuid,nodev,size=2147483648',
                                         '/tmp': 'rw,nosuid,nodev,size=33554432'}
                and host.get('Mounts') == [{'Type': 'volume', 'Source': volume, 'Target': '/out',
                                           'VolumeOptions': {'NoCopy': True}}]
                and len(mounts) == 1 and mounts[0].get('Type') == 'volume'
                and mounts[0].get('Name') == volume and mounts[0].get('Destination') == '/out'
                and mounts[0].get('RW') is True,
                'effective artifact helper containment configuration differs')
        job['artifact_containment'] = {'network': 'bridge', 'task_source_mounts': 0,
            'host_socket': False, 'devices': [], 'published_ports': 0, 'privileged': False,
            'effective_process_gate': 'required before acquisition'}
        self.save(job)


APPROVED_RUNNER_CONTRACT = {'environment': {'inherited_native_names': [],
                 'launcher_name_semantics': 'M2_HOME is a shell-local RC assignment; MAVEN_HOME is '
                                            'shell-derived and passed via -Dmaven.home. Only '
                                            'MAVEN_PROJECTBASEDIR and MAVEN_CMD_LINE_ARGS are '
                                            'explicitly exported by this launcher. Names here are '
                                            'not a native environment dump.',
                 'launcher_names': ['M2_HOME',
                                    'MAVEN_HOME',
                                    'MAVEN_PROJECTBASEDIR',
                                    'MAVEN_CMD_LINE_ARGS'],
                 'not_forwarded_examples': ['MAVEN_OPTS',
                                            'MAVEN_ARGS',
                                            'MAVEN_CONFIG',
                                            'MAVEN_SKIP_RC',
                                            'JAVA_TOOL_OPTIONS',
                                            'JDK_JAVA_OPTIONS',
                                            '_JAVA_OPTIONS',
                                            'CLASSPATH',
                                            'HTTP_PROXY',
                                            'HTTPS_PROXY',
                                            'DOCKER_AUTH_CONFIG'],
                 'note': 'Only public synthesized constants appear in supplied source. No native '
                         'opaque environment values were read.',
                 'ryuk_disabled': 'false',
                 'synthesized_names': ['PATH',
                                       'HOME',
                                       'USER',
                                       'LOGNAME',
                                       'LANG',
                                       'JAVA_HOME',
                                       'DOCKER_HOST',
                                       'TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE',
                                       'TESTCONTAINERS_HOST_OVERRIDE',
                                       'TESTCONTAINERS_RYUK_DISABLED']},
 'extraction': {'guest_nic': False,
                'header_environment_field_present': False,
                'host_docker_socket': False,
                'host_source_mounts': 0,
                'identity': 'guest processuid1000/gid1000 plus guest docker group; not host/task '
                            'namespace equivalence',
                'selected_archive': 'sealed PAX, streamed with length/SHA header through '
                                    'stdio/virtio control; extracted to fresh same absolute root '
                                    'in guest',
                'source_preserves': 'selected bytes, dirty/untracked files and directory '
                                    'membership; selected source symlinks/hardlinks/specials '
                                    'denied before archive',
                'wire_cwd': 'server-derived exact native cwd under root; restored unchanged inside '
                            'guest',
                'wire_root': 'server-derived exact registered task root'},
 'maven': {'argv_rewritten': False,
           'global_extensions': 'm2.conf optional lib/ext patterns exist; ext/redisson/hazelcast '
                                'directories absent',
           'global_settings': '/usr/share/java/maven-3/conf/settings.xml',
           'local_repository_default': '/home/worker/.m2/repository',
           'mapping': 'symlink to ONLY extracted '
                      '<same-registered-root>/.kandev-test-worker/maven-repository',
           'missing_task_cache': 'guest mapper returns false; no completeness or sentinel '
                                 'guarantee; owner must include and qualify its cache',
           'offline_flag_injected': False,
           'preloaded_cache_conflict': 'existing /home/worker/.m2/repository including operator '
                                       'asset-preloaded cache rejects, never merges/falls back',
           'project_inputs_require_qualification': ['POM '
                                                    'parents/modules/profiles/resources/plugins '
                                                    'and extensions',
                                                    'nearest selected .mvn/jvm.config',
                                                    'nearest selected .mvn/maven.config',
                                                    'selected .mvn/extensions.xml',
                                                    'relative settings/toolchain overrides and '
                                                    'referenced selected files',
                                                    'vendor/JDK/OS/file/property activated '
                                                    'profiles',
                                                    'offline Surefire/JUnit provider and native '
                                                    'classifier completeness'],
           'rc': '/etc/mavenrc only sets M2_HOME; /usr/local/etc/mavenrc and /home/worker/.mavenrc '
                 'absent',
           'settings_contents': 'global localRepository override absent; zero settings '
                                'profiles/activeProfiles/servers/proxies; default external-http '
                                'blocker mirror present; comments are inert public Apache '
                                'examples, not credentials',
           'toolchains': 'global toolchains.xml has no active toolchain; user toolchains.xml '
                         'absent',
           'user_settings': '/home/worker/.m2/settings.xml: absent in pristine appliance; mapping '
                            'creates only repository link'},
 'private_input_policy': {'no_cache_settings_import': 'repository files are data under '
                                                      '.m2/repository, not user/global settings or '
                                                      'home dotfiles',
                          'no_unselected_host_state': 'no host home/global cache/settings mounts '
                                                      'or environment transport; guest contains '
                                                      'public appliance plus selected archive and '
                                                      'approved image assets only',
                          'only_cache': 'known private path components, .env variants and private '
                                        'worker state rejected; .kandev-test-worker selection '
                                        'admits only maven-repository data subtree',
                          'semantic_limit': 'path policy is not a content-secret scanner; original '
                                            'owner and distinct QA must qualify all selected '
                                            'project/cache bytes as nonprivate. Support did not '
                                            'inspect them.',
                          'source': 'complete exact installed worker source plus selected_path '
                                    'denylist in packet'},
 'required_images': ['mysql:8.4.11',
                     'mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d',
                     'testcontainers/ryuk:0.12.0',
                     'alpine:3.17'],
 'runner': {'amd64_manifest_sha256': 'c939c6280791e40b64af75282db7b5bec17f729ba52ea54b3d28f98626d7f1a2',
            'base_qcow2_sha256': 'b48909a8a006a1e55d26198f834c579d0bf920ef8a859a4cbdf197ae4ddc246b',
            'config_sha256': 'd8b6905c2ef484e4c267366b2f2f30609fe0814cda490ea5f17bec7cfabd6350',
            'entry_sha256': '29dd7b3a4053d9f1005d06bb8b616febc79ec7e35ff6d1c49cf41eec9d129243',
            'entrypoint': ['python3', '/usr/local/bin/kandev-test-worker-entry.py'],
            'guest_sha256': '6ff0ded763107cb48988e6925cc36b6492316e4ab1bfb45dfe33a013702af3fc',
            'oci_cwd': '/',
            'oci_index_id': 'sha256:3dcc2d64d2a657220ffd341b02fbf286539c6b30d64a88b607f56b39bcdf0397',
            'root_ext4_sha256': '6981712eab14f816e580d98eb7c9021e3d42041bb9746db58ba7b2a1d0b4ba43',
            'runner_manifest_sha256': 'efa4ad9fd7c11697083f6e1c64df8a90b33db249fa1377334c0509736238e102'},
 'toolchain': {'implementor': 'Alpine',
               'java_binary': '/usr/lib/jvm/java-21-openjdk/bin/java',
               'java_home': '/usr/lib/jvm/java-21-openjdk',
               'java_version': '21.0.11+10-alpine-r0',
               'jdk_compatibility': 'Java21 feature/runtime version and Maven3.9.9 match native '
                                    'preparation; vendor/libc/classifier/JNI/profile equivalence '
                                    'is NOT established and must be checked by owner/QA',
               'libc': 'musl',
               'maven_executable': '/usr/bin/mvn -> /usr/share/java/maven-3/bin/mvn',
               'maven_home': '/usr/share/java/maven-3',
               'maven_version': '3.9.9',
               'native_temurin_copied': False,
               'user_home_default': '/home/worker from guest worker passwd entry; source-derived '
                                    'default, not measured product JVM consumption'}}

def worker_capabilities(service, policy, owner, provenance, selected_ready):
    """Nonsecret immutable-runner contract; no task file reads or reservations."""
    installed = native_file_hash(__file__)
    loaded = service.control_hash if hasattr(service, 'control_hash') else installed
    qualified = (policy['runner_image'] == APPROVED_RUNNER_CONTRACT['runner']['oci_index_id']
                 and policy.get('runner_manifest_sha256') == APPROVED_RUNNER_CONTRACT['runner']['runner_manifest_sha256'])
    return {'version': 1, 'operation': 'capabilities', 'read_only': True,
        'control_sha256': loaded, 'installed_control_sha256': installed,
        'policy_sha256': provenance['policy_sha256'],
        'selected_policy_sha256': provenance.get('selected_policy_sha256'),
        'loaded_matches_installed': loaded == installed,
        'caller_authenticated': True, 'launch_bound': True, 'owner': dict(owner),
        'selected_source_activated': selected_ready,
        'input_accounting': SELECTED_ACCOUNTING,
        'limits': {'combined_input_bytes': MAX_SOURCE, 'records': MAX_FILES,
                   'path_bytes': MAX_SELECTION_MANIFEST, 'control_bytes': MAX_SELECTION_MANIFEST,
                   'max_workers': policy['max_workers'], 'timeout_seconds': policy['timeout_seconds'],
                   'retention_seconds': policy['retention_seconds']},
        'accounting_semantics': 'selected content + actual serialized PAX archive + actual control file bytes; exact prediction before reservation and cumulative enforcement while serializing',
        'selection_assurance': 'selected bytes, explicit directory membership and required ancestors only; omitted subtrees unknown',
        'runner_image': policy['runner_image'], 'runner_contract_qualified': qualified,
        'runner_contract': APPROVED_RUNNER_CONTRACT if qualified else None,
        'maven_cache': {'selected_path': '.kandev-test-worker/maven-repository',
                        'guest_path': '/home/worker/.m2/repository',
                        'mapping': 'only selected task-owned cache extracted in the guest',
                        'guest_conflict': 'reject; no merge or fallback',
                        'host_home_or_other_task_cache_mapping': False,
                        'dependency_completeness': 'not established by capability preflight'},
        'isolation': {'scope': 'disposable-worker-guest', 'worker_network': 'none', 'host_docker_socket': False,
                      'host_home': False, 'host_source_mount': False},
        'application_tests_run': False}


def worker_help():
    return {'returncode': 0, 'stdout': (
        'docker kandev testcontainers probe\n'
        'docker kandev testcontainers capabilities\n'
        'docker kandev testcontainers preflight --source-manifest TASK_RELATIVE_JSON -- COMMAND ...\n'
        'docker kandev testcontainers manifest --include TASK_RELATIVE_PATH [--include PATH ...] -- COMMAND ...\n'
        'docker kandev testcontainers run [--source-manifest TASK_RELATIVE_JSON] [--image EXACT_REFERENCE ...] -- COMMAND ...\n'
        'docker kandev testcontainers status JOB_UUID\n'
        'docker kandev testcontainers receive JOB_UUID\n'
        'Selected inputs require exact owner, command, control/policy and file hashes; copy limit remains 1 GiB.\n'), 'stderr': ''}


class Service:
    """One broker instance; all task-facing operations require a launch lease."""
    def __init__(self, database, directory=STATE, policy_path=POLICY, docker=None):
        self.launches = Launches(database)
        self.directory, self.policy_path = Path(directory), policy_path
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock_fd = os.open(self.directory / 'supervisor.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.docker = docker or Docker()
        self.control_server = None
        self.recovered = False
        self.lock = threading.RLock()

    def runner(self):
        policy = load_policy(self.policy_path)
        return Runner(self.directory, policy, self.docker)

    def run_worker(self, runner, owner, root, cwd, command, valid, images, selection):
        return runner.run(owner, root, cwd, command, valid, images, runner.prepare, selection=selection)

    def start(self, path=CONTROL):
        service = self
        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                self.connection.settimeout(5)
                try:
                    data = self.rfile.readline(MAX_HEADER + 1)
                    require(len(data) <= MAX_HEADER, 'worker registration exceeds limit')
                    load_policy(service.policy_path)
                    peer = struct.unpack('3i', self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                    lease = service.launches.register(decode(data), peer)
                    response = {'version': 1, 'lease': lease}
                except (WorkerError, OSError, ValueError, sqlite3.Error):
                    response = {'version': 1, 'available': False}
                self.wfile.write(json.dumps(response).encode() + b'\n')
        class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
            daemon_threads = True
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        self.control_server = Server(str(path), Handler)
        os.chmod(path, 0o600)
        threading.Thread(target=self.control_server.serve_forever, daemon=True).start()
        def recover():
            try:
                self.runner().recover()
                self.recovered = True
            except (WorkerError, OSError, sqlite3.Error, subprocess.SubprocessError):
                # Unknown state is not permission to spawn or adopt resources.
                self.recovered = False
        threading.Thread(target=recover, daemon=True).start()
        def retention():
            delay = threading.Event()
            while not delay.wait(30):
                try:
                    # Retention continues even when activation is revoked.
                    # This path only removes completed, exact private records.
                    try:
                        policy = load_policy(service.policy_path)
                    except (WorkerError, OSError):
                        policy = {'retention_seconds': 86400}
                    with ADMISSION_LOCK:
                        Runner(service.directory, policy, service.docker).prune()
                except (WorkerError, OSError, ValueError):
                    pass  # Custody uncertainty never permits broader removal.
        threading.Thread(target=retention, daemon=True).start()

    def handle(self, request, root, cwd, args, peer_pid, original_peer_fd=None):
        require(peer_pid is not None, 'worker peer identity is unavailable')
        if args in (['--help'], ['help']):
            return worker_help()
        require(args and args[0] in ('probe', 'capabilities', 'preflight', 'manifest', 'run', 'status', 'receive'), 'invalid test worker operation')
        if args == ['probe']:
            try:
                policy = load_policy(self.policy_path)
            except (WorkerError, OSError):
                return {'returncode': 0, 'stdout': json.dumps({
                    'version': 1, 'installed': True, 'activated': False, 'caller_qualified': False}) + '\n', 'stderr': ''}
        else:
            policy = load_policy(self.policy_path)
        peer_fd = os.pidfd_open(peer_pid)
        try:
            peer_start = process(peer_pid)['start']
            lease_id = request.get('test_worker_lease', '')
            selected_auth = None
            def selected_provenance():
                nonlocal selected_auth
                control = self.control_hash if hasattr(self, 'control_hash') else native_file_hash(__file__)
                selected_auth = load_selected_policy(SELECTED_POLICY, self.policy_path, control)
                return {'control_sha256': control, 'policy_sha256': native_file_hash(self.policy_path),
                        'selected_policy_sha256': selected_auth}
            def valid():
                require(not select.select([peer_fd], [], [], 0)[0]
                        and process(peer_pid)['start'] == peer_start, 'worker caller disconnected')
                require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                        'native socket peer exited')
                require(load_policy(self.policy_path) == policy, 'worker policy changed during execution')
                if selected_auth is not None:
                    require(load_selected_policy(SELECTED_POLICY, self.policy_path,
                            self.control_hash if hasattr(self, 'control_hash') else native_file_hash(__file__))
                            == selected_auth, 'selected source activation changed during execution')
                result = (self.launches.verify(lease_id, root, peer_pid, original_peer_fd)
                          if original_peer_fd is not None else self.launches.verify(lease_id, root, peer_pid))
                require(original_peer_fd is None or not select.select([original_peer_fd], [], [], 0)[0],
                        'native socket peer exited during verification')
                return result
            try:
                lease = valid()
            except WorkerError:
                if args == ['probe']:
                    return {'returncode': 0, 'stdout': json.dumps({
                        'version': 1, 'installed': True, 'activated': True,
                        'caller_authenticated': False, 'launch_bound': False,
                        'caller_qualified': False, 'ready': False,
                        'reason': 'a fresh trusted provider launch is required'}) + '\n', 'stderr': ''}
                raise
            if args[0] == 'preflight':
                require(len(args) >= 5 and args[1] == '--source-manifest' and args[3] == '--',
                        'invalid worker preflight command')
                provenance = selected_provenance()
                selection = load_source_manifest(root, args[2], cwd, lease['owner'], args[4:], provenance)
                require(selection['document']['version'] == 2, 'selected source manifest requires regeneration')
                cache = selected_maven_cache(selection['document'], args[4:])
                report = worker_capabilities(self, policy, lease['owner'], provenance, True)
                report['selected_input_budget'] = selected_combined_input_budget(selection['document'], selection['identity'][3])
                report['selected_maven_cache'] = cache
                runner_preflight(policy, self.original.docker if hasattr(self, 'original') else self.docker)
                report['ready'] = bool(self.recovered and report['loaded_matches_installed'] and report['runner_contract_qualified'])
                report['application_candidate_qualified'] = False
                valid()
                return {'returncode': 0, 'stdout': json.dumps(report, sort_keys=True) + '\n', 'stderr': ''}
            if args == ['capabilities']:
                try:
                    provenance = selected_provenance()
                    selected_ready = True
                except (WorkerError, OSError):
                    provenance = {'policy_sha256': native_file_hash(self.policy_path)}
                    selected_ready = False
                report = worker_capabilities(self, policy, lease['owner'], provenance, selected_ready)
                runner_preflight(policy, self.original.docker if hasattr(self, 'original') else self.docker)
                valid()
                return {'returncode': 0, 'stdout': json.dumps(report, sort_keys=True) + '\n', 'stderr': ''}
            if args == ['probe']:
                try:
                    selected_provenance()
                    selected_ready = True
                except (WorkerError, OSError):
                    selected_ready = False
                try:
                    runner_preflight(policy, self.original.docker if hasattr(self, 'original') else self.docker)
                    runner_available = True
                except (WorkerError, OSError, ValueError, subprocess.SubprocessError):
                    runner_available = False
                return {'returncode': 0, 'stdout': json.dumps({
                    'version': 1, 'installed': True, 'activated': True, 'caller_qualified': False,
                    'caller_authenticated': True, 'launch_bound': True,
                    'ready': self.recovered and runner_available, 'owner': lease['owner'], 'runner_image': policy['runner_image'],
                    'runner_available': runner_available,
                    'capability_errors': [] if runner_available else ['TC_RUNNER_UNAVAILABLE'],
                    'network': 'none', 'selected_source_activated': selected_ready,
                    'protocol_generation': 6,
                    'selected_metadata_scope': SELECTED_SCOPE if selected_ready else None}) + '\n', 'stderr': ''}
            if args[0] == 'manifest':
                runner_preflight(policy, self.original.docker if hasattr(self, 'original') else self.docker)
                includes, index = [], 1
                while index < len(args) and args[index] != '--':
                    require(args[index] == '--include' and index + 1 < len(args), 'invalid manifest include option')
                    includes.append(args[index + 1]); index += 2
                require(index < len(args) and args[index] == '--', 'manifest requires -- followed by the exact command')
                provenance = selected_provenance()
                document = build_source_manifest(root, cwd, lease['owner'], args[index + 1:], includes, provenance)
                serialized = json.dumps(document, sort_keys=True) + '\n'
                selected_combined_input_budget(document, len(serialized.encode()))
                valid()
                return {'returncode': 0, 'stdout': serialized, 'stderr': ''}
            runner = self.runner()
            require(self.recovered, 'worker resource reconciliation is not complete')
            if args[0] in ('status', 'receive'):
                require(len(args) == 2 and ID.fullmatch(args[1]), 'invalid worker result identity')
                job_path = self.directory / (args[1] + '.json')
                job = read_record(job_path)
                require(job.get('owner') == lease['owner'], 'worker result belongs to another launch')
                if args[0] == 'status':
                    result = {key: job.get(key) for key in ('id', 'state', 'cleaned', 'source', 'created_at')}
                    return {'returncode': 0, 'stdout': json.dumps(result) + '\n', 'stderr': ''}
                result_path = self.directory / job['id'] / 'result.json'
                result = read_record(result_path, MAX_OUTPUT * 6 + MAX_HEADER)
                valid()
                return result
            images, index, selected_path = [], 1, None
            while index < len(args) and args[index] != '--':
                require(index + 1 < len(args), 'invalid worker run option')
                if args[index] == '--image':
                    images.append(args[index + 1])
                elif args[index] == '--source-manifest':
                    require(selected_path is None, 'worker selection option repeats')
                    selected_path = args[index + 1]
                else:
                    raise WorkerError('invalid worker run option')
                index += 2
            require(index < len(args) and args[index] == '--', 'worker run requires -- followed by the native command')
            command = args[index + 1:]
            selection = None
            if selected_path is not None:
                Runner.preflight(runner)
                provenance = selected_provenance()
                selection = load_source_manifest(root, selected_path, cwd, lease['owner'], command, provenance)
                require(selection['document']['version'] == 2
                        and selection['document']['metadata_scope'] == SELECTED_SCOPE,
                        'selected source manifest requires regeneration')
                selected_maven_cache(selection['document'], command)
            result = self.run_worker(runner, lease['owner'], root, cwd, command, valid, images, selection)
            valid()
            return result
        finally:
            os.close(peer_fd)


def installation_preflight():
    """Fail closed on mixed bootstrap revisions; never create worker resources."""
    try:
        policy = load_policy()
    except WorkerError:
        # The distribution's explicit disabled default is a supported state.
        if read_record(POLICY, MAX_HEADER) == {'version': 1, 'enabled': False}:
            return {'version': 1, 'enabled': False}
        raise
    control = native_file_hash(__file__)
    selected = load_selected_policy(SELECTED_POLICY, POLICY, control)
    require(policy['runner_image'] == APPROVED_RUNNER_CONTRACT['runner']['oci_index_id']
            and policy.get('runner_manifest_sha256') == APPROVED_RUNNER_CONTRACT['runner']['runner_manifest_sha256'],
            'runner contract requires independent qualification')
    return {'version': 1, 'enabled': True, 'control_sha256': control,
            'policy_sha256': native_file_hash(POLICY), 'selected_policy_sha256': selected,
            'input_accounting': SELECTED_ACCOUNTING}


def register_cli():
    """Called only by the installed guard before creating task namespaces."""
    request = {'root': sys.argv[2], 'guard_pid': int(sys.argv[3]), 'task_id': os.environ.get('KANDEV_TASK_ID', ''),
               'session_id': os.environ.get('KANDEV_SESSION_ID', ''),
               'workspace_id': os.environ.get('KANDEV_WORKSPACE_ID', '')}
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(5)
            connection.connect(CONTROL)
            connection.sendall(json.dumps(request).encode() + b'\n')
            response = bytearray()
            while b'\n' not in response and len(response) <= MAX_HEADER:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                response.extend(chunk)
        value = decode(response)
        lease = value.get('lease', '')
        if isinstance(lease, str) and ID.fullmatch(lease):
            print(lease)
    except (OSError, ValueError, WorkerError):
        pass  # Optional capability failure must not stop ordinary agents.


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'register':
        register_cli()
    elif sys.argv[1:] == ['bootstrap']:
        try:
            print(json.dumps(installation_preflight(), sort_keys=True))
        except (WorkerError, OSError, ValueError):
            print('TC_BOOTSTRAP_REVISION_MISMATCH: restore the reviewed matching worker and selected policy', file=sys.stderr)
            raise SystemExit(78) from None
    else:
        raise SystemExit(64)
