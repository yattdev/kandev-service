"""Offline payload context definition. No Docker/SDK execution or downloads.

Unprovisioned lock templates deliberately fail. A separately reviewed intake
must supply the four archive hashes before this function can make a context.
"""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import tarfile
import runpy
from contextlib import ExitStack

ARTIFACTS = ("rootfs.tar", "emulator.tar", "platform-tools.tar", "system-image.tar")
PREFIX = ("", "opt/android", "opt/android", "opt/android/system-image")
SOURCES = (
    "candidates/android-n452/adapter.py", "candidates/android-n452/entrypoint.py",
    "candidates/android-n452/provision.py", "candidates/android-n452/Dockerfile",
    "candidates/android-n452/avd-config.ini", "scripts/kandev-android-envelope-policy.py",
    "scripts/kandev-test-worker.py",
    "candidates/android-n452/sealing.py",
    "candidates/android-n452/mount_contract.py", "candidates/android-n452/semantics.py",
    "candidates/android-n452/seal_exec.py",
)
SEMANTICS = runpy.run_path(str(Path(__file__).with_name("semantics.py")))
BINARY_PATHS = ("opt/android/emulator/emulator", "opt/android/platform-tools/adb",
                "opt/android/system-image/userdata.img")
MAX_EXPANDED = 16 * 1024**3


class MissingPin(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise MissingPin(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def validate(lock):
    require(type(lock) is dict and set(lock) == {"version", "architecture", "artifacts", "sources", "binaries", "builder_sha256", "semantics"}, "lock_schema")
    SEMANTICS["check"](lock["semantics"])
    require(type(lock["version"]) is int and lock["version"] == 1 and lock["architecture"] == "linux/amd64", "lock_platform")
    require(set(lock["artifacts"]) == set(ARTIFACTS) and set(lock["sources"]) == set(SOURCES)
            and set(lock["binaries"]) == set(BINARY_PATHS), "lock_closure")
    for collection in ("artifacts", "sources", "binaries"):
        for name, value in lock[collection].items():
            require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
                    and value != "0" * 64, "MISSING_OR_INVALID_PIN:" + name)
    value = lock["builder_sha256"]
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
            and value != "0" * 64, "MISSING_OR_INVALID_PIN:builder_sha256")
    return digest(canonical(lock))


def check_member(member):
    path = PurePosixPath(member.name)
    require(not path.is_absolute() and str(path) == member.name
            and ".." not in path.parts and len(member.name) <= 1024, "archive_path")
    require(member.isdir() or member.isreg() or member.issym(), "archive_type")
    require(not member.mode & 0o6000, "archive_setid")
    if member.issym():
        # Normalize image-root links, never follow a host filesystem link.
        target = PurePosixPath(member.linkname)
        parts = [] if target.is_absolute() else list(path.parent.parts)
        for part in target.parts:
            if part in ("/", "."):
                continue
            if part == "..":
                require(bool(parts), "external_symlink")
                parts.pop()
            else:
                parts.append(part)
    return member.name


def stage(repository, inputs, destination, lock):
    """Generate a deterministic ADD-only build context from already pinned files.

    This is an offline source/provision operation, not called by a task or broker.
    Tests supply tiny synthetic archives. No archive member is extracted to disk.
    """
    payload_sha = validate(lock)
    repository, inputs, destination = map(Path, (repository, inputs, destination))
    require(not destination.exists(), "destination_exists")
    raw_sources = {}
    for name in SOURCES:
        path = repository / name
        require(path.is_file() and not path.is_symlink(), "source_type")
        data = path.read_bytes()
        require(digest(data) == lock["sources"][name], "source_changed:" + name)
        raw_sources[name] = data
    destination.mkdir(mode=0o700)
    sealed = destination / ".inputs"
    sealed.mkdir(mode=0o700)
    # Seal four complete immutable inputs before parsing; never re-open caller
    # archives after hashing (replacement/mtime races cannot change the context).
    sealed_bytes = 0
    for name in ARTIFACTS:
        path = inputs / name
        require(path.is_file() and not path.is_symlink(), "artifact_type")
        h = hashlib.sha256()
        size = 0
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream, (sealed / name).open("xb") as output:
            for chunk in iter(lambda: stream.read(1024**2), b""):
                size += len(chunk)
                sealed_bytes += len(chunk)
                require(size <= MAX_EXPANDED and sealed_bytes <= MAX_EXPANDED + 128 * 1024**2, "archive_size")
                h.update(chunk)
                output.write(chunk)
        require(h.hexdigest() == lock["artifacts"][name], "artifact_changed:" + name)
        (sealed / name).chmod(0o400)
    entries, expanded = {}, 0
    # Two passes avoid retaining SDK/system-image contents in memory.
    for name, prefix in zip(ARTIFACTS, PREFIX):
        with tarfile.open(sealed / name, "r:") as bundle:
            for member in bundle:
                source = check_member(member)
                target = str(PurePosixPath(prefix) / source)
                if member.isdir() and target in entries and entries[target][2].isdir():
                    continue
                require(target not in entries and len(entries) < 100000, "archive_collision")
                expanded += member.size
                require(expanded <= MAX_EXPANDED, "payload_size")
                entries[target] = (name, source, member)
    # Prevent extraction through a symlink parent, including cross-archive paths.
    for target in entries:
        for parent in PurePosixPath(target).parents:
            require(str(parent) not in entries or entries[str(parent)][2].isdir(), "symlink_parent")
    expected_aliases = {"tmp": "/scratch/tmp", "run": "/scratch/run"}
    for name, target in expected_aliases.items():
        require(name in entries and entries[name][2].issym()
                and entries[name][2].linkname == target, "rootfs_alias:" + name)
    for needed in ("usr/bin/python3", "opt/android/emulator/emulator", "opt/android/platform-tools/adb",
                   "opt/android/system-image/system.img", "opt/android/system-image/userdata.img"):
        require(needed in entries, "payload_missing:" + needed)
    for path in BINARY_PATHS:
        archive, source, member = entries[path]
        require(member.isreg(), "pinned_binary_type")
        with tarfile.open(sealed / archive, "r:") as bundle:
            h = hashlib.sha256()
            stream = bundle.extractfile(source)
            for chunk in iter(lambda: stream.read(1024**2), b""):
                h.update(chunk)
        require(h.hexdigest() == lock["binaries"][path], "binary_changed:" + path)
    def read_material(name):
        parts = list(PurePosixPath(name).parts)
        require(not PurePosixPath(name).is_absolute() and ".." not in parts, "material_path")
        for _ in range(32):
            changed = False
            for index in range(len(parts)):
                partial = "/".join(parts[:index + 1])
                entry = entries.get(partial)
                if entry and entry[2].issym():
                    link = PurePosixPath(entry[2].linkname)
                    proposed = ([] if link.is_absolute() else parts[:index]) + list(link.parts) + parts[index + 1:]
                    normalized = []
                    for component in proposed:
                        if component in ("/", "."):
                            continue
                        if component == "..":
                            require(bool(normalized), "material_external_link")
                            normalized.pop()
                        else:
                            normalized.append(component)
                    parts, changed = normalized, True
                    break
            if not changed:
                break
        else:
            raise MissingPin("material_link_cycle")
        entry = entries.get("/".join(parts))
        require(entry is not None and entry[2].isreg() and entry[2].size <= 64 * 1024**2, "material_metadata_missing_or_large:" + name)
        archive, _, member = entry
        with tarfile.open(sealed / archive, "r:") as bundle:
            raw = bundle.extractfile(member).read(64 * 1024**2 + 1)
        require(len(raw) == member.size, "material_metadata_size")
        return raw
    rootfs_metadata = SEMANTICS["validate_materials"](read_material)
    addons = {
        "opt/kandev/android/entrypoint.py": raw_sources[SOURCES[1]],
        "opt/kandev/android/kandev-android-envelope-policy.py": raw_sources[SOURCES[5]],
        "opt/kandev/android/avd-config.ini": raw_sources[SOURCES[4]],
        "opt/kandev/android/mount_contract.py": raw_sources["candidates/android-n452/mount_contract.py"],
        "opt/kandev/android/semantics.py": raw_sources["candidates/android-n452/semantics.py"],
        "opt/kandev/android/runtime.lock.json": canonical({"payload_sha256": payload_sha, "semantics": lock["semantics"],
                                                           "rootfs_metadata": rootfs_metadata,
                                                           "policy_sha256": lock["sources"][SOURCES[5]]}),
    }
    require(not set(addons) & set(entries), "source_collision")
    with ExitStack() as stack:
        archives = {name: stack.enter_context(tarfile.open(sealed / name, "r:")) for name in ARTIFACTS}
        out = stack.enter_context(tarfile.open(destination / "rootfs.tar", "w", format=tarfile.USTAR_FORMAT))
        for target in sorted(set(entries) | set(addons)):
            if target in addons:
                raw = addons[target]
                member = tarfile.TarInfo(target)
                member.size, member.mode = len(raw), 0o444
                out.addfile(member, io.BytesIO(raw))
            else:
                archive, source, original = entries[target]
                member = tarfile.TarInfo(target)
                member.mode = original.mode & 0o755
                member.type, member.linkname, member.size = original.type, original.linkname, original.size
                data = archives[archive].extractfile(original) if original.isreg() else None
                out.addfile(member, data)
                if data is not None:
                    data.close()
    dockerfile = raw_sources[SOURCES[3]].replace(b"ARG ANDROID_PAYLOAD_SHA256\n", ("ARG ANDROID_PAYLOAD_SHA256=" + payload_sha + "\n").encode())
    dockerfile = dockerfile.replace(b"ARG ANDROID_SEMANTICS_SHA256\n", ("ARG ANDROID_SEMANTICS_SHA256=" + SEMANTICS["semantic_sha"]() + "\n").encode())
    (destination / "Dockerfile").write_bytes(dockerfile)
    (destination / ".dockerignore").write_text("**\n!Dockerfile\n!rootfs.tar\n")
    (destination / "build.lock.json").write_bytes(canonical(lock))
    return {"payload_sha256": payload_sha, "oci_digest": None,
            "native_execution": "UNADMITTED", "runtime_attested": False}


if __name__ == "__main__":
    raise SystemExit("SOURCE_ONLY: offline stage() requires a separately reviewed complete input lock")
