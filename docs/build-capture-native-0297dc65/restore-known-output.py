#!/usr/bin/env python3
"""Support-only one-output historical migration; no public agent import endpoint.

No engine or owner command is executed. The reviewed native proof supplies the
historical output, while the pre-existing immutable claim supplies exact scope.
"""
import hashlib
import datetime
import fcntl
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

REQUEST = '0297dc65-6bf3-4211-a716-d5c86e2979eb'
ROOT = '/data/tasks/8355-impl-menter-le_vmaz2aad'
PROJECT = 'kd_8355_connector346'
SERVICE = 'php-test'
TAG = PROJECT + '_' + SERVICE + ':dev375-b07-access'
REF = 'hxc4zzarmdhg6wosxz7umhwvo'
# Native completed exporter target, independently read from result descriptors.
# Exact incident-authorized tag readback independently returned this .Id.
# Reader equality remains mandatory if the tag changes after this snapshot.
OUTPUT_ID = 'sha256:82fe4dbc1c65fb8bd275d5563e5f5679cc73a19d512789c508834d0506bc09db'
CONFIG_ID = 'sha256:a7c158fc3cc189dc10d7cb46483a5b1cfbeb3abe418f22b77444ec0103ae1d0e'
PLATFORM_ID = 'sha256:1a7c5abc8e2d27e907c11a35c00aae8dc5097418f774e07e96cc6f97d80e6616'
CLAIM_SHA = '40c4f7078f736061e6965e44b13d03146ca49c0e98de0160657962f8bb14b7e6'
MODEL_SHA = '7bb09ccdbd3c22ffc08edd0dd674caa2ae7d24d8eaec5ee7a15b557c4ea10fd0'
OPERATION = '90810c00-78d7-4ee6-ab62-c6f9451f9c68'
LEDGER_SHA = '44538940eafaa3ee48e35b26446c9d9123845fce2e14bbbb02f4f896b4bdf021'
ENGINE_READBACK_SHA = 'bcd527ba9180e0634b68c36b71273ba6990f24d7d8ca4d374823654adf80986a'
INDEX_MEDIA = 'application/vnd.oci.image.index.v1+json'
DEPENDENCIES = {
 'kandev-agent-docker-broker': '9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91',
 'kandev-agent-docker-operations.py': '64ec96fa6dc312dd3c4b41b2d3902303c75da7fa70fe2e5a572f451a534e594a',
 'docker': 'd05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41',
 'kandev-agent-docker-client': 'fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133',
 'kandev-agent-guard': '73caa9ebd359e11b1047be861de0ddb2acc456fa166c450407a64af4f840b92f',
}

def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, owner, limit=8192):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_uid == owner
        assert before.st_nlink == 1 and not before.st_mode & 0o022
        data = stream.read(limit + 1)
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        assert len(data) <= limit and stamp(before) == stamp(os.fstat(stream.fileno()))
        assert stamp(before) == stamp(path.stat(follow_symlinks=False))
    return data


def validate_proof(proof):
    assert proof['ref'] == REF and proof['event_type'] == 1
    assert proof['error_present'] is False and proof['external_error_present'] is False
    assert proof['created_at'] == '2026-11-26T03:30:14.547357891Z'
    assert proof['completed_at'] == '2026-11-26T03:30:18.396302054Z'
    assert proof['exporters'] == [{'name': 'docker.io/library/' + TAG, 'type': 'image'}]
    assert proof['result_descriptors'] and all(
        d['digest'] == OUTPUT_ID and d['media_type'] == INDEX_MEDIA
        for d in proof['result_descriptors'])
    assert proof['output_manifest_chain'][0]['digest'] == OUTPUT_ID
    assert proof['output_manifest_chain'][0]['mediaType'] == INDEX_MEDIA
    assert len(proof['output_manifest_chain']) == 2
    assert proof['output_manifest_chain'][0]['size'] == 856
    assert proof['output_manifest_chain'][1] == dict(mediaType='application/vnd.oci.image.manifest.v1+json',
        digest=PLATFORM_ID, size=5233, platform=dict(os='linux', architecture='amd64'))
    assert all(d['size'] == 856 for d in proof['result_descriptors'])
    assert proof['verified_output_config_id'] == CONFIG_ID and CONFIG_ID != OUTPUT_ID


def restore(directory, proof_bytes, *, apply=False, enforce_snapshot=False):
    owner = directory.stat(follow_symlinks=False).st_uid
    group = directory.stat(follow_symlinks=False).st_gid
    assert os.getuid() in (0, owner)
    proof = json.loads(proof_bytes)
    validate_proof(proof)
    for path in (directory, directory / 'projects', directory / sha(ROOT.encode())):
        info = path.stat(follow_symlinks=False)
        assert stat.S_ISDIR(info.st_mode) and info.st_uid == owner and not info.st_mode & 0o022
    claim_path = directory / 'projects' / (sha(PROJECT.encode()) + '.json')
    task_directory = directory / sha(ROOT.encode())
    model_path = task_directory / (sha(PROJECT.encode()) + '.json')
    claim_before = read(claim_path, owner)
    model_before = read(model_path, owner, 1024 * 1024)
    if enforce_snapshot:
        assert sha(claim_before) == CLAIM_SHA and sha(model_before) == MODEL_SHA, 'scope snapshot changed; stop'
    expected = dict(task_root=ROOT, cwd=ROOT, project=PROJECT)
    assert json.loads(claim_before) == expected
    model = json.loads(model_before)
    assert model['version'] == 1 and all(model.get(k) == v for k, v in expected.items())
    assert isinstance(model['model'], dict)
    ledger_path = task_directory/'successful-builds'/sha(ROOT.encode())/'attempts'/(OPERATION+'.json')
    ledger_before = read(ledger_path, owner) if enforce_snapshot else None
    if enforce_snapshot:
        assert sha(ledger_before) == LEDGER_SHA, 'original failure ledger changed; stop'
        original = json.loads(ledger_before)
        assert original['state'] == 'completed-unqualified'
        assert all(original['binding'][k] == v for k,v in {**expected, 'operation_id': OPERATION, 'service': SERVICE, 'image': TAG}.items())
    # A model image reference/build key is deliberately not used as output proof.
    output_directory = task_directory / 'successful-builds' / sha(ROOT.encode())
    target = output_directory / (sha(TAG.encode()) + '.json')
    assert not target.exists() and not target.is_symlink(), 'existing receipt preserved; stop'
    record = dict(version=1, kind='successful-build-output', **expected,
                  service=SERVICE, image=TAG, image_id=OUTPUT_ID, operation_id=OPERATION,
                  engine_id_role='output-descriptor', config_digest=CONFIG_ID,
                  output_digest=OUTPUT_ID, output_index_digest=OUTPUT_ID, platform_manifest_digest=PLATFORM_ID,
                  observed_at=proof['completed_at'],
                  restoration=dict(request_id=REQUEST, native_ref=REF,
                                   recovered_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                   native_proof_sha256=sha(proof_bytes), original_failed_ledger_sha256=LEDGER_SHA,
                                   engine_readback_sha256=ENGINE_READBACK_SHA, native_metadata_available=False,
                                   index_digest=OUTPUT_ID, platform_manifest_digest=PLATFORM_ID, config_digest=CONFIG_ID,
                                   engine_id_observed=True, image_id_binding='native-completed-output-and-exact-engine-readback',
                                   proof_kind='native-completed-output-and-manifest-chain'))
    payload = (json.dumps(record, sort_keys=True) + '\n').encode()
    assert len(payload) <= 8192
    result = dict(request_id=REQUEST, receipt_sha256=sha(payload),
                  proof_sha256=sha(proof_bytes), claim_sha256=sha(claim_before),
                  saved_model_sha256=sha(model_before), image=TAG, expected_image_id=OUTPUT_ID,
                  engine_id_observed=True,
                  engine_commands=0, owner_commands=0, applied=False)
    if not apply:
        return result
    for path in (directory, task_directory, output_directory.parent, output_directory):
        if not path.exists():
            path.mkdir(mode=0o700)
            if path.stat().st_uid != owner:
                os.chown(path, owner, group, follow_symlinks=False)
        s = path.stat(follow_symlinks=False)
        assert stat.S_ISDIR(s.st_mode) and s.st_uid == owner and not s.st_mode & 0o022
    assert len(list(output_directory.glob('*.json'))) < 64
    assert read(claim_path, owner) == claim_before
    assert read(model_path, owner, 1024 * 1024) == model_before
    if enforce_snapshot:
        assert read(ledger_path, owner) == ledger_before, 'original failure ledger changed; stop'
    fd, temporary = tempfile.mkstemp(prefix='.restored-', dir=output_directory)
    try:
        with os.fdopen(fd, 'wb') as stream:
            if os.fstat(stream.fileno()).st_uid != owner:
                os.fchown(stream.fileno(), owner, group)
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        # Atomic no-replace publication; never overwrite any existing receipt.
        if enforce_snapshot:
            assert read(ledger_path, owner) == ledger_before, 'original failure ledger changed; stop'
        os.link(temporary, target, follow_symlinks=False)
    finally:
        os.unlink(temporary)
    fd = os.open(output_directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert read(claim_path, owner) == claim_before
    assert read(model_path, owner, 1024 * 1024) == model_before
    assert read(target, owner) == payload
    if enforce_snapshot:
        assert read(ledger_path, owner) == ledger_before, 'original failure ledger changed'
    result.update(applied=True, claim_and_model_unchanged=True, original_failed_ledger_preserved=True)
    return result


def main():
    assert os.getuid() == 0, 'reviewed host Support only'
    assert sys.argv == [sys.argv[0], '--apply'], 'fixed reviewed apply operation only'
    # Hash review is delivered by the reviewed host worker, never by a task file.
    header = json.loads(sys.stdin.buffer.readline(8192))
    proof_bytes = sys.stdin.buffer.read(8193)
    assert header['request_id'] == REQUEST and len(proof_bytes) <= 8192
    assert sha(proof_bytes) == header['proof_sha256']
    assert header['engine_readback_sha256'] == ENGINE_READBACK_SHA
    for name, digest in DEPENDENCIES.items():
        assert sha(read(Path('/usr/local/bin') / name, 0, 1024 * 1024)) == digest
    directory = Path('/data/agent-docker-models')
    assert directory.stat(follow_symlinks=False).st_uid == 1000, 'existing broker custody differs'
    # Reuse the exact existing tag lock; opening it never creates or rewrites it.
    lock_path = directory/sha(ROOT.encode())/'successful-builds'/sha(ROOT.encode())/('.lock-'+sha(TAG.encode()))
    fd = os.open(lock_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        assert stat.S_ISREG(info.st_mode) and info.st_uid == 1000 and info.st_nlink == 1 and not info.st_mode & 0o022
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print(json.dumps(restore(directory, proof_bytes, apply=True, enforce_snapshot=True)))
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
