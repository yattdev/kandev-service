"""Registered current-launch export and retained-root leases, version 1.

Source candidate, NOT activated. Only the existing authenticated broker may
construct Peer and call dispatch. No registration, DB, environment, process or
task-content reader lives here. Existing registrar bind/verify remain mandatory.
Lease IDs are correlation handles, not bearer credentials. Descriptors never
cross the wire. The future exact capability writer requires separate review.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import select
import socket
import stat
import struct
import time
import uuid

SCHEMA = 'registered-current-launch-v1'
PURPOSE = 'new-public-capability-directory-only'
TTL = 60
MAX_LEASES = 32
SCOPE = {
    'task_id': '8096dddf-62d8-4418-b0e2-6be6229942d9',
    'workspace_id': '25f53734-5aea-490e-b7ba-d5da6fe821dd',
    'session_id': '01ac46ab-9bbf-4bf1-8d59-c0bdc2cf50c5',
    'root': '/data/tasks/8353-co-up-and-inatr_jobh9tr5',
}
OWNER = ('task_id', 'workspace_id', 'session_id', 'execution_id', 'incarnation',
         'environment_id', 'ownership_generation')
ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')


class Denied(RuntimeError):
    """Fixed public codes only; never forward an underlying exception body."""


def require(ok, code):
    if not ok:
        raise Denied(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def alive(fd):
    return not select.select([fd], [], [], 0)[0]


@dataclass(frozen=True, repr=False)
class Peer:
    pid: int
    pidfd: int


@contextmanager
def kernel_peer(stream):
    """Original socket peer PIDFD only. No pidfd_open/numeric-PID fallback."""
    fd = None
    try:
        with socket.fromfd(stream.fileno(), socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            require(connection.getsockopt(socket.SOL_SOCKET, socket.SO_DOMAIN) == socket.AF_UNIX
                    and connection.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_STREAM,
                    'PEER_TRANSPORT_REJECTED')
            pid, uid, _ = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            require(pid > 0 and uid == os.getuid(), 'PEER_IDENTITY_REJECTED')
            fd = connection.getsockopt(socket.SOL_SOCKET, 77)  # Linux SO_PEERPIDFD
        require(alive(fd), 'PEER_DEAD')
        yield Peer(pid, fd)
    except Denied:
        raise
    except (OSError, ValueError):
        raise Denied('PEER_HANDLE_UNAVAILABLE') from None
    finally:
        if fd is not None:
            os.close(fd)


def project_owner(record):
    owner = record.get('owner')
    require(type(owner) is dict and set(OWNER) <= set(owner), 'OWNER_INCOMPLETE')
    result = {name: owner[name] for name in OWNER}
    for name in OWNER[:-1]:
        require(type(result[name]) is str and ID.fullmatch(result[name]), 'OWNER_INVALID')
    require(type(result['ownership_generation']) is int and result['ownership_generation'] > 0,
            'OWNER_GENERATION_INVALID')
    return result


def directory_identity(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_mode)


def guard_identity(record):
    values = [record.get('guard_pid'), record.get('guard_start'), record.get('pidfd')]
    require(all(type(value) is int and value >= 0 for value in values) and values[0] > 0,
            'REGISTRATION_GUARD_INVALID')
    return values


class Manager:
    """One instance per retained supervisor; never replace one with live tickets.

    registrar is the existing RegisteredLaunches adapter. Its original.lock is
    retained across authentication, root capture and all ticket transitions.
    Internal consume is NOT an RPC and accepts only a future reviewed server
    publisher, never a callback/command/path supplied by a client.
    """
    def __init__(self, registrar, scope, control_hash, clock=time.monotonic):
        require(type(scope) is dict and set(scope) == set(SCOPE), 'SCOPE_INVALID')
        require(all(type(scope[k]) is str and ID.fullmatch(scope[k]) for k in SCOPE if k != 'root'),
                'SCOPE_INVALID')
        require(type(scope['root']) is str and Path(scope['root']).is_absolute(), 'SCOPE_INVALID')
        require(type(control_hash) is str and re.fullmatch('[0-9a-f]{64}', control_hash), 'CONTROL_INVALID')
        self.registrar, self.scope, self.control_hash = registrar, dict(scope), control_hash
        self.clock, self.lock = clock, registrar.original.lock
        self.tickets, self.unknown_registrations = {}, set()
        self.closed = False
        self.cleanup_unknown = False

    def _authenticate(self, root, peer):
        require(not self.closed, 'SERVICE_CLOSED')
        require(str(root) == self.scope['root'], 'ROOT_SCOPE_REJECTED')
        require(type(peer) is Peer and type(peer.pid) is int and peer.pid > 0
                and type(peer.pidfd) is int and peer.pidfd >= 0
                and alive(peer.pidfd), 'PEER_DEAD')
        try:
            identifier = self.registrar.bind(root, peer.pid, peer.pidfd)
            record = self.registrar.verify(identifier, root, peer.pid, peer.pidfd)
        except Exception:
            raise Denied('REGISTRAR_REJECTED') from None
        owner = project_owner(record)
        require(all(owner[k] == self.scope[k] for k in self.scope if k != 'root'), 'OWNER_SCOPE_REJECTED')
        require(record.get('root') == str(root) and record.get('id') == identifier,
                'REGISTRATION_ROOT_REJECTED')
        root_identity = record.get('root_identity')
        require(type(root_identity) in (tuple, list) and len(root_identity) == 2
                and all(type(x) is int and x >= 0 for x in root_identity), 'REGISTRATION_ROOT_REJECTED')
        require(type(record.get('epoch')) is str and bool(record['epoch']), 'REGISTRATION_EPOCH_REJECTED')
        require(type(record.get('pidfd')) is int and alive(record['pidfd']) and alive(peer.pidfd),
                'REGISTRATION_REVOKED')
        # Private epoch/registration identifiers stay internal; expose only a
        # digest witness, never the original registration credential or extras.
        witness = digest({'epoch': record['epoch'], 'registration': identifier,
                          'owner': owner, 'root': str(root), 'root_identity': list(root_identity),
                          'guard': guard_identity(record)})
        return record, owner, witness

    def _fence(self, root, peer, record, owner, witness):
        current, current_owner, current_witness = self._authenticate(root, peer)
        require(current is record and current_owner == owner and current_witness == witness,
                'REGISTRATION_CHANGED')

    def _root_check(self, root, fd, expected):
        require(Path(root).resolve(strict=True) == Path(root), 'ROOT_LINK_REJECTED')
        opened, named = os.fstat(fd), Path(root).lstat()
        require(stat.S_ISDIR(opened.st_mode) and opened.st_uid == os.getuid()
                and not opened.st_mode & 0o022 and directory_identity(opened) == expected
                and directory_identity(named) == expected, 'ROOT_DESCRIPTOR_CHANGED')

    def _capture_root(self, root, record):
        require(Path(root).resolve(strict=True) == Path(root), 'ROOT_LINK_REJECTED')
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            info = os.fstat(fd)
            require((info.st_dev, info.st_ino) == tuple(record['root_identity']), 'ROOT_DESCRIPTOR_CHANGED')
            identity = directory_identity(info)
            self._root_check(root, fd, identity)
            return fd, identity
        except BaseException:
            os.close(fd)
            raise

    def _close_handles(self, ticket):
        failed = False
        for name in ('root_fd', 'guard_fd'):
            fd = ticket.pop(name, None)
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    failed = True  # Do not retry a close with uncertain effects.
        if failed:
            self.cleanup_unknown = True
            raise Denied('LEASE_HANDLE_CLEANUP_UNKNOWN')

    def collect(self):
        """Existing supervisor retention tick must call this; no new daemon."""
        with self.lock:
            self._collect()

    def _collect(self):
        now = self.clock()
        for key, ticket in list(self.tickets.items()):
            if now >= ticket['expires'] and ticket['state'] == 'ISSUED':
                ticket['state'] = 'EXPIRED'
                try:
                    self._close_handles(ticket)
                except Denied:
                    ticket['state'] = 'EXPIRED_CLEANUP_UNKNOWN'
            if now >= ticket['expires'] + TTL and ticket['state'] != 'CONSUMING':
                self._close_handles(ticket)
                del self.tickets[key]

    def _public(self, ticket):
        return {'schema': 'registered-root-provision-lease-v1', 'lease_id': ticket['id'],
                'state': ticket['state'], 'purpose': PURPOSE, 'owner': dict(ticket['owner']),
                'root': self.scope['root'], 'registration_witness_sha256': ticket['witness'],
                'root_descriptor_witness_sha256': digest(ticket['root_identity']),
                'remaining_seconds': max(0, int(ticket['expires'] - self.clock())),
                'issued_at_unix': ticket['issued_at'], 'ttl_seconds': TTL,
                'host_execution_authorized': False, 'descriptors_exported': False,
                'registration_created_or_renewed': False}

    def export(self, root, peer):
        with self.lock:
            record, owner, witness = self._authenticate(root, peer)
            fd, identity = self._capture_root(root, record)
            try:
                self._fence(root, peer, record, owner, witness)
                self._root_check(root, fd, identity)
                return {'schema': SCHEMA, 'owner': owner, 'root': str(root), 'current': True,
                        'observed_at_unix': time.time(),
                        'revocation_witness': 'existing-registrar-verified-at-export',
                        'registration_witness_sha256': witness,
                        'root_descriptor_witness_sha256': digest(identity),
                        'host_execution_authorized': False, 'registration_created_or_renewed': False}
            finally:
                os.close(fd)

    def issue(self, root, peer):
        with self.lock:
            require(callable(getattr(self.registrar.original, 'verify_retained', None)),
                    'RETAINED_REGISTRAR_API_UNAVAILABLE')
            record, owner, witness = self._authenticate(root, peer)
            self._collect()
            require(not self.cleanup_unknown, 'LEASE_HANDLE_CLEANUP_UNKNOWN')
            require(witness not in self.unknown_registrations, 'UNKNOWN_OUTCOME_NO_REPLAY')
            require(len(self.unknown_registrations) < MAX_LEASES, 'UNKNOWN_RECONCILIATION_REQUIRED')
            require(not any(t['witness'] == witness and t['state'] in ('ISSUED', 'CONSUMING')
                            for t in self.tickets.values()), 'DUPLICATE_LIVE_LEASE')
            require(len(self.tickets) < MAX_LEASES, 'LEASE_LIMIT')
            fd, identity = self._capture_root(root, record)
            guard_fd = None
            try:
                guard_fd = os.dup(record['pidfd'])
                os.set_inheritable(guard_fd, False)
                self._fence(root, peer, record, owner, witness)
                require(alive(guard_fd), 'REGISTRATION_REVOKED')
                self._root_check(root, fd, identity)
                identifier = str(uuid.uuid4())
                ticket = dict(id=identifier, record=record, owner=owner, witness=witness,
                    root_fd=fd, guard_fd=guard_fd, root_identity=identity,
                    expires=self.clock() + TTL, issued_at=time.time(), state='ISSUED')
                # No ticket is visible until all verification and retained
                # handles exist under the original registrar lock.
                self.tickets[identifier] = ticket
                fd = guard_fd = None
                return self._public(ticket)
            finally:
                for handle in (fd, guard_fd):
                    if handle is not None:
                        os.close(handle)

    def _ticket(self, identifier, root, peer):
        require(type(identifier) is str and ID.fullmatch(identifier), 'LEASE_ID_REJECTED')
        record, owner, witness = self._authenticate(root, peer)
        self._collect()
        ticket = self.tickets.get(identifier)
        require(ticket is not None and ticket['record'] is record and ticket['owner'] == owner
                and ticket['witness'] == witness, 'LEASE_NOT_OWNED')
        return ticket

    def status(self, identifier, root, peer):
        with self.lock:
            return self._public(self._ticket(identifier, root, peer))

    def release(self, identifier, root, peer):
        with self.lock:
            ticket = self._ticket(identifier, root, peer)
            require(ticket['state'] == 'ISSUED', 'LEASE_NOT_RELEASABLE')
            ticket['state'] = 'RELEASED'
            try:
                self._close_handles(ticket)
            except Denied:
                ticket['state'] = 'RELEASE_CLEANUP_UNKNOWN'
                raise
            return self._public(ticket)

    def consume(self, identifier, root, peer, trusted_publisher):
        """SERVER-ONLY hook, not dispatched by RPC. No writer installed here.

        Future publisher must be separately pinned/reviewed, new-only, bounded,
        journalled and fail unknown without automatic retry. It receives only a
        temporary duplicate FD. It must not close/reset any registrar handle.
        """
        with self.lock:
            ticket = self._ticket(identifier, root, peer)
            return self._consume(ticket, trusted_publisher)

    def consume_retained(self, identifier, trusted_publisher):
        """SERVER-ONLY operator hook; no caller PID is invented or reused.

        Uses the NEW registrar verify_retained interface and guard/root handles
        issued while the real peer was authenticated. The CLI peer may have
        exited. No public RPC dispatch reaches this method. There is no writer
        or operator credential mechanism here; exact publishers need review.
        """
        with self.lock:
            require(not self.closed and type(identifier) is str and ID.fullmatch(identifier), 'LEASE_ID_REJECTED')
            self._collect()
            ticket = self.tickets.get(identifier)
            require(ticket is not None, 'LEASE_NOT_OWNED')
            self._retained_fence(ticket)
            return self._consume(ticket, trusted_publisher)

    def _retained_fence(self, ticket):
        require(ticket['state'] in ('ISSUED', 'CONSUMING') and self.clock() < ticket['expires'],
                'LEASE_NOT_USABLE')
        root = Path(self.scope['root'])
        try:
            current = self.registrar.retained(ticket['record']['id'], root, ticket['record'],
                                              ticket['guard_fd'], ticket['root_fd'])
        except Exception:
            raise Denied('RETAINED_REGISTRAR_REJECTED') from None
        owner = project_owner(current)
        require(current is ticket['record'] and owner == ticket['owner'], 'REGISTRATION_CHANGED')
        witness = digest({'epoch': current['epoch'], 'registration': current['id'],
                          'owner': owner, 'root': str(root), 'root_identity': list(current['root_identity']),
                          'guard': guard_identity(current)})
        require(witness == ticket['witness'] and alive(ticket['guard_fd']), 'REGISTRATION_CHANGED')
        self._root_check(root, ticket['root_fd'], ticket['root_identity'])

    def _consume(self, ticket, trusted_publisher):
        """Caller holds original registrar lock for the entire fence/use/fence."""
        root = Path(self.scope['root'])
        with self.lock:
            require(ticket['state'] == 'ISSUED' and self.clock() < ticket['expires'], 'LEASE_NOT_USABLE')
            require(alive(ticket['guard_fd']), 'REGISTRATION_REVOKED')
            self._root_check(root, ticket['root_fd'], ticket['root_identity'])
            self._retained_fence(ticket)
            ticket['state'] = 'CONSUMING'
            borrowed = None
            borrowed_identity = None
            failed = False
            try:
                borrowed = os.dup(ticket['root_fd'])
                os.set_inheritable(borrowed, False)
                borrowed_identity = directory_identity(os.fstat(borrowed))
                trusted_publisher(borrowed)
                self._retained_fence(ticket)
                self._root_check(root, ticket['root_fd'], ticket['root_identity'])
                require(self.clock() < ticket['expires'] and alive(ticket['guard_fd']), 'LEASE_EXPIRED_DURING_USE')
                result = self._public(dict(ticket, state='CONSUMED'))
            except BaseException:
                failed = True
            if borrowed is not None:
                try:
                    # A faulty publisher must not cause closure of a reused,
                    # unrelated descriptor number. No automatic close retry.
                    require(directory_identity(os.fstat(borrowed)) == borrowed_identity,
                            'BORROWED_DESCRIPTOR_REPLACED')
                    os.close(borrowed)
                except (OSError, Denied):
                    failed = True
                    self.cleanup_unknown = True
            try:
                self._close_handles(ticket)
            except Denied:
                failed = True
            if failed:
                ticket['state'] = 'UNKNOWN_NO_REPLAY'
                self.unknown_registrations.add(ticket['witness'])
                raise Denied('PROVISION_OUTCOME_UNKNOWN_NO_REPLAY') from None
            ticket['state'] = 'CONSUMED'
            return result

    def close(self):
        with self.lock:
            self.closed = True
            for ticket in self.tickets.values():
                self._close_handles(ticket)
                if ticket['state'] == 'ISSUED':
                    ticket['state'] = 'CLOSED'


def dispatch(manager, root, peer, args):
    """Closed original-owner wire grammar; no IDs/paths/env supplied as identity."""
    if args == ['export']:
        return manager.export(root, peer)
    if args == ['lease']:
        return manager.issue(root, peer)
    if len(args) == 2 and args[0] in ('status', 'release'):
        return getattr(manager, args[0])(args[1], root, peer)
    raise Denied('CURRENT_LAUNCH_ARGV_REJECTED')


def attach(registrar, scope, control_hash):
    """Retain one manager on the ORIGINAL registrar; never silently hot-replace.

    A different control/scope/worker revision needs reviewed state migration and
    consumer cutover. Re-loading identical source reuses tickets and tombstones.
    """
    original = registrar.original
    with original.lock:
        existing = getattr(original, '_current_launch_provision_v1', None)
        if existing is not None:
            require(existing.control_hash == control_hash and existing.scope == dict(scope)
                    and existing.registrar.original is original
                    and existing.registrar.control_hash == registrar.control_hash,
                    'REVIEWED_MANAGER_HANDOVER_REQUIRED')
            return existing
        manager = Manager(registrar, scope, control_hash)
        original._current_launch_provision_v1 = manager
        return manager
