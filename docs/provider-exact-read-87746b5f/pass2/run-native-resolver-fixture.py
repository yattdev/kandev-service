#!/usr/bin/env python3
"""Pinned native resolver control flow, dependency doubles, no owner or network.

This is not the real SDK/keyring/OAuth integration. Run with a public-source
client.go previously fetched at the declared revision; no download is performed.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
source = Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(source).hexdigest() == 'f26aa1eb8acb99c39c2edb4f1315b9423e80d3f91aaf09e003f327e6691d5d82'
text = source.decode()
names = ('NewClientFromConfig', 'NewHTTPRequest', 'storedOAuth2Expiry')
functions = []
for name in names:
    start = text.index('func ' + name + '(')
    end = text.index('\n}\n', start) + 3
    functions.append(text[start:end])
imports = '''package api
import (
 "context"; "fmt"; "io"; "net/http"; "net/url"; "os"; "slices"; "strconv"; "strings"; "time"
 "fixture/config"; "fixture/dbg"; "fixture/gitlab"; "fixture/glinstance"; "fixture/oauth2"
)
'''
with tempfile.TemporaryDirectory(prefix='glab-native-resolver-87746-') as directory:
    root = Path(directory)
    shutil.copytree(here / 'resolver-fixture', root, dirs_exist_ok=True)
    (root / 'api/native.go').write_text(imports + '\n'.join(functions))
    env = dict(os.environ, GOTOOLCHAIN='local', GOWORK='off', GOPROXY='off', GOSUMDB='off',
               GOCACHE='/tmp/kandev-exactread-87746-gocache')
    result = subprocess.run(['/usr/local/go/bin/go', 'test', '-race', '-count=1', '-json', './...'],
                            cwd=root, env=env, capture_output=True, timeout=90)
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)
    result = subprocess.run(['/usr/local/go/bin/go', 'vet', './...'], cwd=root, env=env,
                            capture_output=True, timeout=60)
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)
print(json.dumps({'source_sha256': hashlib.sha256(source).hexdigest(),
                  'function_sha256': {name: hashlib.sha256(code.encode()).hexdigest()
                                      for name, code in zip(names, functions)},
                  'mode': 'EXACT_NATIVE_FUNCTIONS_WITH_DEPENDENCY_DOUBLES',
                  'real_auth_resolver_dependencies_qualified': False,
                  'real_owner_or_provider_operations': 0}))
