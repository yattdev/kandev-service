"""Ordinary Docker commands, limited to the caller's registered task resources."""
from __future__ import annotations

import hashlib
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import runpy
import select
import socket
import stat
import struct
import tempfile
from typing import Any
import uuid


# Operator-reviewed preservation bindings. These do not permit arbitrary
# volume access: the existing task token, live MAIN binding, immutable project
# claim, engine labels and retained directory identity must all agree.
PRESERVATION_SCOPE = {
    "root": "/data/tasks/feature-8241-pc-upgr_10c",
    "task": "3c2a0d34-64ad-46f6-a8db-582ce9c623c8",
    "session": "48733aaa-f324-4ba1-9d0f-cc6fecb30ce2",
    "workspace": "d35ace87-2aae-4e9c-9114-f9899af7f64b",
    "project": "kd_8241phase2_20261028",
    "logical": "phase2_ambo_20261028_db",
    "volume": "kd_8241phase2_20261028_phase2_ambo_20261028_db",
    "created": "2026-10-28T10:31:09-04:00",
    "config_hash": "af564ab8dd65b8f6c41704fd2f0068c58adcb627e09bc89139a69c0d70c8d4c3",
    "device": 66310,
    "inode": 40393626,
    "model_directory": ".tox/phase2_qa",
    "output_parent": ".tox/8241_recovery_20261030",
    # Only these existing objects may remain attached during a cold read.
    # This exception does not apply to any other preservation scope.
    "stopped_reference_containers": (
        {"id": "9617272f3a1bf8f5281a4dd8cad85e54c99d2640cc514f62cb1bb986bebb11fe",
         "name": "/kd_8241phase2_20261028-db-1", "service": "db",
         "created": "2026-11-09T15:28:29.470838188Z",
         "image": "sha256:d769e37960821dfdcf096954f6e7ac89f747e116c1bba98e48edd265dfc7deae",
         "config_hash": "65baa958e0e92ac4ec3d3aa22fcda3ec08f1005b5c03837981941100764103e6",
         "references_volume": True},
        {"id": "ed4c2d7567788683a54ddfc4582e0d824f9a0a15cec0487db0b904378a5b866d",
         "name": "/kd_8241phase2_20261028-web-1", "service": "web",
         "created": "2026-11-10T14:44:54.511342961Z",
         "image": "sha256:3939c319b2e5d51f627b0e5af4f1ab39e44e7d62bd2c956480e972c7aed639b8",
         "config_hash": "e029ae38641758443b99ce1c35d9e761ccc84b87a873ec23fcee9cdaf68a3d48",
         "references_volume": False},
    ),
}

PRESERVATION_SCOPES = (PRESERVATION_SCOPE, {
    "root": "/data/tasks/feature-8505-backend_3u2c5m5u",
    "task": "186f5591-f7fc-44e5-a41d-79d0373c08c3",
    "session": "3cabbc06-d565-43ba-a7ab-4ded188346c3",
    "workspace": "d35ace87-2aae-4e9c-9114-f9899af7f64b",
    "repository_id": "28bb119f-3284-4feb-85bc-61c78c160587",
    "source_clone": "/data/home/Code/performcoop",
    "project": "kd_a2153c9aef56546f47043f14",
    "logical": "mariadb_data",
    "volume": "kd_a2153c9aef56546f47043f14_mariadb_data",
    "created": "2026-11-03T10:18:45-05:00",
    "config_hash": "73ba6ec033d42caa19be063323fa94ca2f000678e2bc8604eb336a15225a103d",
    "model_directory": ".",
    "output_parent": ".kandev/volume-preservation-8505",
    # Only this verified owner may establish the directory pin, through inspect.
    # Preserve cannot qualify a source or replace a previously recorded pin.
    "qualify_directory_on_owner_inspect": True,
    "provenance_receipt_sha256": "f1caea2beb9a0faf83333cb0a6cc8b129a8b6b48b23b178b7826842ddca6ab64",
    "recorded_engine": "13.0.2-MariaDB-ubu2604",
})


# Executed only by a fixed Python entrypoint in the platform's pinned image.
# No caller commands, images, source paths, or environment enter this helper.
PRESERVATION_HELPER = r'''
import hashlib, json, os, pathlib, stat, sys, tarfile

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def inventory(source, expected):
    root = source.lstat()
    require(stat.S_ISDIR(root.st_mode), 'source is not a directory')
    if expected.get('qualify_directory'):
        require(expected['mode'] == 'inspect', 'only owner inspect may qualify a source directory')
    else:
        require((root.st_dev, root.st_ino) == (expected['device'], expected['inode']), 'source inode identity changed')
    rows = []
    def failed(error):
        raise ValueError('source inventory traversal failed')
    for directory, dirs, files in os.walk(source, followlinks=False, onerror=failed):
        dirs.sort(); files.sort()
        for name in ['.'] if directory == str(source) else []:
            rows.append(record(source, source))
        for name in dirs + files:
            rows.append(record(pathlib.Path(directory) / name, source))
    rows.sort(key=lambda row: row['path'])
    if expected.get('readonly_required'):
        require(all(os.statvfs(source / row['path']).f_flag & os.ST_RDONLY for row in rows),
                'source contains a writable descendant mount')
    regular = [row for row in rows if row['type'] == 'file']
    require(regular and any(row['path'] == 'ibdata1' and row['size'] > 0 for row in regular), 'source is empty or lacks retained MariaDB marker')
    fs = os.statvfs(source)
    summary = dict(device=root.st_dev, inode=root.st_ino, root_mtime_ns=root.st_mtime_ns,
                   root_ctime_ns=root.st_ctime_ns, files=len(regular),
                   directories=len(rows)-len(regular), bytes=sum(row['size'] for row in regular),
                   inventory_metadata_sha256=digest(rows), capacity_bytes=fs.f_blocks*fs.f_frsize,
                   available_bytes=fs.f_bavail*fs.f_frsize)
    return rows, summary

def record(path, source):
    s = path.lstat()
    require(s.st_dev == source.lstat().st_dev, 'source crosses a filesystem')
    require(stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode), 'source contains a link or special file')
    require(not stat.S_ISREG(s.st_mode) or s.st_nlink == 1, 'source contains a hard link')
    return dict(path=path.relative_to(source).as_posix(), type='file' if stat.S_ISREG(s.st_mode) else 'directory',
                size=s.st_size, mode=stat.S_IMODE(s.st_mode), uid=s.st_uid, gid=s.st_gid,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns, device=s.st_dev, inode=s.st_ino)

def hash_stream(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024*1024), b''):
        h.update(chunk)
    return h.hexdigest()

def create(path, cfg):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.fchown(fd, cfg['uid'], cfg['gid'])
    return os.fdopen(fd, 'wb')

class HashReader:
    def __init__(self, stream):
        self.stream = stream
        self.hash = hashlib.sha256()
    def read(self, size):
        data = self.stream.read(size)
        self.hash.update(data)
        return data

def main(cfg):
    source = pathlib.Path(cfg['source'])
    require(not cfg.get('readonly_required') or os.statvfs(source).f_flag & os.ST_RDONLY, 'source mount is not read-only')
    rows, before = inventory(source, cfg)
    if cfg['mode'] == 'inspect':
        return dict(version='task-retained-volume-preservation/v1', source=before)
    require(before['inventory_metadata_sha256'] == cfg['inventory_metadata_sha256'], 'source inventory changed since preflight')
    output = pathlib.Path(cfg['output'])
    destination = output.lstat()
    require(stat.S_ISDIR(destination.st_mode) and (destination.st_dev, destination.st_ino)
            == (cfg['output_device'], cfg['output_inode']), 'output inode identity changed')
    require(not list(output.iterdir()), 'output directory is not empty')
    fs = os.statvfs(output)
    require(fs.f_bavail*fs.f_frsize > before['bytes'] + len(rows)*4096 + 10*1024*1024, 'insufficient private archive capacity')
    archive = output / 'db_volume.tar'
    with create(archive, cfg) as stream:
        with tarfile.open(fileobj=stream, mode='w', format=tarfile.PAX_FORMAT) as tar:
            for row in rows:
                path = source / row['path']
                require(record(path, source) == {k:v for k,v in row.items() if k != 'sha256'}, 'source entry changed')
                info = tar.gettarinfo(str(path), arcname=row['path'])
                if row['type'] == 'file':
                    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                    with os.fdopen(fd, 'rb') as data:
                        s = os.fstat(data.fileno())
                        require((s.st_dev,s.st_ino,s.st_size) == (row['device'],row['inode'],row['size']), 'source entry identity changed')
                        reader = HashReader(data)
                        tar.addfile(info, reader)
                        row['sha256'] = reader.hash.hexdigest()
                else:
                    tar.addfile(info)
        stream.flush(); os.fsync(stream.fileno())
    after_rows, after = inventory(source, cfg)
    require(after['inventory_metadata_sha256'] == before['inventory_metadata_sha256'], 'source changed during preservation')
    expected = {row['path']:row for row in rows}
    seen = set()
    with tarfile.open(archive, mode='r:') as tar:
        for member in tar:
            require(member.name in expected and member.name not in seen, 'archive inventory mismatch')
            seen.add(member.name); row = expected[member.name]
            require(member.size == (row['size'] if row['type'] == 'file' else 0), 'archive size mismatch')
            require((member.uid, member.gid, member.mode) == (row['uid'], row['gid'], row['mode']), 'archive ownership or mode mismatch')
            if row['type'] == 'file':
                require(member.isfile(), 'archive entry type mismatch')
                with tar.extractfile(member) as data:
                    require(hash_stream(data) == row['sha256'], 'archive content hash mismatch')
            else:
                require(member.isdir(), 'archive entry type mismatch')
    require(seen == set(expected), 'archive is missing source entries')
    payload = (json.dumps(rows, sort_keys=True, indent=2) + '\n').encode()
    with create(output / 'inventory.json', cfg) as stream:
        stream.write(payload); stream.flush(); os.fsync(stream.fileno())
    with archive.open('rb') as stream:
        checksum = hash_stream(stream)
    receipt = dict(version='task-retained-volume-preservation/v1', verified=True, source=before,
                   source_after=after, archive_bytes=archive.stat().st_size, archive_sha256=checksum,
                   inventory_sha256=hashlib.sha256(payload).hexdigest(), verified_files=before['files'],
                   verified_file_bytes=before['bytes'])
    receipt.update(cfg.get('receipt_identity', {}))
    with create(output / 'receipt.json', cfg) as stream:
        stream.write((json.dumps(receipt, sort_keys=True, indent=2)+'\n').encode())
        stream.flush(); os.fsync(stream.fileno())
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return receipt

try:
    print(json.dumps(main(json.loads(sys.argv[1])), sort_keys=True))
except Exception as error:
    # Never emit source file contents, inventory names, or runtime tracebacks.
    print('retained-volume preservation failed: ' + (str(error) if isinstance(error, ValueError) else type(error).__name__), file=sys.stderr)
    sys.exit(78)
'''


class VolumePreservation:
    def __init__(self, operations):
        self.op = operations
        self.b = operations.b
        self.scope = None
        self.directory = None

    def require(self, condition, message):
        if not condition:
            raise self.b.BrokerError(message)

    def owner(self, volume):
        matches = [s for s in PRESERVATION_SCOPES
                   if self.op.root == Path(s['root']) and self.op.cwd == Path(s['root']) / 'performcoop'
                   and volume == s['volume']]
        self.require(len(matches) == 1,
                     'volume preservation is restricted to the reviewed task, clone and exact retained volume')
        self.scope = matches[0]
        s = self.scope
        repository = Path(s['root']) / 'performcoop'
        with self.b.sqlite3.connect(f'file:{self.b.KANDEV_DB}?mode=ro', uri=True) as con:
            row = con.execute('''SELECT t.workspace_id, s.state, e.status, e.workspace_path
                FROM tasks t JOIN task_sessions s ON s.task_id=t.id
                JOIN task_environments e ON e.id=s.task_environment_id AND e.task_id=t.id
                WHERE t.id=? AND s.id=?''', (s['task'], s['session'])).fetchone()
        self.require(row and row[0] == s['workspace'] and row[1] in self.b.ACTIVE_TASK_SESSION_STATES
                     and row[2] == 'ready' and row[3] == str(repository), 'reviewed MAIN binding is no longer active')
        if s.get('repository_id'):
            self.registered_directory(repository)
        model = self.b.load_scoped_model(self.op.root, repository / s['model_directory'], s['project'])
        self.require((model.get('volumes') or {}).get(s['logical'], {}).get('name') == volume,
                     'retained volume does not match the saved task model')
        self.require(any(m.get('type') == 'volume' and m.get('source') == s['logical']
                         and m.get('target') == '/var/lib/mysql'
                         for service in model.get('services', {}).values() for m in service.get('volumes', [])),
                     'saved model does not identify the retained database mount')

    def registered_directory(self, repository):
        s = self.scope
        common = Path(s['source_clone']) / '.git'
        with self.b.sqlite3.connect(f'file:{self.b.KANDEV_DB}?mode=ro', uri=True) as con:
            row = con.execute('''SELECT COUNT(*) FROM task_sessions ts
                JOIN tasks t ON t.id=ts.task_id AND t.archived_at IS NULL
                JOIN task_environment_repos er ON er.task_environment_id=ts.task_environment_id
                JOIN task_repositories tr ON tr.task_id=ts.task_id AND tr.repository_id=er.repository_id
                JOIN repositories r ON r.id=er.repository_id
                WHERE ts.id=? AND ts.task_id=? AND r.id=? AND r.workspace_id=? AND r.deleted_at IS NULL
                AND r.local_path=? AND er.worktree_path=? AND er.status='active' AND er.deleted_at IS NULL
                AND er.worktree_source_clone_path=? AND er.worktree_source_common_dir=?
                AND (SELECT COUNT(*) FROM task_repositories WHERE task_id=ts.task_id)=1''',
                (s['session'], s['task'], s['repository_id'], s['workspace'], s['source_clone'],
                 str(repository), s['source_clone'], str(common))).fetchone()
        self.require(row and row[0] == 1, 'reviewed original repository registration does not match')
        try:
            link = repository / '.git'
            self.require(repository.resolve(strict=True) == repository and not link.is_symlink(),
                         'reviewed repository directory is not the original registered clone')
            text = link.read_text().strip()
            self.require(text.startswith('gitdir: '), 'reviewed repository Git backlink is invalid')
            gitdir = Path(text[8:])
            self.require(gitdir.is_absolute() and gitdir.resolve(strict=True) == gitdir
                         and gitdir.parent == common / 'worktrees'
                         and (gitdir / 'gitdir').read_text().strip() == str(link)
                         and (gitdir / (gitdir / 'commondir').read_text().strip()).resolve(strict=True) == common,
                         'reviewed repository Git backlink does not match its original source')
        except OSError as exc:
            raise self.b.BrokerError('reviewed original repository directory is unavailable') from exc

    def pin_path(self):
        digest = hashlib.sha256(json.dumps(self.scope, sort_keys=True).encode()).hexdigest()
        return self.b.MODEL_DIR / 'volume-preservation' / (digest + '.json')

    def private_pin_parent(self, parent):
        self.require(parent.resolve(strict=True) == parent, 'directory pin storage traverses a symlink')
        identity = parent.lstat()
        self.require(stat.S_ISDIR(identity.st_mode) and identity.st_uid == os.getuid()
                     and stat.S_IMODE(identity.st_mode) == 0o700, 'directory pin storage is not broker-private')

    def read_pin(self):
        path = self.pin_path()
        if path.parent.exists() or path.parent.is_symlink():
            self.private_pin_parent(path.parent)
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise self.b.BrokerError('source directory pin is unavailable') from exc
        try:
            with os.fdopen(fd) as stream:
                identity = os.fstat(stream.fileno())
                self.require(stat.S_ISREG(identity.st_mode) and identity.st_uid == os.getuid()
                             and stat.S_IMODE(identity.st_mode) == 0o600 and identity.st_nlink == 1
                             and identity.st_size <= 4096, 'source directory pin is not broker-private')
                pin = json.load(stream)
            self.require(pin['version'] == 1 and pin['scope_sha256'] == path.stem and pin['volume'] == self.scope['volume']
                         and type(pin['device']) is int and pin['device'] >= 0
                         and type(pin['inode']) is int and pin['inode'] > 0, 'source directory pin identity mismatch')
            return pin
        except (ValueError, KeyError, TypeError) as exc:
            raise self.b.BrokerError('source directory pin is invalid') from exc

    def establish_pin(self, result):
        path = self.pin_path()
        source = result['source']
        pin = {'version': 1, 'scope_sha256': path.stem, 'volume': self.scope['volume'],
               'device': source['device'], 'inode': source['inode']}
        self.require(type(pin['device']) is int and pin['device'] >= 0
                     and type(pin['inode']) is int and pin['inode'] > 0, 'helper returned invalid source identity')
        path.parent.mkdir(mode=0o700, exist_ok=True)
        self.private_pin_parent(path.parent)
        temporary = path.parent / ('.' + uuid.uuid4().hex)
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'w') as stream:
                json.dump(pin, stream, sort_keys=True)
                stream.flush(); os.fsync(stream.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            temporary.unlink(missing_ok=True)
        self.require(self.read_pin() == pin, 'existing source directory pin differs; no replacement is permitted')
        self.directory = pin

    def volume(self):
        s = self.scope
        result = self.op.execute(['volume', 'inspect', s['volume']])
        self.require(result['returncode'] == 0, 'exact retained volume is absent; nothing was created')
        try:
            records = json.loads(result['stdout'])
            self.require(len(records) == 1, 'retained volume identity is ambiguous')
            info = records[0]
            mountpoint = info['Mountpoint']
            expected_labels = {'com.docker.compose.project': s['project'], 'com.docker.compose.volume': s['logical'],
                               'com.docker.compose.config-hash': s['config_hash']}
            self.require(info['Name'] == s['volume'] and info['Driver'] == 'local' and info['Scope'] == 'local'
                         and info['CreatedAt'] == s['created'] and not info.get('Options')
                         and all((info.get('Labels') or {}).get(k) == v for k,v in expected_labels.items())
                         and Path(mountpoint).is_absolute() and ',' not in mountpoint
                         and mountpoint.endswith('/volumes/' + s['volume'] + '/_data'),
                         'retained volume engine metadata does not match the reviewed identity')
        except (ValueError, KeyError, TypeError) as exc:
            raise self.b.BrokerError('retained volume engine identity is unreadable') from exc
        consumers = self.op.execute(['ps', '-aq', '--no-trunc', '--filter', 'volume=' + s['volume']])
        self.require(consumers['returncode'] == 0, 'retained volume consumers could not be verified')
        if consumers['stdout'].strip():
            info['cold_stopped_references'] = self.stopped_references(info, consumers['stdout'].split())
        return info

    def stopped_references(self, info, consumers):
        """Allow only the reviewed original, exited references; never stop them.

        Every volume recheck returns the same complete lifecycle epochs. A
        start/re-stop, replacement, extra consumer or unknown state invalidates
        the operation, even if the original container is exited again.
        """
        s = self.scope
        pins = s.get('stopped_reference_containers', ())
        self.require(pins, 'cold preservation requires an unreferenced volume, including stopped containers')
        expected = {p['id'] for p in pins if p['references_volume']}
        self.require(len(consumers) == len(expected) and set(consumers) == expected,
                     'retained volume has an unreviewed container reference')
        result = self.op.execute(['inspect', '--type', 'container', *[p['id'] for p in pins]])
        self.require(result['returncode'] == 0, 'original stopped containers could not be verified')
        try:
            rows = json.loads(result['stdout'])
            self.require(isinstance(rows, list) and len(rows) == len(pins)
                         and {r['Id'] for r in rows} == {p['id'] for p in pins},
                         'original stopped container identity is ambiguous')
            by_id = {r['Id']: r for r in rows}
            frozen = []
            for pin in pins:
                row = by_id[pin['id']]
                state, host = row['State'], row['HostConfig']
                labels = row['Config']['Labels'] or {}
                self.require(row['Name'] == pin['name'] and row['Created'] == pin['created']
                             and row['Image'] == pin['image']
                             and labels.get('com.docker.compose.project') == s['project']
                             and labels.get('com.docker.compose.service') == pin['service']
                             and labels.get('com.docker.compose.config-hash') == pin['config_hash'],
                             'original stopped container metadata differs')
                self.require(state['Status'] == 'exited' and type(state['Pid']) is int and state['Pid'] == 0
                             and all(state[k] is False for k in ('Running', 'Paused', 'Restarting', 'Dead'))
                             and isinstance(state['StartedAt'], str) and bool(state['StartedAt'])
                             and isinstance(state['FinishedAt'], str) and bool(state['FinishedAt'])
                             and type(row['RestartCount']) is int and row['RestartCount'] >= 0
                             and host['RestartPolicy']['Name'] == 'no' and host['AutoRemove'] is False,
                             'cold preservation requires both original containers stopped without auto-restart')
                mounts = [m for m in row['Mounts'] if m.get('Name') == s['volume']
                          or m.get('Source') == info['Mountpoint'] or m.get('Destination') == '/var/lib/mysql']
                if pin['references_volume']:
                    self.require(len(mounts) == 1 and mounts[0].get('Type') == 'volume'
                                 and mounts[0].get('Name') == s['volume']
                                 and mounts[0].get('Source') == info['Mountpoint']
                                 and mounts[0].get('Destination') == '/var/lib/mysql',
                                 'original database mount differs from the retained volume')
                    self.require(not host.get('PortBindings'), 'original database has published ports')
                else:
                    self.require(not mounts, 'original web container has an unexpected database mount')
                frozen.append({'id': pin['id'], 'created': row['Created'], 'image': row['Image'],
                               'service': pin['service'], 'started_at': state['StartedAt'],
                               'finished_at': state['FinishedAt'], 'restart_count': row['RestartCount'],
                               'state': 'exited'})
            return frozen
        except (KeyError, TypeError, ValueError) as exc:
            raise self.b.BrokerError('original stopped container state is unreadable') from exc

    def helper(self, image, info, mode, before=None, output=None):
        s = self.scope
        identity = self.directory or {k: s[k] for k in ('device', 'inode') if k in s}
        self.require(identity or (mode == 'inspect' and s.get('qualify_directory_on_owner_inspect')),
                     'run owner volume inspect to qualify the original source directory before preservation')
        cfg = dict(mode=mode, source='/source', **{k: identity[k] for k in ('device', 'inode') if k in identity},
                   qualify_directory=not bool(identity), uid=os.getuid(), gid=os.getgid(),
                   readonly_required=True, receipt_identity={'volume': s['volume'], 'project': s['project'],
                   'source_read_only': True, 'mountpoint_sha256': hashlib.sha256(info['Mountpoint'].encode()).hexdigest()})
        if 'cold_stopped_references' in info:
            cfg['receipt_identity']['cold_stopped_references'] = info['cold_stopped_references']
        argv = ['run', '--rm', '--name', 'kandev-volume-preserve-' + uuid.uuid4().hex,
                '--label', 'kandev.volume-preservation=v1', '--network', 'none', '--read-only',
                '--cap-drop', 'ALL', '--cap-add', 'DAC_OVERRIDE', '--security-opt', 'no-new-privileges:true',
                '--user', '0:0', '--mount', 'type=bind,source=' + info['Mountpoint'] + ',target=/source,readonly,bind-propagation=rslave']
        if output is not None:
            host = self.b.translate_to_host(output)
            self.require(',' not in str(host), 'output path cannot contain a mount delimiter')
            identity = output.lstat()
            cfg.update(output='/out', inventory_metadata_sha256=before['source']['inventory_metadata_sha256'],
                       output_device=identity.st_dev, output_inode=identity.st_ino)
            argv += ['--cap-add', 'CHOWN', '--mount', 'type=bind,source=' + str(host) + ',target=/out']
        argv += ['--entrypoint', '/usr/bin/python3', image, '-c', PRESERVATION_HELPER, json.dumps(cfg)]
        result = self.op.execute(argv)
        self.require(result['returncode'] == 0, 'read-only preservation helper failed; any partial output was retained: '
                     + result['stderr'][-512:])
        try:
            return json.loads(result['stdout'])
        except ValueError as exc:
            raise self.b.BrokerError('preservation helper returned an invalid receipt') from exc

    def handle(self, args):
        self.require((len(args) == 4 and args[:3] == ['kandev', 'volume', 'inspect'])
                     or (len(args) == 6 and args[:3] == ['kandev', 'volume', 'preserve'] and args[4] == '--output'),
                     'usage: docker kandev volume inspect <exact-volume> | preserve <exact-volume> --output <new-private-directory>')
        self.owner(args[3])
        if self.scope.get('qualify_directory_on_owner_inspect'):
            self.directory = self.read_pin()
            self.require(self.directory or args[2] == 'inspect',
                         'run owner volume inspect to qualify the original source directory before preservation')
        self.require(self.b.EXPORT_LOCK.acquire(blocking=False), 'preservation/export is busy; retry later')
        audit_id = str(uuid.uuid4())
        try:
            self.b.audit_compose(self.op.root, self.op.cwd, self.scope['project'], self.scope['project'],
                                 'volume ' + args[2], 'allow', 'preflight', audit_id=audit_id,
                                 command_class='cold-preservation')
            info = self.volume()
            platform = self.op.execute(['inspect', '--type', 'container', 'kandev', '--format', '{{.Image}}'])
            image = platform['stdout'].strip()
            self.require(platform['returncode'] == 0 and re.fullmatch(r'sha256:[0-9a-f]{64}', image),
                         'trusted platform helper image is unavailable')
            result = self.helper(image, info, 'inspect')
            if self.directory:
                self.require(all(result['source'].get(k) == self.directory[k] for k in ('device', 'inode')),
                             'source directory differs from its established owner pin')
            self.require(self.volume() == info, 'retained volume metadata/consumers changed during inspection')
            if self.scope.get('qualify_directory_on_owner_inspect') and self.directory is None:
                self.establish_pin(result)
            if args[2] == 'preserve':
                candidate = Path(args[5])
                self.require(not candidate.is_absolute() and '..' not in candidate.parts,
                             'preservation output must be relative to the reviewed clone')
                candidate = self.op.cwd / candidate
                parent = self.op.cwd / self.scope['output_parent']
                self.require(candidate.parent == parent and re.fullmatch(r'db-cold-[a-zA-Z0-9_-]{1,80}', candidate.name),
                             'preservation output must be a new db-cold-* directory in the approved recovery folder')
                self.require(parent.resolve(strict=True) == parent and not candidate.exists() and not candidate.is_symlink(),
                             'preservation output already exists or traverses a symlink')
                if self.scope.get('repository_id'):
                    identity = parent.lstat()
                    self.require(stat.S_ISDIR(identity.st_mode) and identity.st_uid == os.getuid()
                                 and stat.S_IMODE(identity.st_mode) == 0o700,
                                 'preservation output parent must be owner-private mode 0700')
                self.require(self.volume() == info, 'retained volume metadata changed during preflight')
                candidate.mkdir(mode=0o700)
                result = self.helper(image, info, 'preserve', result, candidate)
                self.require(self.volume() == info, 'retained volume metadata/consumers changed; archive is not accepted')
                result['output_directory'] = str(candidate)
            result.update(volume=args[3], project=self.scope['project'], source_read_only=True,
                          mountpoint_sha256=hashlib.sha256(info['Mountpoint'].encode()).hexdigest())
            if 'cold_stopped_references' in info:
                result.update(cold_stopped_references=info['cold_stopped_references'],
                              cold_container_epochs_unchanged=True)
            if self.scope.get('repository_id'):
                result.update(repository_id=self.scope['repository_id'], original_registered_directory_verified=True,
                              source_directory_pin_established=True,
                              recorded_engine_provenance=self.scope['recorded_engine'],
                              engine_volume_identity={k: info[k] for k in ('Name', 'Driver', 'Scope', 'CreatedAt', 'Labels')},
                              registration_sha256=self.pin_path().stem)
            self.b.audit_compose(self.op.root, self.op.cwd, self.scope['project'], self.scope['project'],
                                 'volume ' + args[2], 'allow', 'ok', audit_id=audit_id,
                                 command_class='cold-preservation')
            return {'returncode': 0, 'stdout': json.dumps(result, sort_keys=True) + '\n', 'stderr': ''}
        except self.b.BrokerError:
            self.b.audit_compose(self.op.root, self.op.cwd, self.scope['project'], self.scope['project'],
                                 'volume ' + args[2], 'deny', 'denied', audit_id=audit_id,
                                 command_class='cold-preservation')
            raise
        finally:
            self.b.EXPORT_LOCK.release()


class TaskLifecycle:
    """Read-only Coordinator metadata over the existing authenticated stream."""
    VALIDATOR_SHA256 = '6a09ebeb96429f955546cf8b30616cd287cf92fe36156ea54f7d7b843ad78a96'
    GUARD_SHA256 = '73caa9ebd359e11b1047be861de0ddb2acc456fa166c450407a64af4f840b92f'

    def __init__(self, broker, root, stdin):
        self.b, self.root, self.stdin = broker, root, stdin

    @staticmethod
    def error(code):
        error = {'code': code}
        if code == 'TASK_NOT_FOUND_OR_INACCESSIBLE':
            error['deletion_evidence'] = 'unproven'
        return {'returncode': 78, 'stdout': json.dumps({
            'schema': 'task-lifecycle/v1', 'error': error}, sort_keys=True) + '\n',
            'stderr': 'kandev-agent-docker: ' + code + '\n'}

    def peer(self):
        if self.stdin is None or not hasattr(self.stdin, 'stream'):
            raise ValueError('missing kernel peer')
        with socket.fromfd(self.stdin.stream.fileno(), socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            if (peer.getsockopt(socket.SOL_SOCKET, socket.SO_DOMAIN) != socket.AF_UNIX
                    or peer.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_STREAM):
                raise ValueError('invalid peer transport')
            pid, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if pid <= 0 or uid != os.getuid():
                raise ValueError('invalid kernel peer')
            # Bind the original connection peer; no payload PID, environment
            # identity, numeric pidfd_open fallback, or worker lease is used.
            descriptor = peer.getsockopt(socket.SOL_SOCKET, 77)  # SO_PEERPIDFD
        return pid, descriptor

    @staticmethod
    def check_peer(descriptor):
        if select.select([descriptor], [], [], 0)[0]:
            raise ValueError('original peer exited')

    @staticmethod
    def peer_identity(validator, pid):
        process = validator['process'](pid)
        exe = process['exe']
        return (process['pid'], process['start'], process['mnt'], process['pidns'],
                process['userns'], exe.st_dev, exe.st_ino)

    def caller(self, validator, pid):
        chain = validator['ancestry'](pid)
        hints, native, anchor_identity = None, None, None
        # A shared agentctl PID is not a session identity. Only the original
        # outer guard, directly launched by the trusted controller/backend,
        # supplies native IDs. Never read the socket client's environment.
        for anchor in chain.values():
            if anchor['argv'][1:3] != [b'/usr/local/bin/kandev-agent-guard', b'--']:
                continue
            controller = chain.get(anchor['ppid'])
            backend = chain.get(controller['ppid']) if controller else None
            if not controller or not backend:
                raise ValueError('native Coordinator ancestry is incomplete')
            validator['native_executable'](anchor, '/usr/bin/bash')
            validator['native_executable'](controller, '/usr/local/bin/agentctl')
            validator['native_executable'](backend, '/app/apps/backend/bin/kandev', allow_service_owner=True)
            if b'__backend' not in backend['argv'][:3]:
                raise ValueError('native Coordinator backend differs')
            broker = validator['process'](os.getpid())
            if any(record[key] != broker[key] for record in (anchor, controller, backend)
                   for key in ('mnt', 'pidns', 'userns')):
                raise ValueError('native Coordinator namespaces differ')
            if validator['native_file_hash']('/usr/local/bin/kandev-agent-guard') != self.GUARD_SHA256:
                raise ValueError('native Coordinator guard differs')
            with open('/proc/' + str(anchor['pid']) + '/environ', 'rb') as stream:
                hints = validator['native_launch_ids'](stream.read(1024 * 1024 + 1))
            native = {'execution_id': hints['execution_id'], 'controller_pid': controller['pid']}
            anchor_identity = self.peer_identity(validator, anchor['pid'])
            break
        owner = validator['metadata'](self.b.KANDEV_DB, self.root, hints, chain, native=native)
        if native is not None and owner['execution_id'] != native['execution_id']:
            raise ValueError('native Coordinator execution differs')
        coordinator = self.b.coordinator_context(self.root)
        if any(owner[k] != coordinator[k] for k in ('task_id', 'workspace_id')):
            raise ValueError('Coordinator launch differs from registration')
        if anchor_identity is not None:
            owner['_lifecycle_anchor'] = anchor_identity
        return owner

    def target(self, workspace_id, task_id):
        with self.b.kandev_db() as database:
            database.execute('BEGIN')
            row = database.execute('''
                SELECT t.id,t.workspace_id,t.workflow_id,t.workflow_step_id,
                       t.state,t.updated_at,t.archived_at,
                       EXISTS(SELECT 1 FROM task_plans p WHERE p.task_id=t.id) AS has_plan
                FROM tasks t WHERE t.id=? AND t.workspace_id=?
            ''', (task_id, workspace_id)).fetchone()
        if row is None:
            return None
        return {'schema': 'task-lifecycle/v1', 'task_id': row['id'],
                'workspace_id': row['workspace_id'], 'state': row['state'],
                'workflow_id': row['workflow_id'], 'workflow_step_id': row['workflow_step_id'],
                'updated_at': row['updated_at'], 'archived_at': row['archived_at'],
                'lifecycle': 'archived' if row['archived_at'] is not None else 'active',
                'plan': {'status': 'present' if row['has_plan'] else 'absent',
                         'code': None if row['has_plan'] else 'PLAN_NOT_FOUND'}}

    def handle(self, args):
        if len(args) != 1 or not self.b.TASK_ID_RE.fullmatch(args[0]):
            return self.error('INVALID_ARGUMENT')
        descriptor = None
        try:
            try:
                pid, descriptor = self.peer()
                self.check_peer(descriptor)
            except (OSError, ValueError, AttributeError):
                return self.error('ACCESS_DENIED')
            try:
                validator, digest = self.b.load_worker_control(Path(__file__).with_name('kandev-test-worker.py'))
                if digest != self.VALIDATOR_SHA256:
                    return self.error('METADATA_UNAVAILABLE')
            except (self.b.BrokerError, OSError, ValueError):
                return self.error('METADATA_UNAVAILABLE')
            try:
                peer = self.peer_identity(validator, pid)
                caller = self.caller(validator, pid)
            except (OSError, self.b.sqlite3.Error):
                return self.error('METADATA_UNAVAILABLE')
            except (self.b.BrokerError, RuntimeError, ValueError, KeyError):
                return self.error('ACCESS_DENIED')
            try:
                target = self.target(caller['workspace_id'], args[0])
                output = json.dumps(target, sort_keys=True) + '\n'
                if len(output.encode()) > 4096:
                    return self.error('METADATA_UNAVAILABLE')
            except (self.b.BrokerError, OSError, self.b.sqlite3.Error, ValueError, TypeError):
                return self.error('METADATA_UNAVAILABLE')
            try:
                self.check_peer(descriptor)
                if (self.caller(validator, pid) != caller or self.peer_identity(validator, pid) != peer):
                    return self.error('ACCESS_DENIED')
                self.check_peer(descriptor)
            except (OSError, self.b.sqlite3.Error):
                return self.error('METADATA_UNAVAILABLE')
            except (self.b.BrokerError, RuntimeError, ValueError, KeyError):
                return self.error('ACCESS_DENIED')
            try:
                self.b.audit_source(caller, 'task-lifecycle', target_task_id=args[0],
                                    session_id=caller['session_id'], execution_id=caller['execution_id'],
                                    result='ok' if target is not None else 'not-found-or-inaccessible')
            except (self.b.BrokerError, OSError, ValueError):
                return self.error('METADATA_UNAVAILABLE')
            try:
                self.check_peer(descriptor)
            except (OSError, ValueError):
                return self.error('ACCESS_DENIED')
            if target is None:
                return self.error('TASK_NOT_FOUND_OR_INACCESSIBLE')
            return {'returncode': 0, 'stdout': output, 'stderr': ''}
        finally:
            if descriptor is not None:
                os.close(descriptor)


def successful_build_images(broker, task_root: Path, cwd: Path) -> dict[str, dict[str, Any]]:
    """Retain successful outputs independently of the current runtime model."""
    owner = hashlib.sha256(str(task_root).encode()).hexdigest()
    clone = hashlib.sha256(str(cwd).encode()).hexdigest()
    directory = broker.MODEL_DIR / owner / "successful-builds" / clone
    paths = sorted(directory.glob("*.json"))
    if len(paths) > 64:
        raise broker.BrokerError("IMAGE_METADATA_UNAVAILABLE: successful build history exceeds limit")
    result = {}
    for path in paths:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                before = os.fstat(stream.fileno())
                if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid()
                        or before.st_mode & 0o022 or before.st_nlink != 1):
                    raise ValueError("invalid custody")
                data = stream.read(8193)
                stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
                if (len(data) > 8192 or stamp(before) != stamp(os.fstat(stream.fileno()))
                        or stamp(before) != stamp(path.stat(follow_symlinks=False))):
                    raise ValueError("unstable receipt")
            record = json.loads(data)
            project, service, image = record["project"], record["service"], record["image"]
            if (record["version"] != 1 or record["kind"] != "successful-build-output"
                    or record["task_root"] != str(task_root) or record["cwd"] != str(cwd)
                    or not isinstance(image, str) or not isinstance(project, str)
                    or not isinstance(service, str)
                    or not re.fullmatch(r"sha256:[0-9a-f]{64}", record["image_id"])
                    or image != broker.scoped_build_image(image, project, service)
                    or path.name != hashlib.sha256(image.encode()).hexdigest() + ".json"):
                raise ValueError("invalid binding")
            # History cannot outlive its immutable task/clone/project claim.
            broker.load_scoped_model(task_root, cwd, project)
            result[image] = record
        except (OSError, ValueError, KeyError, TypeError, broker.BrokerError):
            raise broker.BrokerError("IMAGE_METADATA_UNAVAILABLE: successful build receipt is invalid") from None
    return result


def _record_successful_build_output_unlocked(
    broker, task_root: Path, cwd: Path, project: str, service: str, image: str,
) -> None:
    """Called only after a real build returns zero, never by model registration."""
    broker.load_scoped_model(task_root, cwd, project)
    if image != broker.scoped_build_image(image, project, service):
        raise broker.BrokerError("successful build output must use its scoped service tag")
    code, output, _ = broker.run_command(
        [broker.DOCKER_BIN, "image", "inspect", "--format", "{{json .Id}}", image], cwd,
    )
    try:
        identity = json.loads(output)
    except (ValueError, TypeError):
        identity = None
    if code != 0 or not isinstance(identity, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", identity):
        raise broker.BrokerError("BUILD_COMPLETED_RECEIPT_UNAVAILABLE: scoped output identity unavailable")
    # Recheck the immutable claim after the engine observation.
    broker.load_scoped_model(task_root, cwd, project)
    owner = hashlib.sha256(str(task_root).encode()).hexdigest()
    clone = hashlib.sha256(str(cwd).encode()).hexdigest()
    directory = broker.MODEL_DIR / owner / "successful-builds" / clone
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / (hashlib.sha256(image.encode()).hexdigest() + ".json")
    if not path.exists() and len(list(directory.glob("*.json"))) >= 64:
        raise broker.BrokerError("BUILD_COMPLETED_RECEIPT_UNAVAILABLE: successful build history exceeds limit")
    record = {"version": 1, "kind": "successful-build-output", "task_root": str(task_root),
              "cwd": str(cwd), "project": project, "service": service, "image": image,
              "image_id": identity, "observed_at": broker.datetime.now(broker.timezone.utc).isoformat()}
    payload = json.dumps(record, sort_keys=True)
    if len(payload.encode()) > 8192:
        raise broker.BrokerError("BUILD_COMPLETED_RECEIPT_UNAVAILABLE: successful build receipt exceeds limit")
    temporary = directory / ("." + str(uuid.uuid4()))
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        temporary.unlink(missing_ok=True)


def capture_directory(broker, root, cwd):
    owner = hashlib.sha256(str(root).encode()).hexdigest()
    clone = hashlib.sha256(str(cwd).encode()).hexdigest()
    directory = broker.MODEL_DIR / owner / 'successful-builds' / clone
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


@contextlib.contextmanager
def build_receipt_lock(broker, root, cwd, image):
    directory = capture_directory(broker, root, cwd)
    path = directory / ('.lock-' + hashlib.sha256(image.encode()).hexdigest())
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022 or info.st_nlink != 1:
            raise broker.BrokerError('BUILD_CAPTURE_UNAVAILABLE: invalid receipt lock')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise broker.BrokerError('BUILD_CAPTURE_BUSY: another output operation holds this tag; do not retry automatically') from None
        yield directory
    finally:
        os.close(fd)


def record_successful_build_output(broker, task_root, cwd, project, service, image):
    # Serialize the existing standalone writer with the stricter Compose writer.
    with build_receipt_lock(broker, task_root, cwd, image):
        _record_successful_build_output_unlocked(broker, task_root, cwd, project, service, image)


def capture_json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def capture_read(broker, path, limit=131072, absent=False):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        if absent:
            return None
        raise
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid() or before.st_mode & 0o022 or before.st_nlink != 1:
            raise broker.BrokerError('BUILD_CAPTURE_UNAVAILABLE: invalid private record custody')
        value = stream.read(limit + 1)
        if len(value) > limit or stamp(before) != stamp(os.fstat(stream.fileno())) or stamp(before) != stamp(path.stat(follow_symlinks=False)):
            raise broker.BrokerError('BUILD_CAPTURE_UNAVAILABLE: unstable or oversized private record')
        return value


def capture_write(broker, path, value, expected):
    # All receipt writers use the same tag lock. CAS also detects an external
    # change; it never replaces an unexpected receipt or pending operation.
    if capture_read(broker, path, absent=True) != expected:
        raise broker.BrokerError('BUILD_CAPTURE_CONFLICT: private record changed; stop before retry')
    fd, temporary = tempfile.mkstemp(prefix='.capture-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(capture_json_bytes(value)); stream.flush(); os.fsync(stream.fileno())
        if capture_read(broker, path, absent=True) != expected:
            raise broker.BrokerError('BUILD_CAPTURE_CONFLICT: private record changed; stop before retry')
        if expected is None:
            # Atomic create-if-absent, including a writer that does not take
            # our lock. Never overwrite an existing historical receipt.
            os.link(temporary, path, follow_symlinks=False)
            Path(temporary).unlink()
        else:
            os.replace(temporary, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(temporary).unlink(missing_ok=True)


class ComposeBuildCapture:
    """Selected Compose build through a fixed native Bake executor, same scope."""
    USAGE = ('docker kandev compose-build <operation-UUID> compose --project-name <own-alias> '
             '--project-directory <cwd> -f <own-model> [-f <own-overlay>] build [--pull=false] <service>\n'
             'One local selected service and a fresh output tag. No automatic build replay.\n')
    FLAGS = {'--pull', '--pull=true', '--pull=false', '--no-cache', '--no-cache=true', '--no-cache=false'}
    NATIVE_TOOLS = {
        '/usr/libexec/docker/cli-plugins/docker-compose': 'af426722a8af5de812fcee30cc1c39f0639f5f723cbadefb25e5d4db054064cf',
        '/usr/libexec/docker/cli-plugins/docker-buildx': 'c928ca76b5f4417029086635d8aa34145e6df2c4ab4b2727c6564c51bca47bd0',
    }

    def __init__(self, operation):
        self.op, self.b = operation, operation.b

    def error(self, detail):
        raise self.b.BrokerError('BUILD_CAPTURE_UNQUALIFIED: ' + detail)

    def check_native(self):
        if self.b.COMPOSE_PLUGIN != '/usr/libexec/docker/cli-plugins/docker-compose':
            self.error('native Compose selection differs from reviewed source')
        for name, digest in self.NATIVE_TOOLS.items():
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_nlink != 1:
                    self.error('native tool custody differs from reviewed source')
                if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                    self.error('native tool differs from reviewed source')

    def compile_bake(self, config, service, model):
        def literal(value):
            if isinstance(value, str):
                return '${' not in value and '%{' not in value
            if isinstance(value, dict):
                return all(literal(k) and literal(v) for k, v in value.items())
            if isinstance(value, list):
                return all(literal(v) for v in value)
            return True
        # Bake JSON is HCL JSON. A Compose literal must never become an HCL
        # interpolation/function with client-filesystem or environment access.
        if not literal(config):
            self.error('template expressions are not supported in captured builds')
        if set(config) != {'group', 'target'} or config['group'] != {'default': {'targets': [service]}} or set(config['target']) != {service}:
            self.error('native Compose did not select exactly one build target')
        target = config['target'][service]
        allowed = {'context', 'dockerfile', 'args', 'labels', 'tags', 'target', 'platforms',
                   'pull', 'no-cache', 'network', 'shm-size', 'ulimits', 'output', 'attest'}
        build = model['services'][service]['build']
        if not isinstance(build, dict) or not isinstance(target, dict) or set(target) - allowed:
            self.error('unsupported native build configuration')
        if (target.get('tags') != [model['services'][service]['image']]
                or target.get('context') != build['context']
                or target.get('dockerfile') != build.get('dockerfile', 'Dockerfile')
                or target.get('output') != ['type=docker']):
            self.error('native build configuration changed its scoped inputs or output')
        if any(not isinstance(k, str) or not isinstance(v, str) for k, v in target.get('args', {}).items()):
            self.error('build arguments must be explicit strings')
        # No arbitrary Bake fields, inherited targets, output paths, exporters,
        # secrets, SSH, entitlements, contexts or registry push can pass here.
        return config

    def native_proof(self, path, service, image):
        self.stage = 'metadata-read'
        self.predicate = 'metadata.file-custody'
        payload = capture_read(self.b, path)
        self.stage = 'metadata-schema'
        self.predicate = 'metadata.service-binding'
        metadata = json.loads(payload)
        if not isinstance(metadata, dict) or set(metadata) - {'buildx.build.warnings'} != {service} or not isinstance(metadata[service], dict):
            self.error('native completion metadata does not match the selected service')
        result = metadata[service]
        self.predicate = 'metadata.allowed-fields'
        if set(result) - {'buildx.build.ref', 'buildx.build.provenance', 'buildx.build.warnings',
                          'containerimage.digest', 'containerimage.config.digest', 'containerimage.descriptor', 'image.name'}:
            self.error('unsupported native completion metadata fields')
        self.predicate = 'metadata.output-name'
        if 'image.name' in result and result['image.name'] not in (image, 'docker.io/library/' + image):
            self.error('native completion metadata names another output tag')
        ref = result.get('buildx.build.ref')
        output = result.get('containerimage.digest')
        config = result.get('containerimage.config.digest')
        descriptor = result.get('containerimage.descriptor')
        digest = lambda value: isinstance(value, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', value)
        media = {'application/vnd.oci.image.index.v1+json', 'application/vnd.oci.image.manifest.v1+json',
                 'application/vnd.docker.distribution.manifest.list.v2+json', 'application/vnd.docker.distribution.manifest.v2+json'}
        self.predicate = 'metadata.output-descriptor'
        if (not isinstance(ref, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[a-z0-9]{8,128}', ref)
                or not digest(output) or not isinstance(descriptor, dict)
                or descriptor.get('digest') != output or descriptor.get('mediaType') not in media
                or type(descriptor.get('size')) is not int or descriptor['size'] <= 0):
            self.error('native completion metadata lacks exact typed output descriptors')
        index = descriptor['mediaType'] in {'application/vnd.oci.image.index.v1+json', 'application/vnd.docker.distribution.manifest.list.v2+json'}
        # BuildKit's attested index exporter has no single config.digest
        # annotation, so Buildx legitimately omits this response field. Never
        # invent a config identity from the index or a model image reference.
        self.predicate = 'metadata.config-digest'
        if ('containerimage.config.digest' in result and not digest(config)) or (not index and not digest(config)):
            self.error('native completion metadata lacks a valid config descriptor')
        return {'native_ref': ref, 'output_digest': output, 'output_media_type': descriptor['mediaType'],
                'config_digest': config, 'platform_manifest_digest': None if index else output,
                'output_index_digest': output if index else None,
                'native_image_name': result.get('image.name'),
                'native_metadata_sha256': hashlib.sha256(payload).hexdigest()}

    def image_id(self, image, cwd, proof):
        self.predicate = 'image.literal-id'
        code, output, _ = self.b.run_command([self.b.DOCKER_BIN, 'image', 'inspect', '--format', '{{json .Id}}', image], cwd, timeout=30)
        identity = json.loads(output) if code == 0 else None
        if not isinstance(identity, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', identity):
            self.error('local engine did not return an exact image ID')
        if identity == proof['output_digest']:
            return identity, 'output-descriptor'
        if proof['config_digest'] is not None and identity == proof['config_digest']:
            return identity, 'config-descriptor'
        self.predicate = 'image.native-output-binding'
        self.error('local engine ID does not match the native completed output')

    def handle(self, args):
        if args == ['kandev', 'compose-build', '--help']:
            return {'returncode': 0, 'stdout': self.USAGE, 'stderr': ''}
        try:
            return self.capture(args)
        except (OSError, ValueError, KeyError, TypeError):
            self.error('invalid capture input or unavailable private state')

    def capture(self, args):
        if len(args) < 5 or args[3] != 'compose':
            self.error('usage: docker kandev compose-build <operation-UUID> compose <globals> build <flags> <service>')
        operation_id = str(uuid.UUID(args[2]))
        if operation_id != args[2]:
            self.error('operation ID must be a canonical UUID')
        self.check_native()
        root, cwd = self.op.root, self.op.cwd
        globals_, command, command_args = self.b.split_compose_args(args[3:], cwd, root)
        globals_, environment = self.b.compose_project_options(globals_, {})
        selected = [arg for arg in command_args if arg not in self.FLAGS]
        if command != 'build' or '--dry-run' in globals_ or len(selected) != 1 or selected[0].startswith('-'):
            self.error('one explicit service with pull/no-cache flags only is required')
        if 'COMPOSE_PROJECT_NAME' not in environment:
            self.error('provide the unchanged project alias explicitly with --project-name')
        directory = self.b.compose_project_directory(cwd, root, globals_)
        if directory != cwd:
            self.error('invoke from the exact unchanged project directory')
        project = self.b.scoped_project_name(root, environment, directory)
        environment = {**environment, 'COMPOSE_PROJECT_NAME': project}
        model = self.b.validate_model(self.b.compose_config(cwd, project, globals_, environment),
                                     cwd, root, self.b.translate_to_host(root), project)
        service = selected[0]
        if service not in model['services'] or not isinstance(model['services'][service].get('build'), dict):
            self.error('selected service must have an explicit local build object')
        build = model['services'][service]['build']
        if not Path(build['context']).is_absolute() or any(key.startswith('x-') for key in build):
            self.error('a local context without build extensions is required')
        host_directory = self.b.translate_to_host(directory)
        if not self.b.is_within(Path(build['context']), host_directory):
            self.error('build context must remain inside this project directory')
        self.b.require_isolated_recreate(model, command, command_args)
        image = model['services'][service]['image']
        self.b.claim_project(root, directory, project)
        model_digest = hashlib.sha256(capture_json_bytes(model)).hexdigest()
        binding = {'task_root': str(root), 'cwd': str(directory), 'project': project, 'service': service,
                   'image': image, 'operation_id': operation_id, 'model_sha256': model_digest,
                   'arguments_sha256': hashlib.sha256(capture_json_bytes(args[3:])).hexdigest()}
        with contextlib.ExitStack() as locks:
            history = locks.enter_context(build_receipt_lock(self.b, root, directory, 'compose-capture-operations'))
            attempts = history / 'attempts'; attempts.mkdir(mode=0o700, exist_ok=True)
            ledger = attempts / (operation_id + '.json')
            receipt = history / (hashlib.sha256(image.encode()).hexdigest() + '.json')
            existing = capture_read(self.b, ledger, absent=True)
            if existing is not None:
                prior = json.loads(existing)
                if prior.get('binding') != binding:
                    self.error('operation ID is already bound to different inputs')
                current = capture_read(self.b, receipt, absent=True)
                if prior.get('state') != 'succeeded' or current is None or hashlib.sha256(current).hexdigest() != prior.get('receipt_sha256'):
                    self.error('operation is pending, failed, unknown or superseded; no build replay')
                self.b.load_scoped_model(root, directory, project)
                self.b.audit_compose(root, directory, project, project, 'compose-build capture', 'allow',
                                     'replay-read:' + prior['receipt_sha256'], audit_id=operation_id, command_class='task-operation')
                return {'returncode': 0, 'stdout': json.dumps({'operation_id': operation_id, 'existing': True,
                        'receipt_sha256': prior['receipt_sha256'], 'image': image}) + '\n', 'stderr': '', 'project': project}
            if len(list(attempts.glob('*.json'))) >= 128:
                self.error('capture attempt history exceeds limit')
            locks.enter_context(build_receipt_lock(self.b, root, directory, image))
            before = capture_read(self.b, receipt, absent=True)
            if before is not None:
                successful_build_images(self.b, root, directory)
                self.error('output tag already has a receipt; a separately bound fresh tag is required')
            state = {'binding': binding, 'state': 'running'}
            self.b.audit_compose(root, directory, project, project, 'compose-build capture', 'allow', 'preflight', audit_id=operation_id, command_class='task-operation')
            capture_write(self.b, ledger, state, None)
            state_bytes = capture_json_bytes(state)
            native_succeeded = False
            self.stage = 'compile'
            try:
                with tempfile.TemporaryDirectory(prefix='compose-capture-', dir='/run/kandev-agent-docker') as temporary:
                    work = Path(temporary); normalized = work / 'compose.json'; bake = work / 'bake.json'; metadata = work / 'metadata.json'
                    normalized.write_bytes(capture_json_bytes(model)); normalized.chmod(0o600)
                    argv = self.b.compose_replay_command(project, normalized, globals_, 'build', ['--print', *command_args])
                    code, output, error = self.b.run_command([self.b.COMPOSE_PLUGIN, *argv[2:]], cwd, timeout=30, environment_overrides=environment)
                    if code != 0:
                        self.error('native Compose could not compile the scoped build')
                    config = self.compile_bake(json.loads(output), service, model)
                    bake.write_bytes(capture_json_bytes(config)); bake.chmod(0o600)
                    metadata.touch(mode=0o600)
                    self.b.save_scoped_model(root, directory, project, model)
                    self.stage = 'native-build'
                    code, output, error = self.b.run_command(['/usr/libexec/docker/cli-plugins/docker-buildx', 'bake', '--file', str(bake),
                        '--metadata-file', str(metadata), '--load', service], host_directory, timeout=self.b.COMMAND_TIMEOUT,
                        environment_overrides=environment)
                    if code != 0:
                        state.update(state='failed-or-unsettled', returncode=code)
                        capture_write(self.b, ledger, state, state_bytes)
                        self.b.audit_compose(root, directory, project, project, 'compose-build capture', 'allow', 'error', audit_id=operation_id, command_class='task-operation')
                        return {'returncode': code, 'stdout': output, 'stderr': error + '\nBUILD_CAPTURE_NOT_RECORDED: no automatic replay\n', 'project': project}
                    native_succeeded = True
                    proof = self.native_proof(metadata, service, image)
                    self.stage = 'identity'
                    identity, role = self.image_id(image, cwd, proof)
                    self.stage = 'scope-recheck'
                    self.b.load_scoped_model(root, directory, project)
                    self.stage = 'identity-recheck'
                    again, _ = self.image_id(image, cwd, proof)
                    if again != identity:
                        self.error('local output changed before receipt commit')
                    record = {'version': 1, 'kind': 'successful-build-output', 'task_root': str(root), 'cwd': str(directory),
                              'project': project, 'service': service, 'image': image, 'image_id': identity,
                              'observed_at': self.b.datetime.now(self.b.timezone.utc).isoformat(),
                              'operation_id': operation_id, 'model_sha256': model_digest, 'engine_id_role': role, **proof}
                    if len(capture_json_bytes(record)) > 8192:
                        self.error('completion receipt exceeds limit')
                    if before is None and len(list(history.glob('*.json'))) >= 64:
                        self.error('successful output history exceeds limit')
                    digest = hashlib.sha256(capture_json_bytes(record)).hexdigest()
                    self.stage = 'receipt-audit'
                    self.b.audit_compose(root, directory, project, project, 'compose-build capture', 'allow', 'receipt-ready:' + digest,
                                         audit_id=operation_id, command_class='task-operation')
                    self.stage = 'receipt-commit'
                    capture_write(self.b, receipt, record, before)
                    self.stage = 'completion-audit'
                    self.b.audit_compose(root, directory, project, project, 'compose-build capture', 'allow', 'ok:' + digest,
                                         audit_id=operation_id, command_class='task-operation')
                    state.update(state='succeeded', receipt_sha256=digest)
                    self.stage = 'ledger-commit'
                    capture_write(self.b, ledger, state, state_bytes)
                    return {'returncode': 0, 'stdout': output + '\n' + json.dumps({'operation_id': operation_id,
                            'existing': False, 'image': image, 'image_id': identity, 'receipt_sha256': digest}) + '\n',
                            'stderr': error, 'project': project}
            except (self.b.BrokerError, OSError, ValueError, KeyError, TypeError):
                # Closed stage codes retain the failing phase without persisting
                # native stdout/provenance, private exception text or payloads.
                state.update(state='completed-unqualified' if native_succeeded else 'unsettled',
                             failure_stage=self.stage)
                if native_succeeded:
                    state['native_returncode'] = 0
                if self.stage in {'metadata-read', 'metadata-schema', 'identity', 'identity-recheck'}:
                    state['failure_predicate'] = self.predicate
                # Preserve an already written ledger on an audit/commit failure.
                current = capture_read(self.b, ledger, absent=True)
                if current == state_bytes:
                    capture_write(self.b, ledger, state, state_bytes)
                try:
                    self.b.audit_compose(root, directory, project, project, 'compose-build capture', 'allow', state['state'],
                                         audit_id=operation_id, command_class='task-operation')
                except (self.b.BrokerError, OSError):
                    pass
                return {'returncode': 78, 'stdout': '', 'stderr': 'BUILD_CAPTURE_UNQUALIFIED: preserve this operation; stop before retry\n', 'project': project}


CONTAINER_METADATA_TEMPLATE = '{"Id":{{json .Id}},"Image":{{json .Image}},"ComposeProject":{{json (index .Config.Labels "com.docker.compose.project")}},"ComposeService":{{json (index .Config.Labels "com.docker.compose.service")}},"State":{"Status":{{json .State.Status}},"Running":{{json .State.Running}},"ExitCode":{{json .State.ExitCode}},"OOMKilled":{{json .State.OOMKilled}}},"HostConfig":{"NanoCpus":{{json .HostConfig.NanoCpus}},"Memory":{{json .HostConfig.Memory}},"PidsLimit":{{json (index .HostConfig "PidsLimit")}},"ReadonlyRootfs":{{json .HostConfig.ReadonlyRootfs}},"NetworkMode":{{json .HostConfig.NetworkMode}}},"Config":{"User":{{json .Config.User}}},"Networks":[{{$sep := ""}}{{range $name,$network := .NetworkSettings.Networks}}{{$sep}}{{$sep = ","}}{"Name":{{json $name}},"NetworkID":{{json $network.NetworkID}}}{{end}}],"Mounts":[{{range $i,$mount := .Mounts}}{{if $i}},{{end}}{"Type":{{json $mount.Type}},"Name":{{json (index $mount "Name")}},"Destination":{{json $mount.Destination}},"RW":{{json $mount.RW}}}{{end}}],"Ports":{{json .NetworkSettings.Ports}}}'


class CloneContainerMetadata:
    """Fixed read-only projection for one immutable registered clone/project.

    The task root authenticates the existing transport. A clone here means the
    exact canonical saved Compose cwd, not a Git top-level or a path prefix.
    Legacy task-wide inspect/lifecycle selection is deliberately unchanged.
    """
    DENIED = 'CONTAINER_METADATA_DENIED'
    FORMAT = CONTAINER_METADATA_TEMPLATE

    def __init__(self, op):
        self.op, self.b = op, op.b
        self.pins = {}
        self.directories = {}

    def require(self, condition):
        if not condition:
            raise ValueError(self.DENIED)

    @staticmethod
    def stamp(info):
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    def read(self, path, *, private=False, maximum=1048576):
        self.require(path.resolve(strict=True) == path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            self.require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                         and not before.st_mode & (0o077 if private else 0o022) and before.st_nlink == 1)
            data = stream.read(maximum + 1)
            self.require(len(data) <= maximum and self.stamp(before) == self.stamp(os.fstat(stream.fileno()))
                         == self.stamp(path.stat(follow_symlinks=False)))
        pin = (data, self.stamp(before))
        self.require(path not in self.pins or self.pins[path] == pin)
        if path not in self.pins:
            self.require(sum(len(value[0]) for value in self.pins.values()) + len(data) <= 2097152)
        self.pins[path] = pin
        return json.loads(data)

    def names(self):
        directory = self.b.MODEL_DIR / hashlib.sha256(str(self.op.root).encode()).hexdigest()
        self.require(directory.resolve(strict=True) == directory)
        paths = sorted(directory.glob('*.json'))
        self.require(len(paths) <= 128)
        return paths

    def directory(self, path, control=False):
        self.require(path.resolve(strict=True) == path)
        info = path.stat(follow_symlinks=False)
        self.require(stat.S_ISDIR(info.st_mode) and (not control or
                     info.st_uid == os.getuid() and not info.st_mode & 0o022))
        pin = (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid)
        self.require(path not in self.directories or self.directories[path] == pin)
        self.directories[path] = pin

    def scope(self, project):
        root, cwd = self.op.root, self.op.cwd
        self.require(root.resolve(strict=True) == root and cwd.resolve(strict=True) == cwd
                     and (cwd == root or root in cwd.parents))
        self.directory(root)
        self.directory(cwd)
        self.directory(self.b.MODEL_DIR, control=True)
        self.directory(self.b.MODEL_DIR / 'projects', control=True)
        self.directory(self.b.MODEL_DIR / hashlib.sha256(str(root).encode()).hexdigest(), control=True)
        self.model_names = self.names()
        path = self.b.model_path(root, project)
        self.require(path in self.model_names)
        saved = self.read(path)
        self.require(isinstance(saved, dict) and set(saved) == {'version', 'task_root', 'cwd', 'project', 'model'}
                     and type(saved['version']) is int and saved['version'] == 1
                     and saved['task_root'] == str(root) and saved['cwd'] == str(cwd)
                     and saved['project'] == project and isinstance(saved['model'], dict))
        expected = {'task_root': str(root), 'cwd': str(cwd), 'project': project}
        self.require(self.read(self.b.project_claim_path(project)) == expected)
        services = saved['model'].get('services')
        self.require(isinstance(services, dict) and 1 <= len(services) <= 16)
        self.require(all(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', name)
                         and isinstance(value, dict) for name, value in services.items()))
        # Do not inherit an ancestor registration for a mere nested cwd. If a
        # registered ancestor also covers this exact child registration, require
        # maintainer disposition instead of choosing a scope by path proximity.
        for other in self.model_names:
            record = self.read(other)
            self.require(isinstance(record, dict))
            if other != path and record.get('project') == project:
                self.require(False)  # duplicate/colliding project record
            directory = record.get('cwd')
            if not isinstance(directory, str) or record.get('task_root') != str(root):
                continue
            directory = Path(directory)
            if directory != cwd and directory in cwd.parents:
                # An ancestor record cannot grant authority; even ambiguous
                # or partially corrupt ancestor metadata fails closed here.
                self.require(False)
        return sorted(services)

    def unchanged(self):
        for path in list(self.directories):
            self.directory(path, control=path == self.b.MODEL_DIR or self.b.MODEL_DIR in path.parents)
        self.require(self.names() == self.model_names)
        for path in list(self.pins):
            self.read(path)

    def member(self, project, identity, services):
        # Only a concrete protected-record reader may admit an identity.
        self.require(False)

    def projection(self, data, project, service, identity):
        self.require(isinstance(data, dict) and set(data) == {'Id', 'Image', 'ComposeProject', 'ComposeService',
                     'State', 'HostConfig', 'Config', 'Networks', 'Mounts', 'Ports'})
        self.require(data['Id'] == identity and data['ComposeProject'] == project and data['ComposeService'] == service
                     and isinstance(data['Image'], str) and re.fullmatch(r'sha256:[0-9a-f]{64}', data['Image']))
        state, host = data['State'], data['HostConfig']
        self.require(isinstance(state, dict) and set(state) == {'Status', 'Running', 'ExitCode', 'OOMKilled'}
                     and isinstance(state['Status'], str) and len(state['Status']) <= 32
                     and type(state['Running']) is bool and type(state['ExitCode']) is int
                     and type(state['OOMKilled']) is bool)
        self.require(isinstance(host, dict) and set(host) == {'NanoCpus', 'Memory', 'PidsLimit', 'ReadonlyRootfs', 'NetworkMode'}
                     and all(type(host[k]) is int and host[k] >= 0 for k in ('NanoCpus', 'Memory'))
                     and (host['PidsLimit'] is None or type(host['PidsLimit']) is int)
                     and type(host['ReadonlyRootfs']) is bool and isinstance(host['NetworkMode'], str))
        self.require(isinstance(data['Config'], dict) and set(data['Config']) == {'User'}
                     and isinstance(data['Config']['User'], str))
        self.require(isinstance(data['Networks'], list) and len(data['Networks']) <= 64)
        for network in data['Networks']:
            self.require(isinstance(network, dict) and set(network) == {'Name', 'NetworkID'}
                         and all(isinstance(network[k], str) for k in network))
        self.require(isinstance(data['Mounts'], list) and len(data['Mounts']) <= 128)
        for mount in data['Mounts']:
            self.require(isinstance(mount, dict) and set(mount) == {'Type', 'Name', 'Destination', 'RW'}
                         and isinstance(mount['Type'], str) and isinstance(mount['Destination'], str)
                         and (mount['Name'] is None or isinstance(mount['Name'], str)) and type(mount['RW']) is bool)
        ports = data['Ports']
        self.require(ports is None or isinstance(ports, dict) and len(ports) <= 128)
        for port, bindings in (ports or {}).items():
            self.require(isinstance(port, str) and re.fullmatch(r'[0-9]{1,5}/(?:tcp|udp|sctp)', port)
                         and (bindings is None or isinstance(bindings, list) and len(bindings) <= 64))
            for binding in bindings or []:
                self.require(isinstance(binding, dict) and set(binding) == {'HostIp', 'HostPort'}
                             and all(isinstance(binding[k], str) for k in binding))

    def handle(self, args):
        try:
            self.require(len(args) == 2)
            project, identity = args
            self.require(isinstance(project, str) and self.b.COMPOSE_PROJECT_NAME_RE.fullmatch(project)
                         and isinstance(identity, str) and re.fullmatch(r'[0-9a-f]{64}', identity))
            services = self.scope(project)
            service = self.member(project, identity, services)
            self.unchanged()
            code, output, _ = self.b.run_command([
                self.b.DOCKER_BIN, 'inspect', '--type', 'container', '--format', self.FORMAT, identity,
            ], self.op.cwd, timeout=15, max_output=65536)
            self.require(code == 0 and len(output.encode()) <= 65536)
            data = self.decode(output, project, service, identity)
            serialized = json.dumps(data) + '\n'
            self.require(len(serialized.encode()) <= 65536)
            self.unchanged()
            self.b.audit_compose(self.op.root, self.op.cwd, project, project, 'clone container metadata', 'allow', 'ok',
                                 audit_id=str(uuid.uuid4()), command_class='read-only')
            self.unchanged()
            return {'returncode': 0, 'stdout': serialized, 'stderr': ''}
        except (self.b.BrokerError, OSError, ValueError, KeyError, TypeError, RuntimeError, RecursionError):
            raise self.b.BrokerError(self.DENIED) from None

    def decode(self, output, project, service, identity):
        data = json.loads(output)
        self.projection(data, project, service, identity)
        return data


class AttestedCloneContainerMetadata(CloneContainerMetadata):
    """Read identity facts from an existing private preview record, never issue one.

    Metadata authority remains the independently checked current clone/model/claim.
    This supports one active recorded target, not ordinary container provenance.
    Preview login, keys, cookies, routing and tickets are never opened or granted.
    """
    STATE = Path('/run/kandev-task-preview')
    FORMAT = '{"Metadata":' + CONTAINER_METADATA_TEMPLATE + ',"StartedAt":{{json .State.StartedAt}}}'

    def revoked(self):
        try:
            (self.STATE / 'revoked').lstat()
        except FileNotFoundError:
            return
        self.require(False)

    def attestation(self):
        self.directory(self.STATE, control=True)
        self.require(not self.STATE.stat(follow_symlinks=False).st_mode & 0o077)
        self.revoked()
        path = self.STATE / 'manifest.json'
        self.read(path, private=True, maximum=16384)
        def unique(pairs):
            self.require(len(pairs) == len(dict(pairs)))
            return dict(pairs)
        record = json.loads(self.pins[path][0], object_pairs_hook=unique)
        self.require(isinstance(record, dict))
        issued, expires = record['issued_at'], record['expires_at']
        self.require(type(issued) is int and type(expires) is int and issued > 0
                     and expires - issued == 86400 and issued <= self.b.time.time() < expires)
        for key in ('id', 'approval_id', 'environment_id', 'task_id', 'workspace_id'):
            self.require(isinstance(record[key], str) and str(uuid.UUID(record[key])) == record[key])
        self.require(isinstance(record['approval_sha256'], str)
                     and re.fullmatch(r'[0-9a-f]{64}', record['approval_sha256']))
        return record

    def member(self, project, identity, services):
        record = self.attestation()
        model = self.b.model_path(self.op.root, project)
        self.require(all(record[k] == value for k, value in {
            'task_root': str(self.op.root), 'cwd': str(self.op.cwd), 'project': project,
            'container_id': identity, 'model_path': str(model),
            'claim_path': str(self.b.project_claim_path(project)),
            'model_sha256': hashlib.sha256(self.pins[model][0]).hexdigest(),
        }.items()))
        self.require(record['service'] in services and isinstance(record['image_id'], str)
                     and re.fullmatch(r'sha256:[0-9a-f]{64}', record['image_id']))
        started = record['container_started_at']
        self.require(isinstance(started, str) and 0 < len(started) <= 64)
        stamp = self.b.datetime.fromisoformat(started.replace('Z', '+00:00'))
        self.require(stamp.tzinfo is not None and 0 < stamp.timestamp() <= self.b.time.time())
        for key in ('container_port', 'host_port'):
            self.require(type(record[key]) is int and 1 <= record[key] <= 65535)
        self.record = record
        return record['service']

    def unchanged(self):
        super().unchanged()
        self.require(self.attestation() == self.record)

    def decode(self, output, project, service, identity):
        wrapper = json.loads(output)
        self.require(isinstance(wrapper, dict) and set(wrapper) == {'Metadata', 'StartedAt'}
                     and wrapper['StartedAt'] == self.record['container_started_at'])
        data = wrapper['Metadata']
        self.projection(data, project, service, identity)
        self.require(data['Image'] == self.record['image_id'] and data['State']['Running']
                     and data['Ports'] == {str(self.record['container_port']) + '/tcp': [
                         {'HostIp': '127.0.0.1', 'HostPort': str(self.record['host_port'])}]})
        return data


class Operations:
    def __init__(self, broker, root: Path, cwd: Path, stdin=None):
        self.b, self.root, self.cwd, self.stdin = broker, root, cwd, stdin

    def execute(self, args, *, stdin=False):
        code, stdout, stderr = self.b.run_command(
            [self.b.DOCKER_BIN, *args], self.cwd,
            stdin_stream=self.stdin if stdin else None,
        )
        return {"returncode": code, "stdout": stdout, "stderr": stderr}

    def project(self, kind, alias):
        suffix = hashlib.sha256(alias.encode()).hexdigest()[:16]
        return self.b.scoped_project_name(
            self.root, {"COMPOSE_PROJECT_NAME": f"docker-{kind}-{suffix}"}, self.cwd
        )

    def models(self):
        return self.b.owned_models(self.root)

    def image(self, alias):
        matches = []
        for directory, project, model in self.models():
            for name, service in model.get("services", {}).items():
                image = service.get("image")
                aliases = [image, f"{name}:latest", service.get("x-kandev-image-alias")]
                aliases += service.get("x-kandev-image-aliases", [])
                if service.get("build") and alias in aliases:
                    if image == self.b.scoped_build_image(image, project, name):
                        matches.append(image)
        matches = sorted(set(matches))
        if len(matches) > 1:
            raise self.b.BrokerError("image alias is ambiguous; use the scoped tag shown by docker images")
        if matches:
            return matches[0]
        if alias.startswith("kd_"):
            raise self.b.BrokerError("image is outside this task's registered builds")
        return alias

    def container(self, requested):
        # Inspect exact Docker identities first; accept an alias only if it
        # identifies one container registered by this task's own saved model.
        owners = {project: model for _, project, model in self.models()}
        aliases = []
        for project, model in owners.items():
            for name, service in model.get("services", {}).items():
                if requested in {name, service.get("x-kandev-container-alias")}:
                    aliases.append((project, name))
        candidates = [requested]
        for project, service in aliases:
            code, output, _ = self.b.run_command([
                self.b.DOCKER_BIN, "ps", "-aq", "--filter", f"label=com.docker.compose.project={project}",
                "--filter", f"label=com.docker.compose.service={service}",
            ], self.cwd)
            if code == 0:
                candidates.extend(output.split())
        valid = {}
        for candidate in dict.fromkeys(candidates):
            code, output, _ = self.b.run_command([
                self.b.DOCKER_BIN, "inspect", "--type", "container", candidate,
            ], self.cwd)
            if code != 0:
                continue
            try:
                records = json.loads(output)
                info = records[0]
                labels = info["Config"]["Labels"] or {}
                project = labels.get("com.docker.compose.project")
                service = labels.get("com.docker.compose.service")
                container_id = info["Id"]
                if len(records) != 1 or not re.fullmatch(r"[0-9a-f]{64}", container_id):
                    continue
                if project in owners and service in owners[project].get("services", {}):
                    valid[container_id] = project
            except (ValueError, KeyError, IndexError, TypeError):
                continue
        if len(valid) != 1:
            raise self.b.BrokerError("container must identify one of this task's containers; use docker ps")
        return next(iter(valid.items()))

    def build_images_here(self):
        """Existing registered build ownership, restricted to this exact clone."""
        history = successful_build_images(self.b, self.root, self.cwd)
        images = {image: (record['project'], record['image_id']) for image, record in history.items()}
        for directory, project, model in self.models():
            if directory != self.cwd:
                continue
            for service, config in (model.get('services') or {}).items():
                image = config.get('image')
                if (config.get('build') and isinstance(image, str)
                        and image == self.b.scoped_build_image(image, project, service)):
                    # A current build model cannot erase a proven output pin.
                    images.setdefault(image, (project, None))
        if len(images) > 64:
            raise self.b.BrokerError('IMAGE_NOT_AUTHORIZED: too many registered build candidates')
        return images

    def image_id_metadata(self, requested, options, *, selected_tag=None):
        # A service merely citing an arbitrary host image ID is NOT ownership.
        # Resolve only local tags already covered by the existing own-build
        # admission, never inspect an unproven requested ID or a sibling clone.
        formats = [v for k, v in options if k in {'--format', '-f'}]
        permitted = {'{{.Id}}', '{{json .Id}}', '{{json .RepoTags}}',
                     '{{json .RepoDigests}}', '{{.Config.WorkingDir}}', '{{json .}}'}
        if (len(formats) > 1 or (formats and formats[0] not in permitted)
                or any(k not in {'--format', '-f', '--type'} for k, _ in options)):
            raise self.b.BrokerError('IMAGE_METADATA_FORMAT: use a supported bounded image metadata format')
        candidates = self.build_images_here()
        if selected_tag is not None:
            candidates = {tag: owner for tag, owner in candidates.items() if tag == selected_tag}
        matches = []
        for tag in sorted(candidates):
            result = self.execute(['image', 'inspect', '--format', '{{json .Id}}', tag])
            if result['returncode'] != 0:
                continue
            try:
                identity = json.loads(result['stdout'])
                if not isinstance(identity, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', identity):
                    raise ValueError('invalid local image ID')
            except (ValueError, TypeError):
                raise self.b.BrokerError('IMAGE_METADATA_UNAVAILABLE: invalid registered image identity') from None
            project, expected_id = candidates[tag]
            if requested is None and selected_tag is not None:
                requested = identity
            if identity == requested and (expected_id is None or identity == expected_id):
                matches.append(tag)
        if not matches:
            raise self.b.BrokerError('IMAGE_NOT_AUTHORIZED: ID must resolve from this clone\'s registered build tag')
        current = self.build_images_here()
        if any(current.get(tag) != candidates[tag] for tag in matches):
            raise self.b.BrokerError('IMAGE_NOT_AUTHORIZED: registered image ownership changed')
        # Fixed projection: neither image environment nor command/entrypoint
        # fields enter the broker response. Id is the literal engine ID, never
        # inferred from a config, platform, output or registry digest.
        template = ('{"Id":{{json .Id}},"RepoDigests":{{json .RepoDigests}},'
                    '"Os":{{json .Os}},"Architecture":{{json .Architecture}},'
                    '"Created":{{json .Created}},"Size":{{json .Size}},'
                    '"Config":{"WorkingDir":{{json (index .Config "WorkingDir")}}}}')
        result = self.execute(['image', 'inspect', '--format', template, requested])
        if result['returncode'] != 0:
            raise self.b.BrokerError('IMAGE_METADATA_UNAVAILABLE: admitted local image is unavailable')
        try:
            data = json.loads(result['stdout'])
            if (not isinstance(data, dict) or data.get('Id') != requested
                    or set(data) != {'Id', 'RepoDigests', 'Os', 'Architecture', 'Created', 'Size', 'Config'}
                    or not isinstance(data['Config'], dict) or set(data['Config']) != {'WorkingDir'}
                    or (data['Config']['WorkingDir'] is not None and
                        not isinstance(data['Config']['WorkingDir'], str))
                    or any(not isinstance(data[key], str) for key in ('Os', 'Architecture', 'Created'))
                    or type(data['Size']) is not int or data['Size'] < 0
                    or (data['RepoDigests'] is not None and
                        (not isinstance(data['RepoDigests'], list) or
                         any(not isinstance(value, str) for value in data['RepoDigests'])))):
                raise ValueError('image projection differs')
            # Docker omits an unset WorkingDir. Preserve its empty configured
            # value without coercing false/zero/objects or inventing runtime cwd.
            if data['Config']['WorkingDir'] is None:
                data['Config']['WorkingDir'] = ''
            data['RepoTags'] = matches
            if len(json.dumps(data).encode()) > 65536:
                raise ValueError('image projection exceeds limit')
        except (ValueError, TypeError):
            raise self.b.BrokerError('IMAGE_METADATA_UNAVAILABLE: invalid admitted image metadata') from None
        current = self.build_images_here()
        if any(current.get(tag) != candidates[tag] for tag in matches):
            raise self.b.BrokerError('IMAGE_NOT_AUTHORIZED: registered image ownership changed')
        project = candidates[matches[0]][0]
        self.b.audit_compose(self.root, self.cwd, project, project, 'image inspect', 'allow', 'ok',
                             audit_id=str(uuid.uuid4()), command_class='read-only')
        if not formats:
            output = json.dumps([data])
        elif formats[0] == '{{json .}}':
            output = json.dumps(data)
        elif formats[0] == '{{.Id}}':
            output = requested
        elif formats[0] == '{{.Config.WorkingDir}}':
            output = data['Config']['WorkingDir']
            if not isinstance(output, str):
                raise self.b.BrokerError('IMAGE_METADATA_UNAVAILABLE: invalid image working directory')
        else:
            field = formats[0][len('{{json .'):-2]
            output = json.dumps(data[field])
        return {'returncode': 0, 'stdout': output + '\n', 'stderr': ''}

    def options(self, args, values, flags):
        result, index = [], 0
        while index < len(args) and args[index].startswith("-"):
            arg = args[index]
            option, equal, value = arg.partition("=")
            if option in flags and not equal:
                result.append((option, None))
            elif option in values:
                if not equal:
                    index += 1
                    if index >= len(args):
                        raise self.b.BrokerError(f"missing Docker option value: {option}")
                    value = args[index]
                result.append((option, value))
            else:
                raise self.b.BrokerError(f"unsupported task Docker option: {option}")
            index += 1
        return result, args[index:]

    def build(self, args):
        options, tail = self.options(args, {"-t", "--tag", "-f", "--file", "--build-arg", "--target", "--platform", "--progress"}, {"--pull", "--no-cache", "--load", "-q", "--quiet"})
        if len(tail) != 1 or tail[0] == "-":
            raise self.b.BrokerError("docker build requires one local task-owned context directory")
        context = self.b.resolve_inside(tail[0], self.cwd, self.root)
        if not context.is_dir():
            raise self.b.BrokerError("Docker build context is not a directory")
        tags = [v for k, v in options if k in {"-t", "--tag"}] or ["image:latest"]
        project = self.project("build", tags[0])
        image = f"{project}_image:latest"
        files = [v for k, v in options if k in {"-f", "--file"}]
        dockerfile = self.b.resolve_inside(files[-1] if files else str(context / "Dockerfile"), self.cwd, self.root)
        argv = ["build", "--tag", image, "--file", str(self.b.translate_to_host(dockerfile))]
        for option, value in options:
            if option in {"-t", "--tag", "-f", "--file", "--load"}:
                continue
            if option == "--build-arg" and "=" not in value:
                raise self.b.BrokerError("provide Docker build arguments explicitly as KEY=value")
            argv.append(option)
            if value is not None:
                argv.append(value)
        model = {"services": {"image": {"build": {"context": str(self.b.translate_to_host(context))}, "image": image, "x-kandev-image-aliases": tags}}}
        self.b.save_scoped_model(self.root, self.cwd, project, model)
        result = self.execute([*argv, str(self.b.translate_to_host(context))])
        if result['returncode'] == 0:
            try:
                record_successful_build_output(self.b, self.root, self.cwd, project, 'image', image)
            except (self.b.BrokerError, OSError):
                result['returncode'] = 78
                result['stderr'] += '\nBUILD_COMPLETED_RECEIPT_UNAVAILABLE: build exited zero; stop before retry\n'
        result["stdout"] = f"task_image={image}\n" + result["stdout"]
        return result

    def run(self, args):
        values = {"--name", "-v", "--volume", "-p", "--publish", "-e", "--env", "-w", "--workdir", "-u", "--user", "--entrypoint", "--network", "--restart"}
        options, tail = self.options(args, values, {"-d", "--detach", "--rm", "-i", "--interactive"})
        if not tail:
            raise self.b.BrokerError("docker run requires an image")
        names = [v for k, v in options if k == "--name"]
        alias = names[-1] if names else "run-" + uuid.uuid4().hex[:12]
        if not self.b.CONTAINER_NAME_RE.fullmatch(alias):
            raise self.b.BrokerError("invalid task container name")
        project = self.project("run", alias)
        name = f"{project}-run-1"
        image = self.image(tail[0])
        model = {"services": {"run": {"image": image, "x-kandev-container-alias": alias}}, "networks": {"default": {"name": f"{project}_default"}}}
        argv = ["run", "--name", name, "--label", f"com.docker.compose.project={project}", "--label", "com.docker.compose.service=run",
                "--label", f"com.docker.compose.project.working_dir={self.b.translate_to_host(self.cwd)}"]
        volumes = {}
        use_network = True
        for option, value in options:
            if option == "--name":
                continue
            if option == "--network":
                if value not in {"bridge", "none"}:
                    raise self.b.BrokerError("docker run network must be the task bridge or none")
                use_network = value != "none"
                continue
            if option in {"-v", "--volume"}:
                parts = value.split(":")
                if len(parts) not in (2, 3) or not parts[1].startswith("/"):
                    raise self.b.BrokerError("Docker volumes require source:/container/path[:ro|rw]")
                if len(parts) == 3 and parts[2] not in {"ro", "rw"}:
                    raise self.b.BrokerError("Docker volume mode must be ro or rw")
                if "docker.sock" in parts[1] or parts[1] in {"/run", "/var/run"}:
                    raise self.b.BrokerError("Docker daemon paths are not task mounts")
                if parts[0].startswith(("/", ".")):
                    source = self.b.resolve_inside(parts[0], self.cwd, self.root)
                    parts[0] = str(self.b.translate_to_host(source))
                else:
                    if not self.b.SAFE_OUTPUT_NAME_RE.fullmatch(parts[0]):
                        raise self.b.BrokerError("invalid task volume name")
                    parts[0] = f"{project}_{parts[0]}"
                    volumes[parts[0]] = {"name": parts[0]}
                value = ":".join(parts)
            if option in {"-e", "--env"} and "=" not in value:
                raise self.b.BrokerError("provide Docker environment values explicitly as KEY=value")
            if option in {"-p", "--publish"}:
                parts = value.split(":")
                if len(parts) > 3 or (len(parts) == 3 and parts[0] != "127.0.0.1"):
                    raise self.b.BrokerError("task Docker ports publish on loopback only")
                if len(parts) < 3:
                    value = "127.0.0.1:" + value if len(parts) == 2 else "127.0.0.1::" + value
            argv.append(option)
            if value is not None:
                argv.append(value)
        if volumes:
            model["volumes"] = volumes
        self.b.save_scoped_model(self.root, self.cwd, project, model)
        if use_network:
            existing = self.b.inspect_owned_network(f"{project}_default")
            if existing is None:
                self.b.handle_network_reserve(self.root, self.cwd, ["kandev", "network", "reserve"], {"COMPOSE_PROJECT_NAME": project})
            else:
                self.b.owned_network_receipt(existing, self.root, project)
        argv += ["--network", f"{project}_default" if use_network else "none", image, *tail[1:]]
        result = self.execute(argv, stdin=any(k in {"-i", "--interactive"} for k, _ in options))
        result["stderr"] += f"task_container={name}\n"
        return result

    def handle(self, args):
        if args[:2] == ['kandev', 'container-metadata-attested']:
            return AttestedCloneContainerMetadata(self).handle(args[2:])
        resource_type = None
        if args[:2] == ['kandev', 'compose-build']:
            return ComposeBuildCapture(self).handle(args)
        if args[:2] == ['kandev', 'volume']:
            return VolumePreservation(self).handle(args)
        if len(args) == 2 and args[1] == "--help" and args[0] in {"build", "run", "ps", "images", "inspect", "logs", "exec", "start", "stop", "restart", "rm", "pull", "version"}:
            return self.execute(args)
        if args[:2] == ["buildx", "build"]:
            return self.build(args[2:])
        if args[:1] == ["build"]:
            return self.build(args[1:])
        if args[:1] == ["run"]:
            return self.run(args[1:])
        if args in ([], ["--help"], ["help"]):
            return {"returncode": 0, "stdout": "Task Docker: compose, build, buildx build, run, ps, images, inspect, logs, exec, start, stop, restart, rm, pull, version, scout. Resources are scoped automatically.\nSelected Compose completion capture: docker kandev compose-build --help\nCoordinator metadata: docker kandev task-lifecycle <task-UUID>.\n", "stderr": ""}
        if args[:1] == ["version"] or args == ["--version"]:
            return self.execute(args)
        if args[0] in {"container", "image"}:
            resource_type = args[0]
            args = args[1:]
            if not args:
                return self.handle(["--help"])
            allowed = ({'ls', 'inspect', 'pull'} if resource_type == 'image' else
                       {'ls', 'inspect', 'logs', 'exec', 'start', 'stop', 'restart', 'rm'})
            if args[0] not in allowed:
                raise self.b.BrokerError('unsupported typed Docker resource operation')
            if args[:1] == ["ls"]:
                args = ["ps" if resource_type == "container" else "images", *args[1:]]
        if args[:1] in (["ps"], ["images"]):
            options, tail = self.options(args[1:], {"--format", "--filter", "-f"}, {"-a", "--all", "-q", "--quiet", "--no-trunc", "--digests"})
            if tail:
                raise self.b.BrokerError("task Docker listings select the task's own resources")
            for key, value in options:
                if key in {"--filter", "-f"}:
                    allowed = {"status", "health", "name", "id"} if args[0] == "ps" else {"dangling"}
                    if value.split("=", 1)[0] not in allowed:
                        raise self.b.BrokerError("Docker listing filters cannot change task resource selection")
            values = [arg for k, v in options for arg in ([k] if v is None else [k, v])]
            outputs, errors, code = [], [], 0
            if args[0] == "ps":
                for _, project, _ in self.models():
                    result = self.execute(["ps", *values, "--filter", f"label=com.docker.compose.project={project}"])
                    outputs.append(result["stdout"]); errors.append(result["stderr"]); code = code or result["returncode"]
            else:
                images = sorted({s["image"] for _, _, m in self.models() for s in m.get("services", {}).values() if s.get("build") and s.get("image")})
                for image in images:
                    result = self.execute(["images", *values, image])
                    outputs.append(result["stdout"]); errors.append(result["stderr"]); code = code or result["returncode"]
            return {"returncode": code, "stdout": "".join(outputs), "stderr": "".join(errors)}
        if args[:1] == ["pull"]:
            options, tail = self.options(args[1:], {"--platform"}, {"-q", "--quiet"})
            if len(tail) != 1 or tail[0].startswith("kd_"):
                raise self.b.BrokerError("docker pull requires one registry image")
            return self.execute(["pull", *[a for k,v in options for a in ([k] if v is None else [k,v])], tail[0]])
        if args[0] in {"inspect", "logs", "exec", "start", "stop", "restart", "rm"}:
            values = {"--format", "-f", "--type"} if args[0] == "inspect" else {"--tail", "--since", "--until"} if args[0] == "logs" else {"-e", "--env", "-w", "--workdir", "-u", "--user"} if args[0] == "exec" else {"-t", "--time", "--timeout"}
            flags = {"--size", "-s"} if args[0] == "inspect" else {"--timestamps", "-t", "--details"} if args[0] == "logs" else {"-i", "--interactive", "-d", "--detach"} if args[0] == "exec" else {"-f", "--force"} if args[0] == "rm" else set()
            options, tail = self.options(args[1:], values, flags)
            if not tail or (args[0] != "exec" and len(tail) != 1):
                raise self.b.BrokerError("select one exact task-owned Docker resource")
            if args[0] == "exec" and len(tail) < 2:
                raise self.b.BrokerError("docker exec requires a command")
            options_args = [a for k,v in options for a in ([k] if v is None else [k,v])]
            if args[0] == "inspect":
                kinds = [v for k, v in options if k == '--type']
                if (len(kinds) > 1 or any(k not in {'image', 'container'} for k in kinds)
                        or (kinds and resource_type and kinds[0] != resource_type)):
                    raise self.b.BrokerError('Docker inspect resource type must match image or container')
                kind = resource_type or (kinds[0] if kinds else None)
                if kind == 'image' and re.fullmatch(r'sha256:[0-9a-f]{64}', tail[0]):
                    return self.image_id_metadata(tail[0], options)
                try:
                    if kind == 'container':
                        raise self.b.BrokerError('container inspection requires a container')
                    _, _, image = self.b.owned_build_image(self.root, self.cwd, tail[0])
                except self.b.BrokerError:
                    if kind == 'image':
                        record = successful_build_images(self.b, self.root, self.cwd).get(tail[0])
                        if record is not None:
                            return self.image_id_metadata(None, options, selected_tag=tail[0])
                        raise self.b.BrokerError('IMAGE_NOT_AUTHORIZED: select this checkout\'s registered build tag or exact local ID') from None
                else:
                    if any(k == "--type" and v != "image" for k,v in options):
                        raise self.b.BrokerError("requested resource is a task image")
                    return self.image_id_metadata(None, options, selected_tag=image)
            container_id, project = self.container(tail[0])
            for k,v in options:
                if k in {"-e", "--env"} and "=" not in v:
                    raise self.b.BrokerError("provide Docker environment values explicitly as KEY=value")
            audit_id = str(uuid.uuid4())
            self.b.audit_compose(self.root, self.cwd, project, project, "docker " + args[0], "allow", "preflight", audit_id=audit_id, command_class="read-only" if args[0] in {"inspect", "logs"} else "task-operation")
            result = self.execute([args[0], *options_args, container_id, *tail[1:]], stdin=args[0] == "exec" and any(k in {"-i", "--interactive"} for k,_ in options))
            self.b.audit_compose(self.root, self.cwd, project, project, "docker " + args[0], "allow", "ok" if result["returncode"] == 0 else "error", audit_id=audit_id, command_class="task-operation")
            return result
        raise self.b.BrokerError("unsupported task Docker command; run docker --help for available commands")


def native_module_bytes(path):
    module_fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(module_fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022
                or info.st_nlink != 1 or info.st_size > 1024 * 1024):
            raise ValueError('invalid worker module')
        source = stream.read(1024 * 1024 + 1)
    if len(source) > 1024 * 1024:
        raise ValueError('worker module exceeds limit')
    return source


def native_worker_error(error):
    # Only fixed literals may cross this boundary. Never reflect unknown
    # exception text, a rejected path/reference, process data or credentials.
    messages = {
        'worker runner image is unavailable': 'TC_RUNNER_UNAVAILABLE: exact approved runner is unavailable; platform must restore it before a job is submitted',
        'selected closure metadata budget exceeded': 'TC_INPUTS_QUOTA: selected closure including ancestors and control exceeds its entry or path budget',
        'selected source contains a private path': 'TC_INPUTS_PRIVATE: selected input includes excluded private state; choose nonsecret build inputs',
        'selected source contains private worker state': 'TC_INPUTS_PRIVATE: only the own Maven repository may be selected from worker state',
        'selected source mode is not activated': 'TC_SELECTED_NOT_ACTIVATED: the platform operator must activate the reviewed selected-source revision',
        'selected source manifest requires regeneration': 'TC_INPUTS_STALE: regenerate a selected-closure-v2 manifest for this installed revision',
        'selected source activation changed during execution': 'TC_SELECTED_REVOKED: activation changed; preserve the exact job and do not retry automatically',
        'selection manifest binding differs': 'TC_INPUTS_STALE: regenerate the own-task manifest for this exact command and installed revision',
        'selected directory membership changed': 'TC_INPUTS_STALE: a selected directory changed; regenerate the own-task manifest',
        'selected source changed or digest differs': 'TC_INPUTS_STALE: selected bytes changed; regenerate the own-task manifest',
        'selected directory changed before copy': 'TC_INPUTS_STALE: a selected directory changed; regenerate the own-task manifest',
        'selection control changed before copy': 'TC_INPUTS_STALE: the manifest changed before copy; regenerate it',
        'selected source exceeds copy limit': 'TC_INPUTS_QUOTA: selected regular bytes exceed 1 GiB; select the required build inputs within the existing limit',
        'selected combined input exceeds 1 GiB': 'TC_INPUTS_QUOTA: selected content plus serialized archive plus control exceeds 1073741824 bytes; select only required inputs within the existing limit',
        'selected Maven command requires the task-owned Maven cache': 'TC_CACHE_REQUIRED: include and qualify the own .kandev-test-worker/maven-repository; shared or host caches are not mapped',
        'worker source byte limit exceeded': 'TC_INPUTS_QUOTA: whole-root copy exceeds 1 GiB; use an owner-qualified source manifest',
        'worker candidate exceeds source limits': 'TC_INPUTS_QUOTA: whole-root census exceeds its limits; use an owner-qualified source manifest',
        'candidate metadata inventory exceeds limit': 'TC_INPUTS_QUOTA: whole-task metadata exceeds 100000 entries or 16 MiB of paths; owner must reduce its own generated inventory',
        'selected source inventory exceeds limit': 'TC_INPUTS_QUOTA: selected inventory exceeds its member or path budget',
        'selected archive member limit exceeded': 'TC_INPUTS_QUOTA: selected files and parent directories exceed the member or path budget',
        'selected directory identity or control scope differs': 'TC_INPUTS_INVALID: keep the manifest outside the selected directories and regenerate it',
        'image pin is absent from operator-reviewed policy': 'TC_IMAGE_UNAPPROVED: an exact requested image is absent from the reviewed catalogue',
        'approved image artifact preparation failed': 'TC_IMAGE_ACQUISITION_FAILED: approved-image preparation failed; retain the exact worker journal for maintenance; no test pass or automatic retry',
        'worker resource reconciliation is not complete': 'TC_RECOVERY_PENDING: worker resource reconciliation is incomplete; do not retry a job',
    }
    return messages.get(str(error), 'native test worker admission failed; no automatic retry')


def native_worker(broker, root, cwd, args, stdin, registered=False):
    """Versioned compatibility dispatch through the existing authenticated socket."""
    peer_fd = None
    try:
        if stdin is None or not hasattr(stdin, 'stream'):
            raise ValueError('missing kernel peer')
        with socket.fromfd(stdin.stream.fileno(), socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            if (peer.getsockopt(socket.SOL_SOCKET, socket.SO_DOMAIN) != socket.AF_UNIX
                    or peer.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_STREAM):
                raise ValueError('invalid peer transport')
            pid, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            # Linux SO_PEERPIDFD binds the socket's original peer, including
            # when its numeric PID has since been reused. No numeric fallback.
            peer_fd = peer.getsockopt(socket.SOL_SOCKET, 77)
        if pid <= 0 or uid != os.getuid():
            raise ValueError('invalid kernel peer')
        if select.select([peer_fd], [], [], 0)[0]:
            raise ValueError('original peer exited')
        original = broker.TEST_WORKERS
        if original is None:
            raise ValueError('worker service unavailable')
        cache_key = '_registered_admission_v6' if registered else '_native_admission_v6'
        path = Path(__file__).with_name('kandev-test-worker.py')
        try:
            source = native_module_bytes(path)
        except Exception:
            with original.lock:
                adapters = {id(value): value for name, value in vars(original).items()
                            if name == cache_key or name.startswith(cache_key + '_')}
                for adapter in adapters.values():
                    adapter.reject(root, pid, peer_fd)
            raise
        digest = hashlib.sha256(source).hexdigest()
        with original.lock:
            adapter = getattr(original, cache_key, None)
            # Revisions are distinct supported adapter slots over the SAME
            # registrar/supervisor. Never clear or rewrite an existing adapter.
            # In-flight old calls keep their own reference and fail closed on
            # policy/control drift; no provider or caller identity is replaced.
            revision_key = cache_key + '_' + digest
            if adapter is None or adapter.control_hash != digest:
                adapter = getattr(original, revision_key, None)
            if adapter is None:
                if sum(name.startswith(cache_key + '_') for name in vars(original)) >= 8:
                    raise ValueError('worker revision retention limit reached')
                module = {'__file__': str(path), '__name__': 'kandev_native_admission_v6'}
                exec(compile(source, str(path), 'exec'), module)
                module['load_selected_policy'](module['SELECTED_POLICY'], original.policy_path, digest)
                adapter = module['ExistingRegisteredService' if registered else 'ExistingNativeService'](original, broker.KANDEV_DB, digest, protocol_generation=6)
                setattr(original, revision_key, adapter)
            if adapter.control_hash != digest:
                raise ValueError('cached worker revision differs')
        return adapter.handle(root, cwd, args, pid, peer_fd)
    except Exception as error:
        # Never reflect process environments, source paths, socket details or
        # rejected record content. No failed/unknown job is retried here.
        raise broker.BrokerError(native_worker_error(error)) from None
    finally:
        if peer_fd is not None:
            os.close(peer_fd)


def handle(broker, root, cwd, args, stdin=None):
    if args[:2] == ['kandev', 'task-lifecycle']:
        return TaskLifecycle(broker, root, stdin).handle(args[2:])
    if args[:1] in (['kandev-worker-v6'], ['kandev-worker-v6-registered']):
        return native_worker(broker, root, cwd, args[1:], stdin, registered=args[0] == 'kandev-worker-v6-registered')
    operations = Operations(broker, root, cwd, stdin)
    operations.original_prefix = args[:1]
    return operations.handle(args)
