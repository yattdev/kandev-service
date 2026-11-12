"""Finite read-only activation admission for exact-byte description transport.

This implements assessment and a durable exclusive journal, not a lifecycle
adapter. There is no apply/signal/restart/rollback side-effect path. The complete
proposed transaction is returned with explicit unsatisfied preservation gates.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    'backend': '6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b',
    'agentctl': '933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917',
    'broker': '27b2cf41d0843a97cc50d7bbb34b234b7f4b1b603c6c9cd5a7c5f5983a5a8a20',
    'worker6': 'aa6e8d2236ed463ccabec7e2ea7c0bacb92f428b55cbd81921619749efc447f4',
    'transport6': '80a9ff043b773ccd33dbda964ba84cdc4660a1841612e7d84c7d64597740bcec',
    'client6': 'fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133',
    'base_policy': '4655089a4c82325ce3341f6a65e32e9de991cd8381a5d02060d08cdce25a18c2',
    'activation6': '19ce663f862a3fc916770b7edb14b00c59af94a25c19df8ec41956ccb79e9be7',
}
SOURCE = {
    'scripts/kandev-agent-docker-broker': '740e2a3f826d90ac24e34fbb4a1d330d8d53d717059a61410b906fde0a57f70a',
    'docs/capability-provisioning-03a65ae7/description-http.patch.txt':
        '3b735fba222afa13dc0ed25eb4d8d8c6761e5d293050c53bac635cbf7f1d6401',
}
SOURCE_COMMITS = {
    'scripts/kandev-agent-docker-broker': '89c8cee4b51dfe02543175a505638970da803e0f',
    'docs/capability-provisioning-03a65ae7/description-http.patch.txt':
        'f325bb9018de12fd35317474dfb5ea3cb74f5f36',
}
SEALED_PARENT = Path('/tmp')

READBACK = r'''
import hashlib,json,os,pathlib,stat
paths={
 'backend':'/app/apps/backend/bin/kandev','agentctl':'/usr/local/bin/agentctl',
 'broker':'/usr/local/bin/kandev-agent-docker-broker',
 'worker6':'/usr/local/bin/kandev-test-worker.py',
 'transport6':'/usr/local/bin/kandev-agent-docker-operations.py',
 'client6':'/usr/local/bin/kandev-agent-docker-client',
 'base_policy':'/etc/kandev/test-workers.json',
 'activation6':'/data/test-workers/activation/selected-source-v6.json'}
result={}
def fingerprint(info):
 return (info.st_dev,info.st_ino,info.st_uid,info.st_gid,info.st_mode,info.st_nlink,
         info.st_size,info.st_mtime_ns,info.st_ctime_ns)
for name,spelling in paths.items():
 path=pathlib.Path(spelling)
 if path.resolve(strict=True)!=path:raise RuntimeError('path containment unavailable')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 with os.fdopen(fd,'rb') as stream:
  before=os.fstat(stream.fileno())
  if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_mode&0o022 or before.st_size>512*1024*1024:raise RuntimeError('custody unavailable')
  h=hashlib.sha256();total=0
  while True:
   part=stream.read(1024*1024)
   if not part:break
   total+=len(part)
   if total>before.st_size or total>512*1024*1024:raise RuntimeError('file exceeds bound')
   h.update(part)
  after=os.fstat(stream.fileno())
  if fingerprint(before)!=fingerprint(after) or fingerprint(path.lstat())!=fingerprint(before) or total!=before.st_size:raise RuntimeError('custody changed')
 result[name]={'sha256':h.hexdigest(),'device':before.st_dev,'inode':before.st_ino,
  'uid':before.st_uid,'gid':before.st_gid,'mode':stat.S_IMODE(before.st_mode),'bytes':before.st_size}
print(json.dumps(result,sort_keys=True))
'''


def assess(observed, source_pins):
    if set(observed) != set(EXPECTED) or source_pins != SOURCE:
        return {'state': 'HELD', 'reason': 'CLOSED_SNAPSHOT_OR_REVIEW_SCHEMA_MISMATCH'}
    if any(observed[name].get('sha256') != pin for name, pin in EXPECTED.items()):
        return {'state': 'HELD', 'reason': 'INSTALLED_VERSION_DRIFT'}
    for name, record in observed.items():
        if (set(record) != {'sha256', 'device', 'inode', 'uid', 'gid', 'mode', 'bytes'}
                or not all(type(record[k]) is int and record[k] >= 0
                           for k in ('device', 'inode', 'uid', 'gid', 'mode', 'bytes'))
                or record['uid'] != (1000 if name == 'backend' else 0)
                or type(record['mode']) is not int or record['mode'] & 0o022):
            return {'state': 'HELD', 'reason': 'INSTALLED_CUSTODY_DRIFT'}
    # A digest-only observation is not a session/FIFO/resource preservation
    # attestation. No caller-supplied true/empty fields can satisfy these gates.
    return {
        'state': 'HELD', 'reason': 'PRESERVING_LIFECYCLE_OPERATION_UNAVAILABLE',
        'unsatisfied_predicates': [
            'authoritative installed-core source/hotfix provenance and tested candidate-binary superset',
            'authenticated complete all-live-session, FIFO, unread/in-flight and resource preservation snapshot',
            'atomic broker admission fence and drain retaining original registrar/pidfds and queued work',
            'compiled HTTP activation preserving all existing backend process/executable identities',
            'unchanged generation6 backend content/inode binding without acceptance renewal or worker change',
            'existing owner-provided journaled handover/rollback/reconciliation operation',
        ],
        'conflict': 'Generation6 binds the running backend inode/content. Replacing the compiled HTTP backend changes that identity; current runtime acceptance cannot silently transfer.',
        'proposed_transaction': [
            'Verify exact review/source/candidate/core provenance; create exclusive operation journal.',
            'Obtain owner-authenticated preservation vector and compare-and-swap revision.',
            'Fence/drain admissions through the existing lifecycle owner without acknowledging or disposing work.',
            'Retain immutable exact binary/control backups before any effect.',
            'Use only a separately implemented preserving owner handover; publish both corrections atomically.',
            'Reconcile original identities, sessions, FIFOs, resources, worker6 pins and exact loaded revisions.',
            'Record committed outcome; only then admit original-caller byte acceptance.',
            'On unknown effects: keep fence/journal, stop and reconcile exact operation; never replay.',
            'Rollback only through the same owner operation after preservation revalidation; never blind copy/restart.',
        ],
        'installed': False, 'activated': False, 'rollback_invoked': False,
    }


def capture_installed():
    completed = subprocess.run(['docker', 'exec', '-i', 'kandev', '/usr/bin/python3',
                                '-I', '-B', '-c', READBACK], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, check=False, timeout=30)
    if completed.returncode:
        raise RuntimeError('bounded readback unavailable; no mutation or retry')
    return json.loads(completed.stdout)


def source_hash(name, source_root=None):
    if name not in SOURCE:
        raise RuntimeError('source is outside the closed reviewed set')
    source_root = ROOT if source_root is None else source_root
    path = source_root / name
    parents = [path.parent, *path.parent.parents]
    parents = parents[:parents.index(source_root)+1]
    def parent_identity(parent):
        info = parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.getuid())
                or info.st_mode & 0o022 or parent.resolve(strict=True) != parent):
            raise RuntimeError('source parent custody unavailable')
        return info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid
    before_parents = [parent_identity(p) for p in parents]
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid not in (0, os.getuid()) or info.st_mode & 0o022
                or info.st_size > 1024 * 1024):
            raise RuntimeError('source custody unavailable')
        raw = stream.read(1024 * 1024 + 1)
        def fingerprint(value):
            return (value.st_dev, value.st_ino, value.st_uid, value.st_gid,
                    value.st_mode, value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        if (len(raw) != info.st_size or fingerprint(os.fstat(stream.fileno())) != fingerprint(info)
                or fingerprint(path.lstat()) != fingerprint(info)):
            raise RuntimeError('source changed during bounded capture')
    if before_parents != [parent_identity(p) for p in parents]:
        raise RuntimeError('source parent changed during capture')
    return hashlib.sha256(raw).hexdigest()


def capture_committed_sources():
    """Capture only two exact reviewed Git blobs into NEW private evidence.

    Never reads mutable checkout contents, normalizes permissions, installs a
    control or publishes a host trust anchor. Missing local objects fail closed;
    Git is forbidden to fetch. Incomplete evidence is retained on failure.
    """
    parent_info = SEALED_PARENT.lstat()
    if (SEALED_PARENT.resolve(strict=True) != SEALED_PARENT
            or not stat.S_ISDIR(parent_info.st_mode)
            or (parent_info.st_mode & 0o022
                and not (parent_info.st_uid == 0 and parent_info.st_mode & stat.S_ISVTX))):
        raise RuntimeError('sealed evidence parent custody unavailable')
    bundle = Path(tempfile.mkdtemp(prefix='kandev-description-review-fe41-', dir=SEALED_PARENT))
    environment = {'PATH': '/usr/bin:/bin', 'GIT_CONFIG_NOSYSTEM': '1',
        'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_NO_REPLACE_OBJECTS': '1',
        'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': '', 'GIT_TERMINAL_PROMPT': '0'}
    entries = []
    for name, expected in SOURCE.items():
        object_name = SOURCE_COMMITS[name] + ':' + name
        command = ['/usr/bin/git', '--no-optional-locks', '--git-dir=' + str(ROOT/'.git'), 'cat-file']
        def git(argument):
            result = subprocess.run(command + [argument, object_name], env=environment,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                check=False, timeout=10, close_fds=True)
            if result.returncode:
                raise RuntimeError('exact local reviewed object unavailable; no fetch or retry')
            return result.stdout
        size_text = git('-s')
        if not re.fullmatch(rb'[0-9]{1,7}\n?', size_text):
            raise RuntimeError('reviewed object size unavailable')
        size = int(size_text)
        if size > 1024 * 1024:
            raise RuntimeError('reviewed object exceeds bound')
        raw = git('blob')
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != expected:
            raise RuntimeError('reviewed object pin mismatch')
        path = bundle/name
        directory = bundle
        for part in Path(name).parts[:-1]:
            directory /= part
            directory.mkdir(mode=0o700, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        if source_hash(name, bundle) != expected:
            raise RuntimeError('sealed reviewed object changed')
        entries.append({'path': name, 'source_commit': SOURCE_COMMITS[name], 'bytes': size,
                        'sha256': expected, 'mode': '0400'})
    manifest = {'schema': 'description-reviewed-inputs-v1', 'entries': entries,
        'observer_uid': os.getuid(), 'observer_gid': os.getgid(),
        'historical_attestation': False, 'installation': False}
    raw = (json.dumps(manifest, sort_keys=True, indent=2)+'\n').encode()
    fd = os.open(bundle/'manifest.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    # Publish a durable source-evidence receipt before the assessment continues.
    for directory in sorted({bundle, *(p.parent for p in bundle.rglob('*'))}, reverse=True):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try: os.fsync(fd)
        finally: os.close(fd)
    fd = os.open(SEALED_PARENT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'source_pins': {name: source_hash(name, bundle) for name in SOURCE},
            'bundle': str(bundle), 'manifest_sha256': hashlib.sha256(raw).hexdigest()}


def journal_assessment(path, collect=capture_installed, *, committed=False):
    path = Path(path)
    # The operator CLI may publish only its own new repository evidence record.
    parent = ROOT / 'docs' / 'residual-interfaces-fe41d25b'
    if (path.parent != parent or parent.resolve(strict=True) != parent
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,120}\.jsonl', path.name)):
        raise RuntimeError('evidence must be a new file in the exact request evidence directory')
    operation = str(uuid.uuid4())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        def save(record):
            # A torn final append leaves the earlier complete checkpoint intact.
            # Existing journals are never reopened for an automatic retry.
            stream.write(json.dumps(record, sort_keys=True) + '\n')
            stream.flush(); os.fsync(stream.fileno())
            directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        record = {'request_id': 'fe41d25b-25dc-4f88-bca5-69d0f8fafcdd',
            'operation_id': operation, 'state': 'ASSESSMENT_PREPARED',
            'created_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'operator_uid': os.getuid(),
            'effects': ('new assessment journal and private reviewed-input evidence bundle only; zero installed/runtime changes'
                        if committed else 'new assessment journal only; zero installed/runtime changes'),
            'human_approval_missing': False,
            'review_input_mode': 'committed-sealed-v1' if committed else 'protected-checkout-v1'}
        save(record)
        try:
            observed = collect()
            record.update(observed=observed, state='INSTALLED_READBACK_COMPLETE')
            save(record)
            try:
                if committed:
                    record['reviewed_capture'] = capture_committed_sources()
                    source = record['reviewed_capture']['source_pins']
                else:
                    source = {name: source_hash(name) for name in SOURCE}
            except (OSError, RuntimeError):
                record.update(state='HELD', source_capture='REJECTED_CUSTODY_OR_STABILITY',
                    assessment={'state': 'HELD', 'reason': 'REVIEW_SOURCE_CUSTODY_UNQUALIFIED',
                        'installed': False, 'activated': False,
                        'unsatisfied_predicates': [
                            'contained immutable reviewed artifact capture; preserve current permissions',
                            'complete owner-authenticated session/FIFO/resource preservation vector',
                            'preserving lifecycle handover retaining generation6 backend content/inode binding',
                        ]})
                save(record)
                return record
            record.update(source_pins=source, assessment=assess(observed, source))
            record['state'] = record['assessment']['state']
            save(record)
        except Exception:
            record['state'] = 'READBACK_UNKNOWN_NO_AUTOMATIC_RETRY'; save(record)
            raise RuntimeError('assessment unavailable; preserve journal; no automatic retry') from None
    return record


def read_assessment(path):
    raw = Path(path).read_bytes()
    if len(raw) > 1024 * 1024:
        raise RuntimeError('assessment journal exceeds bound')
    lines = raw.splitlines(keepends=True)
    complete = [json.loads(line) for line in lines if line.endswith(b'\n')]
    if not complete:
        return {'state': 'UNKNOWN_NO_COMPLETE_CHECKPOINT', 'automatic_retry': False}
    if not raw.endswith(b'\n'):
        return {'state': 'UNKNOWN_PARTIAL_CHECKPOINT',
                'last_complete_state': complete[-1]['state'], 'automatic_retry': False}
    return complete[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['assess'])
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--committed-review-inputs', action='store_true',
                        help='capture only the two exact local reviewed commits into new private evidence')
    args = parser.parse_args()
    record = journal_assessment(args.evidence, committed=args.committed_review_inputs)
    print(json.dumps({'state': record['state'], 'operation_id': record['operation_id'],
                      'installed': False, 'activated': False, 'evidence': str(args.evidence)}))
    return 78


if __name__ == '__main__':
    raise SystemExit(main())
