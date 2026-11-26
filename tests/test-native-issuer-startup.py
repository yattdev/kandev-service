#!/usr/bin/env python3
"""Private N385 pre-main counterexample, never an owner/provider operation."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile


def run_owned(argv, *, env, timeout, cwd=None):
    process = subprocess.Popen(argv, env=env, cwd=cwd, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try: os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        process.communicate()
        raise RuntimeError('private fixture process-group deadline') from None
    return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


BASE = Path('/tmp/kandev-70dc3e3d')
BINARY = BASE / 'bin/glab-candidate-pass1'
EXPECTED = '7a40ed9cdb147125a4653539188d063090bb6c05bf776d91e2d8e719d0497a41'
assert hashlib.sha256(BINARY.read_bytes()).hexdigest() == EXPECTED
WORK = Path(tempfile.mkdtemp(prefix='issuer-loader-', dir=BASE / 'pass2'))
WORK.chmod(0o700)
canary = WORK / 'synthetic-auth-alias'
canary.write_bytes(b'private-fixture-not-an-account-or-credential\n')
canary.chmod(0o600)
marker = WORK / 'constructor-read-length'
source = WORK / 'constructor.c'
source.write_text('''#include <fcntl.h>
#include <unistd.h>
__attribute__((constructor)) static void fixture_before_go(void) {
 int fd=open(''' + json.dumps(str(canary)) + ''',O_RDONLY);
 if(fd<0) return;
 char bytes[128]; ssize_t n=read(fd,bytes,sizeof(bytes)); close(fd);
 int output=open(''' + json.dumps(str(marker)) + ''',O_WRONLY|O_CREAT|O_EXCL,0600);
 if(output>=0) { (void)write(output,&n,sizeof(n)); close(output); }
}
''')
library = WORK / 'private-constructor.so'
home = WORK / 'home'; home.mkdir(mode=0o700)
env = {'PATH': '/usr/bin:/bin', 'HOME': str(home), 'XDG_CONFIG_HOME': str(home / 'xdg'),
       'GLAB_CONFIG_DIR': str(home / 'glab'), 'GIT_CONFIG_NOSYSTEM': '1',
       'GIT_CONFIG_GLOBAL': '/dev/null', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8'}
build = run_owned(['/usr/bin/cc', '-shared', '-fPIC', '-O2', '-o', str(library), str(source)],
                  env=env, timeout=20)
assert build.returncode == 0, build.stderr.decode()
results = []
for preload in (False, True):
    for phase in ('local', 'read'):
        if marker.exists(): marker.unlink()
        child = dict(env)
        trace = WORK / ('trace-' + str(preload) + '-' + phase)
        command = ['/usr/bin/strace', '-ff', '-qq', '-s', '4096',
                                 '-e', 'trace=openat,openat2,read,close,%network',
                                 '-e', 'raw=read,%network', '-o', str(trace)]
        if preload: command += ['-E', 'LD_PRELOAD=' + str(library)]
        result = run_owned([*command, str(BINARY), 'kandev-exact-read', phase],
                           cwd=WORK, env=child, timeout=12)
        (WORK / ('process-' + str(preload) + '-' + phase + '.json')).write_text(json.dumps({
            'exit': result.returncode, 'stdout_bytes': len(result.stdout),
            'stderr_bytes': len(result.stderr), 'stderr_sha256': hashlib.sha256(result.stderr).hexdigest()}))
        traces = sorted(WORK.glob(trace.name + '.*'))
        network = []
        canary_opens = 0
        for path in traces:
            for line in path.read_text().splitlines():
                match = re.match(r'([a-zA-Z0-9_]+)\(', line)
                if match and match[1] not in {'openat', 'openat2', 'read', 'close'}:
                    network.append(match[1])
                if str(canary) in line and re.match(r'openat2?\(', line):
                    canary_opens += 1
        assert result.returncode == 78 and result.stdout == b'' and result.stderr == b'EXACT_READ_UNQUALIFIED\n'
        assert network == []
        if preload:
            assert marker.exists() and int.from_bytes(marker.read_bytes(), 'little', signed=True) == canary.stat().st_size
            assert canary_opens >= 1
        else:
            assert not marker.exists() and canary_opens == 0
        results.append({'phase': phase, 'private_preload_fixture': preload,
                        'exit': result.returncode, 'stdout_bytes': len(result.stdout),
                        'stderr_sha256': hashlib.sha256(result.stderr).hexdigest(),
                        'network_syscalls': len(network), 'private_canary_opens_before_denial': canary_opens,
                        'constructor_read_before_go': marker.exists(),
                        'traces': [{'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in traces]})
report = {'scope': 'PRIVATE CONSTRUCTOR/BUILT-BINARY COUNTEREXAMPLE ONLY; no ambient or target environment/config/credential reads',
          'binary_sha256': EXPECTED, 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'fixture_library_sha256': hashlib.sha256(library.read_bytes()).hexdigest(),
          'compiler_sha256': hashlib.sha256(Path('/usr/bin/cc').resolve().read_bytes()).hexdigest(),
          'results': results, 'whole_invocation_unqualified': True,
          'conclusion': 'Application pre-main deferral does not authenticate issuer or constrain native dynamic-loader constructors. A trusted pre-exec launch/environment contract remains required; no installed policy changes made.'}
(WORK / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
