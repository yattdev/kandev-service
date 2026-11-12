"""Read-only caller-attestation/v1 candidate; not installed or a CLI executor.

Only the authenticated broker may supply the root and socket. No target IDs,
PID, namespace path, environment or message body are accepted from the caller.
"""
import copy
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import socket
import stat
import struct

VERSION = 1
NS_GET_PARENT = 0xb702
MAX_CHAIN = 128
MAX_MAP = 65536
WORKER_SHA = 'aa6e8d2236ed463ccabec7e2ea7c0bacb92f428b55cbd81921619749efc447f4'
HOST_ANCHOR = Path('/etc/kandev/caller-attestation-host-v1.json')
OWNER_KEYS = ('task_id', 'workspace_id', 'session_id', 'incarnation',
              'execution_id', 'environment_id', 'ownership_generation')
APPROVED_CONSUMER = {
    'task_id': '8096dddf-62d8-4418-b0e2-6be6229942d9',
    'session_id': 'af32a1d0-da84-453d-94ab-cb9769725719',
    'workspace_id': '25f53734-5aea-490e-b7ba-d5da6fe821dd',
    'root': '/data/tasks/8353-co-up-and-inatr_jobh9tr5',
}


class Incomplete(Exception):
    """A fixed nonsecret reason, never exception text from a kernel/provider."""


def require(value, reason):
    if not value:
        raise Incomplete(reason)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def closed_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, 'DUPLICATE_FIELD')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs)


def result(status, reason):
    return {'version': VERSION, 'status': status, 'reason': reason,
            'read_only': True, 'execution_authorized': False,
            'historical_attestation': False}


def owner_projection(lease):
    owner = {key: lease['owner'][key] for key in OWNER_KEYS}
    for key in OWNER_KEYS[:-1]:
        require(isinstance(owner[key], str) and re.fullmatch(
            r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', owner[key]), 'OWNER_SCHEMA')
    require(type(owner['ownership_generation']) is int and owner['ownership_generation'] > 0,
            'OWNER_GENERATION')
    return owner


def process_projection(record):
    value = {key: record[key] for key in ('pid', 'ppid', 'start', 'mnt', 'pidns', 'userns')}
    require(all(type(value[key]) is int and value[key] >= 0 for key in ('pid', 'ppid', 'start'))
            and value['pid'] > 0, 'PROCESS_SCHEMA')
    for key, prefix in (('mnt', 'mnt'), ('pidns', 'pid'), ('userns', 'user')):
        require(isinstance(value[key], str) and re.fullmatch(prefix + r':\[\d+\]', value[key]), 'PROCESS_SCHEMA')
    return value


def validate_map(rows):
    require(isinstance(rows, list) and 0 < len(rows) <= 340, 'MAP_UNAVAILABLE')
    inside, outside = [], []
    for row in rows:
        require(isinstance(row, list) and len(row) == 3 and all(type(x) is int for x in row), 'MAP_SCHEMA')
        a, b, count = row
        require(a >= 0 and b >= 0 and count > 0
                and a + count <= 4294967295 and b + count <= 4294967295, 'MAP_RANGE')
        inside.append((a, a + count)); outside.append((b, b + count))
    for ranges in (inside, outside):
        ranges.sort()
        require(all(ranges[i-1][1] <= ranges[i][0] for i in range(1, len(ranges))), 'MAP_OVERLAP')


def validate_chain(nodes, peer_namespace, guard_namespace, host_anchor):
    require(isinstance(host_anchor, dict), 'HOST_ANCHOR_UNAVAILABLE')
    require(isinstance(nodes, list) and 1 < len(nodes) <= MAX_CHAIN, 'NAMESPACE_CHAIN_INCOMPLETE')
    expected, seen = peer_namespace, set()
    for i, node in enumerate(nodes):
        require(set(node) == {'namespace', 'parent', 'coordinates', 'uid_map', 'gid_map'}, 'NAMESPACE_SCHEMA')
        require(type(node['namespace']) is int and node['namespace'] == expected
                and expected not in seen, 'NAMESPACE_PARENT_GAP')
        seen.add(expected)
        validate_map(node['uid_map']); validate_map(node['gid_map'])
        if i == len(nodes)-1:
            require(expected == guard_namespace == host_anchor['namespace']
                    and node['parent'] is None and node['coordinates'] == 'host-anchor',
                    'HOST_ANCHOR_MISMATCH')
        else:
            require(type(node['parent']) is int and node['coordinates'] == 'immediate-parent',
                    'MAP_COORDINATES_INCOMPLETE')
            expected = node['parent']


def inspect_registered(worker, original, root, peer_pid, peer_fd, kernel, host_anchor):
    """Read through the original registrar twice; never create/revoke a lease."""
    try:
        if not kernel.peer_alive(peer_fd):
            return result('DENIED', 'ORIGINAL_PEER_UNAVAILABLE')
        adapter = worker['RegisteredLaunches'](original.launches, WORKER_SHA)
        identifier = adapter.bind(root, peer_pid, peer_fd)
        before = copy.deepcopy(adapter.verify(identifier, root, peer_pid, peer_fd))
        owner = owner_projection(before)
        # This is a scope ceiling, never an identity source or execution grant.
        if (str(root) != APPROVED_CONSUMER['root'] or any(
                owner[key] != APPROVED_CONSUMER[key] for key in ('task_id', 'session_id', 'workspace_id'))):
            return result('DENIED', 'CONSUMER_OUTSIDE_APPROVED_SCOPE')
        try:
            chain = kernel.ancestry(peer_pid)
        except Exception:
            raise Incomplete('LAUNCH_CHAIN_UNAVAILABLE') from None
        require(0 < len(chain) <= MAX_CHAIN, 'LAUNCH_CHAIN_INCOMPLETE')
        guard = chain[before['guard_pid']]
        require(guard['start'] == before['guard_start'], 'GUARD_CHANGED')
        try:
            nodes = kernel.namespace_chain(chain, before['guard_pid'], peer_pid, host_anchor)
        except OSError:
            raise Incomplete('NAMESPACE_OBSERVATION_UNAVAILABLE') from None
        parse = lambda value: int(re.fullmatch(r'user:\[(\d+)\]', value)[1])
        validate_chain(nodes, parse(chain[peer_pid]['userns']), parse(guard['userns']), host_anchor)
        after = copy.deepcopy(adapter.verify(identifier, root, peer_pid, peer_fd))
        try:
            final_chain = kernel.ancestry(peer_pid)
        except Exception:
            raise Incomplete('LAUNCH_CHAIN_UNAVAILABLE') from None
        if before != after or not kernel.peer_alive(peer_fd) or final_chain != chain:
            return result('DENIED', 'GENERATION_OR_KERNEL_IDENTITY_CHANGED')
        require(isinstance(before['root_identity'], (list, tuple))
                and len(before['root_identity']) == 2
                and all(type(x) is int and x >= 0 for x in before['root_identity']), 'ROOT_IDENTITY_SCHEMA')
        receipt = result('OK', 'CURRENT_REGISTERED_CALLER_OBSERVED')
        receipt.update(owner=owner, root=str(root), root_identity=before['root_identity'],
            workspace_identity=before.get('workspace_identity'), observed_at_utc=kernel.observed_at(),
            launch_chain=[process_projection(chain[pid]) for pid in sorted(chain)],
            namespace_chain=nodes, host_anchor_sha256=host_anchor['sha256'],
            registered_boundary_sha256=digest({'epoch': before['epoch'], 'id': identifier,
                'guard_pid': before['guard_pid'], 'guard_start': before['guard_start'], 'owner': owner}))
        return receipt
    except Incomplete as error:
        return result('UNKNOWN', str(error))
    except Exception:
        # Includes original verifier denial, unavailable syscall and malformed
        # private producer records. Never reflect their text or partial records.
        return result('DENIED', 'REGISTERED_AUTHORITY_UNAVAILABLE')


def read_map(pid, name):
    require(name in ('uid_map', 'gid_map') and type(pid) is int and pid > 0, 'MAP_TARGET_INVALID')
    fd = os.open('/proc/%d/%s' % (pid, name), os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        raw = stream.read(MAX_MAP + 1)
    require(len(raw) <= MAX_MAP, 'MAP_LIMIT')
    try:
        rows = [list(map(int, row.split())) for row in raw.decode('ascii').splitlines()]
    except (ValueError, UnicodeError):
        raise Incomplete('MAP_SCHEMA') from None
    validate_map(rows)
    return rows


def load_host_anchor(path=HOST_ANCHOR):
    """Only an operator-published protected record can identify the host boundary.

    A task cannot submit or publish this record through the public operation.
    The publication/activation preservation gate is a separate operator action.
    """
    require(path == HOST_ANCHOR, 'HOST_ANCHOR_PATH')
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0
                and not info.st_mode & 0o022, 'HOST_ANCHOR_CUSTODY')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
                and not info.st_mode & 0o222 and info.st_size <= MAX_MAP, 'HOST_ANCHOR_CUSTODY')
        raw = stream.read(MAX_MAP + 1)
        def fingerprint(value):
            return (value.st_dev, value.st_ino, value.st_uid, value.st_gid, value.st_mode,
                    value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        require(fingerprint(os.fstat(stream.fileno())) == fingerprint(info)
                and fingerprint(path.lstat()) == fingerprint(info), 'HOST_ANCHOR_CHANGED')
    value = closed_json(raw)
    require(set(value) == {'version', 'namespace', 'boot_id', 'uid_map', 'gid_map',
                          'created_at_utc', 'approval_request_id', 'operator_uid'}, 'HOST_ANCHOR_SCHEMA')
    require(type(value['version']) is int and value['version'] == VERSION
            and type(value['namespace']) is int and value['namespace'] > 0
            and value['approval_request_id'] == 'fe41d25b-25dc-4f88-bca5-69d0f8fafcdd', 'HOST_ANCHOR_SCOPE')
    validate_map(value['uid_map']); validate_map(value['gid_map'])
    return dict(value, sha256=hashlib.sha256(raw).hexdigest())


class LinuxKernel:
    """Only self and the already verified parent chain; no discovery or setns."""
    def __init__(self, worker):
        self.worker = worker

    def peer_alive(self, fd):
        return fd is not None and not select.select([fd], [], [], 0)[0]

    def ancestry(self, pid):
        return self.worker['ancestry'](pid)

    def observed_at(self):
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def namespace_chain(self, chain, guard_pid, peer_pid, host_anchor):
        require(host_anchor is not None, 'HOST_ANCHOR_UNAVAILABLE')
        observer = os.stat('/proc/self/ns/user').st_ino
        require(observer == host_anchor['namespace'] and host_anchor['boot_id'] == self.worker['native_boot_id'](),
                'HOST_BOUNDARY_NOT_ATTESTED')
        require(host_anchor['uid_map'] == read_map(os.getpid(), 'uid_map')
                and host_anchor['gid_map'] == read_map(os.getpid(), 'gid_map'), 'HOST_MAP_CHANGED')
        parse = lambda value: int(re.fullmatch(r'user:\[(\d+)\]', value)[1])
        require(parse(chain[guard_pid]['userns']) == observer, 'GUARD_OBSERVER_NAMESPACE_CHANGED')
        current, nodes, opened = parse(chain[peer_pid]['userns']), [], []
        representatives = {parse(record['userns']): pid for pid, record in chain.items()}
        try:
            while current != observer:
                require(len(nodes) < MAX_CHAIN and current in representatives, 'NAMESPACE_REPRESENTATIVE_MISSING')
                pid = representatives[current]
                handle = os.pidfd_open(pid); opened.append(handle)
                require(self.peer_alive(handle) and self.worker['process'](pid) == chain[pid], 'NAMESPACE_PROCESS_CHANGED')
                namespace = os.open('/proc/%d/ns/user' % pid, os.O_RDONLY | os.O_CLOEXEC)
                opened.append(namespace)
                require(os.fstat(namespace).st_ino == current, 'NAMESPACE_CHANGED')
                try:
                    parent = fcntl.ioctl(namespace, NS_GET_PARENT)
                except OSError:
                    raise Incomplete('NAMESPACE_PARENT_UNAVAILABLE') from None
                opened.append(parent)
                parent_id = os.fstat(parent).st_ino
                # From a different observer namespace, proc map column two is
                # observer-relative. It is an immediate-parent map only here.
                require(parent_id == observer, 'INTERMEDIATE_MAP_COORDINATES_UNAVAILABLE')
                uid, gid = read_map(pid, 'uid_map'), read_map(pid, 'gid_map')
                require(self.peer_alive(handle) and self.worker['process'](pid) == chain[pid]
                        and uid == read_map(pid, 'uid_map') and gid == read_map(pid, 'gid_map'), 'MAP_CHANGED')
                nodes.append({'namespace': current, 'parent': parent_id,
                    'coordinates': 'immediate-parent', 'uid_map': uid, 'gid_map': gid})
                current = parent_id
            nodes.append({'namespace': observer, 'parent': None, 'coordinates': 'host-anchor',
                'uid_map': host_anchor['uid_map'], 'gid_map': host_anchor['gid_map']})
            return nodes
        finally:
            for fd in reversed(opened):
                os.close(fd)


def handle(broker, worker, root, cwd, args, stdin):
    """Candidate broker integration; upstream HMAC/root/cwd checks stay intact."""
    if args != ['inspect']:
        return {'returncode': 64, 'stdout': '', 'stderr': 'caller-attestation requires inspect\n'}
    peer_fd = None
    try:
        with socket.fromfd(stdin.stream.fileno(), socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            require(peer.getsockopt(socket.SOL_SOCKET, socket.SO_DOMAIN) == socket.AF_UNIX
                    and peer.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_STREAM,
                    'PEER_TRANSPORT')
            pid, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            peer_fd = peer.getsockopt(socket.SOL_SOCKET, 77)
        require(pid > 0 and uid == os.getuid(), 'PEER_IDENTITY')
        require(worker['native_file_hash'](worker['__file__']) == WORKER_SHA, 'WORKER_CONTROL_CHANGED')
        try:
            anchor = load_host_anchor()
        except (OSError, ValueError, Incomplete):
            anchor = None
        value = inspect_registered(worker, broker.TEST_WORKERS, root, pid, peer_fd,
                                   LinuxKernel(worker), anchor)
    except Exception:
        value = result('DENIED', 'AUTHENTICATED_TRANSPORT_UNAVAILABLE')
    finally:
        if peer_fd is not None:
            os.close(peer_fd)
    return {'returncode': 0 if value['status'] == 'OK' else 78,
            'stdout': json.dumps(value, sort_keys=True) + '\n', 'stderr': ''}


if __name__ == '__main__':
    raise SystemExit('caller-attestation is a broker module, not a standalone executor')
