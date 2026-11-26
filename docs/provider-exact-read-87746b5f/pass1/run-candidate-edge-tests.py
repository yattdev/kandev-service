#!/usr/bin/env python3
"""Reproduce only source-only, stdlib private-provider verification."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

folder = Path(__file__).resolve().parent
base = folder.parent / 'candidate'
with tempfile.TemporaryDirectory(prefix='native-glab-87746-audit-') as directory:
    work = Path(directory)
    for name in ('go.mod', 'exact_read.go', 'exact_read_test.go', 'upstream_redirect_test.go'):
        shutil.copyfile(base / name, work / name)
    shutil.copyfile(folder / 'edge_cases_test.go', work / 'edge_cases_test.go')
    env = dict(os.environ, GOTOOLCHAIN='local', GOWORK='off', GOPROXY='off', GOSUMDB='off',
               GOCACHE='/tmp/kandev-exactread-87746-gocache')
    result = subprocess.run(['/usr/local/go/bin/go', 'test', '-race', '-count=1', '-json', './...'],
                            cwd=work, env=env, capture_output=True, timeout=90)
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)
    result = subprocess.run(['/usr/local/go/bin/go', 'vet', './...'], cwd=work, env=env,
                            capture_output=True, timeout=60)
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    raise SystemExit(result.returncode)
