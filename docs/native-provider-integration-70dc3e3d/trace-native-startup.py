#!/usr/bin/env python3
"""Trace only a hash-bound Support candidate's closed exclusive entry.

Never run this against the installed CLI or the ordinary pinned baseline. The
parent must first identify the final candidate binary and its build hash. Trace
file opens and raw network syscall metadata only; never read/write payloads.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile


CACHE = Path("/tmp/kandev-70dc3e3d").resolve()
NETWORK = {
    "socket", "socketpair", "connect", "bind", "listen", "accept", "accept4",
    "sendto", "recvfrom", "sendmsg", "recvmsg", "sendmmsg", "recvmmsg",
    "getsockname", "getpeername", "setsockopt", "getsockopt", "shutdown",
}
SYSCALL = re.compile(r"^\d+\.\d+\s+([a-zA-Z0-9_]+)\(")


def fingerprint(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_private(path, data):
    path.write_bytes(data)
    path.chmod(0o600)


def run_phase(binary, phase, directory, env, strace):
    trace = directory / (phase + "-syscalls")
    command = [
        str(strace), "-ff", "-qq", "-ttt", "-s", "4096",
        "-e", "trace=openat,openat2,%network", "-e", "raw=%network",
        "-o", str(trace), str(binary), "kandev-exact-read", phase,
    ]
    child = subprocess.Popen(
        command, cwd=directory, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, start_new_session=True,
    )
    timed_out = False
    try:
        stdout, stderr = child.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        # Only this newly-created private test process group is eligible.
        timed_out = True
        os.killpg(child.pid, signal.SIGKILL)
        stdout, stderr = child.communicate()
    write_private(directory / (phase + ".stdout"), stdout)
    write_private(directory / (phase + ".stderr"), stderr)
    calls, files = [], []
    for file in sorted(directory.glob(phase + "-syscalls.*")):
        file.chmod(0o600)
        raw = file.read_bytes()
        files.append({"name": file.name, **fingerprint(raw)})
        for line in raw.decode("utf-8", errors="replace").splitlines():
            match = SYSCALL.match(line)
            if match:
                calls.append((match.group(1), line))
    opens = [line for name, line in calls if name in {"openat", "openat2"}]
    networks = [name for name, _ in calls if name in NETWORK]
    auth_directory = env["GLAB_CONFIG_DIR"]
    auth_opens = [
        line for line in opens
        if auth_directory in line or "glab-cli/config.yml" in line
        or "glab-cli/aliases.yml" in line
    ]
    xdg_file = str(Path(env["XDG_CONFIG_HOME"]) / "user-dirs.dirs")
    xdg_opens = [line for line in opens if xdg_file in line]
    return {
        "phase": phase,
        "argv": command,
        "exit": child.returncode,
        "timed_out": timed_out,
        "stdout": fingerprint(stdout),
        "stderr": fingerprint(stderr),
        "network_syscalls": len(networks),
        "network_syscall_names": {name: networks.count(name) for name in sorted(set(networks))},
        "glab_auth_config_open_attempts": len(auth_opens),
        "xdg_nonsecret_user_dirs_open_attempts": len(xdg_opens),
        "xdg_nonsecret_user_dirs_trace": xdg_opens,
        "trace_files": files,
        "closed_before_auth_config_observation": (
            child.returncode == 78 and not timed_out and stdout == b""
            and stderr == b"EXACT_READ_UNQUALIFIED\n"
            and len(networks) == 0 and len(auth_opens) == 0
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--strace", type=Path, default=Path("/usr/bin/strace"))
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    if not binary.is_relative_to(CACHE) or not binary.is_file():
        raise SystemExit("only the isolated Support-cache candidate is eligible")
    contents = binary.read_bytes()
    binary_fingerprint = fingerprint(contents)
    if binary_fingerprint["sha256"] != args.sha256:
        raise SystemExit("candidate hash mismatch; no execution")
    if b"EXACT_READ_UNQUALIFIED" not in contents or b"CALLER_ISSUER_UNQUALIFIED" not in contents:
        raise SystemExit("exclusive closed-entry markers missing; no baseline execution")
    strace = args.strace.resolve(strict=True)
    if strace != Path("/usr/bin/strace"):
        raise SystemExit("unsupported trace executable")
    os.umask(0o077)
    directory = Path(tempfile.mkdtemp(prefix="startup-trace-", dir=CACHE))
    home = directory / "fixture-home"
    xdg = directory / "fixture-xdg"
    auth = directory / "fixture-glab"
    for path in (home, xdg, auth):
        path.mkdir(mode=0o700)
    write_private(xdg / "user-dirs.dirs", b'XDG_DOCUMENTS_DIR="$HOME/FixtureDocuments"\n')
    write_private(auth / "config.yml", (
        b"hosts:\n  gitlab.savoirfairelinux.com:\n"
        b"    user: public-fixture-account-canary\n"
        b"    token: public-fixture-token-canary-never-real\n"
    ))
    write_private(auth / "aliases.yml", b"public-fixture-alias-canary: echo unused\n")
    # Construct from scratch: no inherited credentials, keyring/session endpoint,
    # HTTP proxy, task IDs, broker path/token, pager, debug or update variables.
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(xdg),
        "XDG_CACHE_HOME": str(directory / "fixture-cache"),
        "XDG_DATA_HOME": str(directory / "fixture-data"),
        "XDG_STATE_HOME": str(directory / "fixture-state"),
        "XDG_RUNTIME_DIR": str(directory / "fixture-runtime"),
        "GLAB_CONFIG_DIR": str(auth),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
    }
    phases = [run_phase(binary, phase, directory, env, strace) for phase in ("local", "read")]
    report = {
        "scope": "PRIVATE_WHOLE_BINARY_CLOSED_ENTRY_TRACE_NOT_OWNER_ACCEPTANCE",
        "binary": str(binary),
        "binary_fingerprint": binary_fingerprint,
        "private_directory": str(directory),
        "sanitized_child_environment": env,
        "trace_payloads": "none: no read/write/execve tracing; network arguments raw",
        "source_characterization": (
            "Pinned github.com/adrg/xdg@v0.5.3 init calls Reload, initDirs, "
            "initUserDirs and opens user-dirs.dirs before native main. That is "
            "nonsecret XDG metadata; it must not be mislabeled as glab/auth configuration."
        ),
        "phases": phases,
        "all_closed_before_auth_configuration": all(p["closed_before_auth_config_observation"] for p in phases),
        "whole_invocation_auth_route_qualified": False,
    }
    write_private(directory / "report.json", (json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps({"report": str(directory / "report.json"), "phases": phases}, indent=2))
    raise SystemExit(0 if report["all_closed_before_auth_configuration"] else 1)


if __name__ == "__main__":
    main()
