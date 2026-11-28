#!/usr/bin/env python3
"""Hash-gated, restart-free installation of a reviewed per-request operations module."""
import hashlib
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / 'docs/task-image-inspect-6b30/reviewed.json'

INSTALL = r'''
import hashlib,json,os,stat,sys,tempfile
from pathlib import Path
header=json.loads(sys.stdin.buffer.readline(16384))
source=sys.stdin.buffer.read(1024*1024+1)
assert len(source)<=1024*1024 and hashlib.sha256(source).hexdigest()==header['candidate_sha256']
compile(source,'kandev-agent-docker-operations.py','exec')
def read(path):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  before=os.fstat(f.fileno())
  assert stat.S_ISREG(before.st_mode) and before.st_uid==0 and not before.st_mode&0o022 and before.st_nlink==1
  data=f.read(1024*1024+1)
  assert len(data)<=1024*1024
  stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
  assert stamp(before)==stamp(os.fstat(f.fileno()))==stamp(os.stat(path,follow_symlinks=False))
 return data,before
destination=Path('/usr/local/bin/kandev-agent-docker-operations.py')
old,identity=read(destination)
assert hashlib.sha256(old).hexdigest()==header['base_sha256'],'installed operations differs; stop'
expected={'kandev-agent-docker-broker','docker','kandev-agent-docker-client','kandev-agent-guard'}
assert set(header['dependencies'])==expected
for name,digest in header['dependencies'].items():
 data,_=read(Path('/usr/local/bin')/name)
 assert hashlib.sha256(data).hexdigest()==digest,'installed dependency differs; stop'
backup=Path(tempfile.mkdtemp(prefix='kandev-image-inspect-before-6b30-'))
os.chmod(backup,0o700)
backup_file=backup/'operations.py'
backup_file.write_bytes(old);backup_file.chmod(0o600)
fd,staged=tempfile.mkstemp(prefix='.kandev-image-inspect-',dir=destination.parent)
try:
 with os.fdopen(fd,'wb') as f:
  f.write(source);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),0o555)
 again,now=read(destination)
 assert hashlib.sha256(again).hexdigest()==header['base_sha256']
 assert (now.st_dev,now.st_ino,now.st_mtime_ns,now.st_ctime_ns)==(identity.st_dev,identity.st_ino,identity.st_mtime_ns,identity.st_ctime_ns)
 os.replace(staged,destination)
finally:
 if os.path.exists(staged):os.unlink(staged)
data,_=read(destination)
assert hashlib.sha256(data).hexdigest()==header['candidate_sha256']
print(json.dumps({'installed':True,'path':str(destination),'previous_sha256':header['base_sha256'],
 'installed_sha256':header['candidate_sha256'],'backup':str(backup_file),'restart':False}))
'''


def docker(*args, **kwargs):
    return subprocess.run(['docker', *args], check=True, capture_output=True, **kwargs)


def reviewed_source(review, review_path):
    source_path = ROOT / 'scripts/kandev-agent-docker-operations.py'
    # An exact installed-base overlay avoids activating unrelated, uninstalled
    # source candidates when maintaining one existing per-request capability.
    if 'candidate_source' in review:
        name = review['candidate_source']
        if not isinstance(name, str) or Path(name).name != name:
            raise SystemExit('Candidate overlay must be a filename beside its review manifest')
        selected = review_path.parent / name
        source_path = selected.resolve(strict=True)
        if source_path.parent != review_path.parent or selected.is_symlink():
            raise SystemExit('Candidate overlay must be a file beside its review manifest')
    source = source_path.read_bytes()
    if hashlib.sha256(source).hexdigest() != review['candidate_sha256']:
        raise SystemExit('Candidate differs from reviewed source')
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', type=Path, default=REVIEW)
    args = parser.parse_args()
    review_path = args.review.resolve(strict=True)
    if not review_path.is_relative_to(ROOT / 'docs') or review_path.name != 'reviewed.json':
        raise SystemExit('Review manifest must be a versioned docs reviewed.json')
    branch = subprocess.run(['git', 'branch', '--show-current'], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    if branch != 'main':
        raise SystemExit('Install only from deployment main')
    review = json.loads(review_path.read_text())
    source = reviewed_source(review, review_path)
    for name, digest in review['tests_sha256'].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit('Acceptance test differs from reviewed source')
    identity = docker('inspect', 'kandev', '--format', '{{.Id}} {{.Image}} {{.State.StartedAt}}').stdout.decode().strip()
    container = identity.split()[0]
    result = docker('exec', '-i', '--user', '0', container, '/usr/bin/python3', '-I', '-B', '-c', INSTALL,
                    input=json.dumps(review).encode() + b'\n' + source)
    receipt = json.loads(result.stdout)
    after = docker('inspect', container, '--format', '{{.Id}} {{.Image}} {{.State.StartedAt}}').stdout.decode().strip()
    receipt.update(request_id=review['request_id'], container_identity_before=identity,
                   container_identity_after=after, unchanged_container=identity == after)
    output = review_path.with_name('installation.json')
    output.write_text(json.dumps(receipt, indent=2) + '\n')
    if identity != after:
        raise SystemExit('Container identity changed; investigate the saved receipt')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
