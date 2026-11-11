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
ID = re.compile(r'^[0-9a-f-]{36}$')
IMAGE = re.compile(r'^sha256:[0-9a-f]{64}$')
MAX_SOURCE = 1024 ** 3
MAX_FILES = 100000
MAX_OUTPUT = 32 * 1024 ** 2
MAX_HEADER = 16384
MAX_COMMAND = 65536
MAX_ARCHIVE = MAX_SOURCE + 64 * 1024 ** 2
MAX_LEASES = 4096
ADMISSION_LOCK = threading.RLock()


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
        if current['ppid'] <= 0 or current['ppid'] == pid:
            return result
        pid = current['ppid']
    raise WorkerError('worker process ancestry exceeds limit')


def metadata(database, root, hints=None, ancestors=None, registering=False):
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
                   e.ownership_generation,x.id AS execution_id,x.pid,x.local_pid,
                   x.status AS execution_status,x.worktree_path
            FROM task_environments e JOIN tasks t ON t.id=e.task_id
            JOIN task_sessions s ON s.task_id=t.id AND s.task_environment_id=e.id
            JOIN executors_running x ON x.task_id=t.id AND x.session_id=s.id
            WHERE e.task_dir_name=? AND t.archived_at IS NULL
              AND e.status IN ('creating','ready')
              AND s.state IN ('CREATED','STARTING','RUNNING','WAITING_FOR_INPUT')
              AND x.status IN ('starting','prepared','running','ready')
              AND (x.worktree_path=? OR substr(x.worktree_path,1,?)=?)
            ''', (root.name, str(root), len(str(root)) + 1, str(root) + '/')).fetchall()
    eligible = []
    for row in rows:
        row = dict(row)
        if os.path.normpath(row['worktree_path']) != row['worktree_path']:
            continue
        if task_hint and (row['task_id'] != task_hint or row['session_id'] != session_hint):
            continue
        if workspace_hint and row['workspace_id'] != workspace_hint:
            continue
        pids = {int(row[key] or 0) for key in ('pid', 'local_pid')} - {0}
        if ancestors is not None and pids and not pids.intersection(ancestors):
            continue
        # Missing launch PIDs are accepted only at the trusted pre-sandbox
        # registration event, with an exact native task/session pair.
        if not pids and (not registering or not task_hint or row['execution_status'] != 'starting'):
            continue
        if not row['incarnation'] or not row['execution_id']:
            continue
        eligible.append(row)
    require(len(eligible) == 1, 'worker launch is not uniquely authenticated')
    return {key: eligible[0][key] for key in (
        'task_id', 'workspace_id', 'session_id', 'incarnation', 'environment_id',
        'ownership_generation', 'execution_id')}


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
            cwd = Path(anchor['cwd']).resolve(strict=True)
            require(cwd == root or root in cwd.parents, 'worker launch escapes task root')
            chain = ancestry(anchor['pid'])
            owner = metadata(self.database, root, request, chain, registering=True)
            require(process(anchor['pid'])['start'] == anchor['start'] and not select.select([fd], [], [], 0)[0],
                    'worker launcher changed during admission')
            require(process(pid)['start'] == child['start'] and not select.select([peer_fd], [], [], 0)[0],
                    'worker registration process changed')
            require(ancestry(pid).get(guard_pid, {}).get('start') == anchor['start'],
                    'worker launcher lineage changed')
            lease_id = str(uuid.uuid4())
            lease = {'id': lease_id, 'epoch': self.epoch, 'owner': owner,
                     'root': str(root), 'root_identity': (root.stat().st_dev, root.stat().st_ino),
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

    def run(self, owner, source, cwd, argv, valid, images=(), prepare=None, guest_root=None):
        require(isinstance(argv, list) and argv and all(isinstance(v, str) and '\0' not in v for v in argv)
                and len(json.dumps(argv).encode()) <= MAX_COMMAND, 'invalid isolated worker command')
        job = self.reserve(owner)
        directory = self.ledger.directory / job['id']
        directory.mkdir(mode=0o700)
        archive = directory / 'source.tar'
        result = None
        try:
            valid()
            custody = seal_source(source, archive)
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
            unchanged = source_identity(source) == custody['identity_sha256']
            out = body[:response['stdout_bytes']].decode('utf-8', errors='replace')
            err = body[response['stdout_bytes']:].decode('utf-8', errors='replace')
            result = {'returncode': response['returncode'], 'stdout': out, 'stderr': err,
                      'worker_receipt': {'job_id': job['id'], 'source': custody,
                                         'runner_image': job['image'], 'containment': job['containment'],
                                         'command_returncode': response['returncode'],
                                         'candidate_unchanged': unchanged,
                                         'assets': job.get('assets'),
                                         'assurance': 'isolated process result; not cryptographic execution attestation'}}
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
        pinned = []
        approved = self.policy.get('approved_images', {})
        for requested in images:
            image = canonical_image(requested)
            digest = approved.get(image)
            require(isinstance(digest, str) and IMAGE.fullmatch(digest),
                    'image pin is absent from operator-reviewed policy')
            pinned.append(image if '@' in image else image + '@' + digest)
        job['requested_images'] = list(images)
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

    def handle(self, request, root, cwd, args, peer_pid):
        require(peer_pid is not None, 'worker peer identity is unavailable')
        require(args and args[0] in ('probe', 'run', 'status', 'receive'), 'invalid test worker operation')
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
            def valid():
                require(not select.select([peer_fd], [], [], 0)[0]
                        and process(peer_pid)['start'] == peer_start, 'worker caller disconnected')
                require(load_policy(self.policy_path) == policy, 'worker policy changed during execution')
                return self.launches.verify(lease_id, root, peer_pid)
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
            if args == ['probe']:
                return {'returncode': 0, 'stdout': json.dumps({
                    'version': 1, 'installed': True, 'activated': True, 'caller_qualified': False,
                    'caller_authenticated': True, 'launch_bound': True,
                    'ready': self.recovered, 'owner': lease['owner'], 'runner_image': policy['runner_image'],
                    'network': 'none'}) + '\n', 'stderr': ''}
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
            images, index = [], 1
            while index < len(args) and args[index] != '--':
                require(args[index] == '--image' and index + 1 < len(args), 'invalid worker run option')
                images.append(args[index + 1])
                index += 2
            require(index < len(args) and args[index] == '--', 'worker run requires -- followed by the native command')
            command = args[index + 1:]
            result = runner.run(lease['owner'], root, cwd, command, valid, images, runner.prepare)
            valid()
            return result
        finally:
            os.close(peer_fd)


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
    else:
        raise SystemExit(64)
