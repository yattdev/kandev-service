"""Offline material semantics. No binary execution, mounting or SDK invocation."""
import hashlib
import json
import re
import struct
import xml.etree.ElementTree as ET

EXPECTED = {
    "emulator": {"revision": "35.6.11", "build_id": "13610412"},
    "platform_tools": {"revision": "36.0.0"},
    "system_image": {"api_level": 35, "abi": "x86_64", "tag": "default", "factory_userdata": True},
    "rootfs": {"os": "linux", "architecture": "amd64", "libc": "glibc",
               "elf_interpreter": "/lib64/ld-linux-x86-64.so.2", "python_implementation": "CPython",
               "python_minimum": [3, 11, 0]},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def check(value):
    require(canonical(value) == canonical(EXPECTED), "material_semantics_changed")


def semantic_sha():
    return hashlib.sha256(canonical(EXPECTED)).hexdigest()


def properties(raw):
    require(type(raw) is bytes and len(raw) <= 131072, "properties_size")
    result = {}
    for line in raw.decode("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "!")):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        require(separator and key not in result, "properties_duplicate_or_invalid")
        result[key] = value
    return result


def package(raw, path, revision=None):
    require(type(raw) is bytes and len(raw) <= 131072 and b"<!" not in raw, "package_xml")
    root = ET.fromstring(raw)
    local = lambda tag: tag.rsplit("}", 1)[-1]
    packages = [node for node in root.iter() if local(node.tag) == "localPackage"]
    require(len(packages) == 1 and packages[0].get("path") == path, "package_path")
    if revision is not None:
        nodes = [n for n in packages[0] if local(n.tag) == "revision"]
        require(len(nodes) == 1, "package_revision")
        values = {local(n.tag): n.text for n in nodes[0]}
        require([values.get(k, "0") for k in ("major", "minor", "micro")] == revision.split("."), "package_revision")
    return packages[0], local


def elf(raw, interpreter=None):
    require(len(raw) >= 64 and raw[:6] == b"\x7fELF\x02\x01", "elf_class_or_endian")
    require(struct.unpack_from("<H", raw, 18)[0] == 62, "elf_machine")
    offset = struct.unpack_from("<Q", raw, 32)[0]
    width, count = struct.unpack_from("<HH", raw, 54)
    require(width == 56 and 0 < count <= 128 and offset + width * count <= len(raw), "elf_headers")
    paths = []
    for i in range(count):
        base = offset + i * width
        if struct.unpack_from("<I", raw, base)[0] == 3:
            start = struct.unpack_from("<Q", raw, base + 8)[0]
            size = struct.unpack_from("<Q", raw, base + 32)[0]
            require(1 < size <= 256 and start + size <= len(raw) and raw[start + size - 1] == 0, "elf_interp")
            paths.append(raw[start:start + size - 1].decode("ascii"))
    if interpreter is not None:
        require(paths == [interpreter], "elf_interp")
    return {tuple(map(int, value.split(b"."))) for value in re.findall(rb"GLIBC_([0-9]+(?:\.[0-9]+)+)", raw)}


def validate_materials(read):
    """read() resolves sealed archive entries only, with a 64-MiB member bound."""
    for folder, revision, package_path in (("emulator", "35.6.11", "emulator"),
                                           ("platform-tools", "36.0.0", "platform-tools")):
        base = "opt/android/" + folder + "/"
        props = properties(read(base + "source.properties"))
        require(props.get("Pkg.Revision") == revision, "sdk_revision")
        if folder == "emulator":
            require(props.get("Pkg.BuildId") == "13610412", "emulator_build")
        package(read(base + "package.xml"), package_path, revision)
    base = "opt/android/system-image/"
    props = properties(read(base + "source.properties"))
    require(props.get("AndroidVersion.ApiLevel") == "35" and props.get("SystemImage.Abi") == "x86_64"
            and props.get("SystemImage.TagId") == "default", "system_image_properties")
    node, local = package(read(base + "package.xml"), "system-images;android-35;default;x86_64")
    details = [n for n in node if local(n.tag) == "type-details"]
    require(len(details) == 1, "system_image_xml")
    values = {local(n.tag): n.text for n in details[0] if local(n.tag) in ("api-level", "abi")}
    tags = [n for n in details[0] if local(n.tag) == "tag"]
    require(len(tags) == 1 and [(local(n.tag), n.text) for n in tags[0] if local(n.tag) == "id"] == [("id", "default")]
            and values == {"api-level": "35", "abi": "x86_64"}, "system_image_xml")
    build = properties(read(base + "build.prop"))
    require(build.get("ro.build.version.sdk") == "35" and build.get("ro.product.cpu.abi") == "x86_64", "system_image_build")
    root = json.loads(read("etc/kandev-android-rootfs.json"))
    require(set(root) == {"os", "architecture", "libc", "libc_version", "libc_path", "elf_interpreter",
                          "python_implementation", "python_version"}, "rootfs_manifest")
    for key in ("os", "architecture", "libc", "elf_interpreter", "python_implementation"):
        require(root[key] == EXPECTED["rootfs"][key], "rootfs_abi")
    for key in ("libc_version", "python_version"):
        require(type(root[key]) is list and 2 <= len(root[key]) <= 3
                and all(type(v) is int and 0 <= v <= 1000 for v in root[key]), "rootfs_version")
    require(root["python_version"][0] == 3 and tuple(root["python_version"]) >= (3, 11, 0), "python_version")
    require(root["libc_path"] in ("/lib/x86_64-linux-gnu/libc.so.6", "/usr/lib/x86_64-linux-gnu/libc.so.6"), "libc_path")
    needed = set()
    for path in ("usr/bin/python3", "opt/android/emulator/emulator", "opt/android/platform-tools/adb"):
        needed.update(elf(read(path), EXPECTED["rootfs"]["elf_interpreter"]))
    exported = elf(read(root["libc_path"].lstrip("/")))
    elf(read(EXPECTED["rootfs"]["elf_interpreter"].lstrip("/")))
    require(needed <= exported and all(v <= tuple(root["libc_version"]) for v in needed), "glibc_symbol_versions")
    return root
