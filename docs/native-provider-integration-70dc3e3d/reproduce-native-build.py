#!/usr/bin/env python3
"""Rebuild only the source candidate using pre-fetched private caches, offline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--source", type=Path, required=True)
parser.add_argument("--sdk", type=Path, required=True)
parser.add_argument("--modules", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
source = args.source.resolve(strict=True)
sdk = args.sdk.resolve(strict=True)
modules = args.modules.resolve(strict=True)
output = args.output.resolve()
if output.exists():
    raise SystemExit("refusing to replace existing output")
if subprocess.check_output(["/usr/bin/git", "rev-parse", "HEAD"], cwd=source).strip() != b"abb89a86b506f0690fcebe8db30ff7e1e1d8f78d":
    raise SystemExit("wrong source commit")
if subprocess.check_output(["/usr/bin/git", "status", "--porcelain"], cwd=source):
    raise SystemExit("source must match clean committed candidate")
manifest = json.loads(Path(__file__).with_name("cli-source-manifest.json").read_text())
for name, expected in manifest.items():
    if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
        raise SystemExit("source manifest mismatch")
with tempfile.TemporaryDirectory(prefix="native-70dc-build-") as directory:
    home = Path(directory)
    env = {
        "PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_CONFIG_HOME": str(home / "xdg"),
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GOENV": "off", "GOTOOLCHAIN": "local", "GOWORK": "off",
        "GOPROXY": "off", "GOSUMDB": "off", "GOMODCACHE": str(modules),
        "GOCACHE": str(home / "cache"), "GOPATH": str(home / "gopath"),
        "LANG": "C.UTF-8", "TZ": "UTC",
    }
    go = str(sdk / "bin/go")
    version = subprocess.check_output([go, "version"], env=env).decode().strip()
    if version != "go version go1.27.4 linux/amd64":
        raise SystemExit("wrong SDK; verify official archive checksum in sdk-provenance.json")
    subprocess.run([go, "mod", "verify"], cwd=source, env=env, check=True)
    subprocess.run([go, "build", "-trimpath", "-buildvcs=false", "-o", str(output), "./cmd/glab"],
                   cwd=source, env=env, check=True)
print(json.dumps({"binary": str(output), "bytes": output.stat().st_size,
                  "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))
