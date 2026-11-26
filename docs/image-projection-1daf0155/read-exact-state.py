"""Host Support diagnostic: exact protected records and bounded native projection.

Run only by reviewed host Support, never an owner operation or acceptance.
No product files/configuration, environment values or entrypoint values exported.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/data/tasks/feature-8227-importa_gim9c2mm')
PROJECT = 'kd_8227_pair366'
TAG = PROJECT + '_db_base:mariadb1011-c381-pin'
IMAGE = 'sha256:7ae1790030cb6be56dd0fd283ade2cd46654726c4d0fa14d29054388b8ee91b0'
OPERATION = 'a9b14940-d81c-4afa-b52c-2dcb9adda652'
RECEIPT = '486c089ca84cb695cdae307022ab7b48ba8409731d646f03546a77f1fb69f114'
digest = lambda b: hashlib.sha256(b).hexdigest()

def read(path, limit=1048576):
    assert path.resolve(strict=True) == path
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        data = stream.read(limit + 1)
        assert len(data) <= limit
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        assert stamp(before) == stamp(os.fstat(stream.fileno())) == stamp(path.stat(follow_symlinks=False))
        return data

base = Path('/data/agent-docker-models')
owner = digest(str(ROOT).encode())
history = base / owner / 'successful-builds' / owner
paths = {'claim': base / 'projects' / (digest(PROJECT.encode()) + '.json'),
         'model': base / owner / (digest(PROJECT.encode()) + '.json'),
         'receipt': history / (digest(TAG.encode()) + '.json'),
         'ledger': history / 'attempts' / (OPERATION + '.json')}
records = {name: read(path) for name, path in paths.items()}
state = {name: digest(data) for name, data in records.items()}
receipt = json.loads(records['receipt'])
ledger = json.loads(records['ledger'])
claim = json.loads(records['claim'])
assert claim == {'task_root': str(ROOT), 'cwd': str(ROOT), 'project': PROJECT}
assert state['receipt'] == RECEIPT and receipt['image_id'] == IMAGE
assert receipt['image'] == TAG and receipt['operation_id'] == OPERATION
assert receipt['task_root'] == receipt['cwd'] == str(ROOT)
assert receipt['project'] == PROJECT and receipt['service'] == 'db_base'
assert ledger['state'] == 'succeeded' and ledger['receipt_sha256'] == RECEIPT
assert ledger['binding']['operation_id'] == OPERATION
assert ledger['binding']['project'] == PROJECT and ledger['binding']['service'] == 'db_base'
result = {'protected_sha256': state, 'ledger_state': ledger['state'],
          'receipt_matches_intake': True, 'receipt_proof': {key: receipt.get(key) for key in (
              'native_ref', 'image_id', 'engine_id_role', 'output_digest', 'output_media_type',
              'config_digest', 'platform_manifest_digest', 'output_index_digest', 'native_metadata_sha256')},
          'installed_public_sha256': {name: digest(read(Path('/usr/local/bin') / name)) for name in (
              'kandev-agent-docker-broker', 'kandev-agent-docker-operations.py', 'docker',
              'kandev-agent-docker-client', 'kandev-agent-guard')},
          'owner_commands': 0, 'receipt_or_model_writes': 0}

assert sys.argv[1:] in ([], ['--state-only'])
if sys.argv[1:] == ['--state-only']:
    result['native_host_metadata_reads'] = 0
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0)

def native(target, template):
    # Host Support's exact native metadata diagnostic, not a guarded-owner call.
    r = subprocess.run(['/usr/bin/docker', 'image', 'inspect', '--format', template, target],
                       capture_output=True, text=True, timeout=15)
    return r.returncode, r.stdout, r.stderr

code, output, error = native(TAG, '{{json .Id}}')
assert code == 0 and json.loads(output) == IMAGE, 'exact tag custody changed; stop without fallback'
source = read(Path('/usr/local/bin/kandev-agent-docker-operations.py')).decode()
tree = ast.parse(source)
method = next(m for c in tree.body if isinstance(c, ast.ClassDef) and c.name == 'Operations'
              for m in c.body if isinstance(m, ast.FunctionDef) and m.name == 'image_id_metadata')
template = next(ast.literal_eval(n.value) for n in method.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'template' for t in n.targets))
code, output, error = native(IMAGE, template)
assert not output.strip() or code == 0
# Export only a predicate classification and hashes, never unreviewed native error text.
result['installed_projection'] = {'returncode': code, 'stdout_bytes': len(output.encode()),
    'stdout_sha256': digest(output.encode()), 'stderr_bytes': len(error.encode()),
    'stderr_sha256': digest(error.encode()), 'mentions_WorkingDir': 'WorkingDir' in error,
    'missing_map_key': 'map has no entry' in error,
    'no_such_image': 'No such image' in error or 'No such object' in error}
shape = ('{"Id":{{json .Id}},"ConfigFields":[{{$sep := ""}}{{range $name,$v := .Config}}'
         '{{$sep}}{{$sep = ","}}{{json $name}}{{end}}],'
         '"WorkingDirType":{{json (printf "%T" (index .Config "WorkingDir"))}}}')
code, output, error = native(IMAGE, shape)
assert code == 0 and not error
metadata = json.loads(output)
assert metadata['Id'] == IMAGE
assert set(metadata) == {'Id', 'ConfigFields', 'WorkingDirType'}
result['exact_image_schema_only'] = metadata
assert {name: digest(read(path)) for name, path in paths.items()} == state
result['protected_unchanged_during_diagnostic'] = True
result['native_host_metadata_reads'] = 3
print(json.dumps(result, sort_keys=True))
