#!/usr/bin/env python3
"""Prove the installed overlay changes only lifecycle native caller binding."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess

root=Path(__file__).resolve().parents[1]
base=subprocess.run(['git','show','737759e:scripts/kandev-agent-docker-operations.py'],
                    cwd=root,check=True,capture_output=True).stdout
candidate=(root/'docs/lifecycle-access-4672962b/operations.py.txt').read_bytes()
source=(root/'scripts/kandev-agent-docker-operations.py').read_bytes()
previous_source=subprocess.run(['git','show','HEAD:scripts/kandev-agent-docker-operations.py'],
                               cwd=root,check=True,capture_output=True).stdout
digest=lambda value:hashlib.sha256(value).hexdigest()
assert digest(base)=='25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf'
def project(value, drop_class=False, drop_changed=False):
    tree=ast.parse(value)
    for node in list(tree.body):
        if isinstance(node,ast.ClassDef) and node.name=='TaskLifecycle':
            if drop_class:tree.body.remove(node)
            elif drop_changed:
                node.body=[n for n in node.body if not (
                    isinstance(n,ast.FunctionDef) and n.name=='caller' or
                    isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUARD_SHA256' for t in n.targets))]
    return ast.dump(tree,include_attributes=False)
assert project(base,drop_changed=True)==project(candidate,drop_changed=True)
assert project(source,drop_class=True)==project(previous_source,drop_class=True)
def lifecycle(value):
    return next(n for n in ast.parse(value).body if isinstance(n,ast.ClassDef) and n.name=='TaskLifecycle')
assert ast.dump(lifecycle(source),include_attributes=False)==ast.dump(lifecycle(candidate),include_attributes=False)
def outside_class(value):
    lines=value.splitlines(keepends=True);node=lifecycle(value)
    return b''.join(lines[:node.lineno-1]+lines[node.end_lineno:])
assert outside_class(base)==outside_class(candidate)
assert outside_class(source)==outside_class(previous_source)
print(json.dumps({'base_commit':'737759e','base_sha256':digest(base),'candidate_sha256':digest(candidate),
 'source_sha256':digest(source),'only_changed':'TaskLifecycle.caller plus pinned GUARD_SHA256',
 'every_other_installed_byte_preserved':True,'source_future_features_preserved_uninstalled':True,
 'prior_fixes_preserved':['1daf optional WorkingDir','0297 native index capture','d6e9 scoped tag curation',
 '806 completion capture','successful build history','immutable project/image admission',
 'volume preservation','selected worker controls','typed lifecycle projection and masking'],
 'binary_overlay_replacements':0},indent=2))
