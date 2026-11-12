#!/usr/bin/env python3
"""Fixed QEMU launcher inside an unprivileged, networkless OCI boundary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import socket
import stat
import subprocess
import sys
import threading

APPLIANCE = Path('/opt/kandev/appliance')
WORK = Path('/work')
MAX_CONSOLE = 1024 * 1024
MAX_DIAGNOSTICS = 64 * 1024
SHA256 = re.compile(r'^[0-9a-f]{64}$')


def require(condition):
    if not condition:
        raise RuntimeError('runner_configuration_invalid')


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def bounded_drain(stream, path, limit):
    with path.open('xb') as output:
        remaining = limit
        while True:
            chunk = stream.read(65536)
            if not chunk:
                return
            if remaining:
                output.write(chunk[:remaining])
                remaining -= min(remaining, len(chunk))


def verify_cgroups():
    directory = Path('/sys/fs/cgroup')
    require((directory / 'cgroup.controllers').is_file())
    require((directory / 'memory.max').read_text().strip() == str(4 * 1024**3))
    require((directory / 'memory.swap.max').read_text().strip() == '0')
    quota, period = (directory / 'cpu.max').read_text().split()
    require(quota != 'max' and 0 < int(quota) <= 2 * int(period))
    pids = (directory / 'pids.max').read_text().strip()
    require(pids != 'max' and 0 < int(pids) <= 128)


def verify_process_security():
    status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines()
                  if ':' in line)
    require(status.get('NoNewPrivs', '').strip() == '1'
            and status.get('Seccomp', '').strip() == '2')
    require(all(int(status.get(name, '-1').strip(), 16) == 0
                for name in ('CapEff', 'CapPrm', 'CapInh', 'CapBnd', 'CapAmb')))
    require(Path('/proc/self/attr/current').read_text().strip() == 'docker-default (enforce)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets-sha256')
    parser.add_argument('--assets-manifest-sha256')
    args = parser.parse_args()
    os.umask(0o077)
    require(os.getuid() == 1000 and os.getgid() == 1000)
    verify_process_security()
    verify_cgroups()
    work_stat = WORK.lstat()
    require(stat.S_ISDIR(work_stat.st_mode) and work_stat.st_uid == 1000
            and not WORK.is_symlink() and not any(WORK.iterdir()))
    WORK.chmod(0o700)
    require(Path('/dev/kvm').exists() and os.access('/dev/kvm', os.R_OK | os.W_OK))
    manifest = json.loads((APPLIANCE / 'manifest.json').read_text())
    require(manifest.get('version') == 1 and manifest.get('kind') == 'kandev-kvm-test-worker-runner')
    for name in ('kernel', 'initramfs', 'base.qcow2', 'appliance-manifest.json', 'apk-installed.lock', 'runner-apk-installed.lock'):
        path = APPLIANCE / name
        expected = manifest['artifact_sha256'].get(name)
        require(isinstance(expected, str) and SHA256.fullmatch(expected)
                and path.is_file() and not path.is_symlink() and digest(path) == expected)
    info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', str(APPLIANCE / 'base.qcow2')]))
    require(info['format'] == 'qcow2' and info['virtual-size'] == 12 * 1024**3
            and not info.get('backing-filename'))
    # A fixed-size raw disk has a hard guest-visible capacity and no growing
    # qcow2 metadata beyond that bound. The inherited kernel limit also bounds
    # every regular-file write by this process and QEMU, without polling.
    disk_bytes = 12 * 1024**3
    resource.setrlimit(resource.RLIMIT_FSIZE, (disk_bytes, disk_bytes))
    subprocess.run(['qemu-img', 'convert', '-O', 'raw', str(APPLIANCE / 'base.qcow2'),
                    str(WORK / 'root.raw')], check=True, timeout=60,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    disk = (WORK / 'root.raw').lstat()
    require(stat.S_ISREG(disk.st_mode) and disk.st_size == disk_bytes and disk.st_nlink == 1)
    append = manifest['kernel_append'] + ' panic=1'
    command = ['qemu-system-x86_64', '-enable-kvm', '-machine', 'q35', '-cpu', 'host',
               '-m', '3072', '-smp', '2', '-nodefaults', '-no-user-config',
               '-display', 'none', '-monitor', 'none', '-no-reboot',
               '-sandbox', 'on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny',
               '-kernel', str(APPLIANCE / 'kernel'), '-initrd', str(APPLIANCE / 'initramfs'),
               '-drive', 'if=none,id=root,file=/work/root.raw,format=raw,cache=none',
               '-device', 'virtio-blk-pci,drive=root',
               '-device', 'virtio-serial-pci,id=virtserial0',
               '-chardev', 'stdio,id=control,signal=off,mux=off',
               '-device', 'virtserialport,bus=virtserial0.0,nr=1,chardev=control,name=kandev.control',
               '-chardev', 'socket,id=uart,path=/work/uart.sock',
               '-device', 'isa-serial,chardev=uart']
    if args.assets_sha256 or args.assets_manifest_sha256:
        require(bool(args.assets_sha256 and args.assets_manifest_sha256)
                and SHA256.fullmatch(args.assets_sha256) and SHA256.fullmatch(args.assets_manifest_sha256))
        assets = Path('/assets/assets.ext4')
        require(assets.is_file() and not assets.is_symlink() and assets.stat().st_size <= 8 * 1024**3
                and digest(assets) == args.assets_sha256)
        command += ['-drive', 'if=none,id=assets,file=/assets/assets.ext4,format=raw,readonly=on',
                    '-device', 'virtio-blk-pci,drive=assets']
        append += ' kandev.assets_sha256=' + args.assets_manifest_sha256
    command += ['-append', append]
    listener = socket.socket(socket.AF_UNIX)
    listener.bind('/work/uart.sock')
    listener.listen(1)

    def console():
        try:
            connection, _ = listener.accept()
            with connection, connection.makefile('rb', buffering=0) as stream:
                bounded_drain(stream, WORK / 'console.log', MAX_CONSOLE)
        except OSError:
            pass

    console_thread = threading.Thread(target=console, daemon=True)
    console_thread.start()
    process = subprocess.Popen(command, stdin=sys.stdin.buffer, stdout=sys.stdout.buffer,
                               stderr=subprocess.PIPE, start_new_session=True)
    diagnostics = threading.Thread(target=bounded_drain,
                                   args=(process.stderr, WORK / 'qemu.stderr', MAX_DIAGNOSTICS),
                                   daemon=True)
    diagnostics.start()

    def stop(signum, _frame):
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    code = process.wait()
    listener.close()
    console_thread.join(timeout=1)
    diagnostics.join(timeout=1)
    process.stderr.close()
    return code


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        # Never echo rejected paths, argv, environment or guest protocol data.
        sys.stdout.buffer.write(b'{"version":1,"returncode":78,"stdout_bytes":0,"stderr_bytes":0,"error":"runner_configuration_invalid"}\n')
        sys.stdout.buffer.flush()
        raise SystemExit(78)
