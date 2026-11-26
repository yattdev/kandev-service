"""Pure mount contract for the finite job; inputs come from its own namespace.

Representative Docker/runc layouts are test fixtures, never runtime attestations.
Built-in kernel filesystems are explicit roles, not an arbitrary RW allowlist.
"""
import stat

DEV_BYTES = 64 * 1024**2
ENGINE_FILES = ("/etc/hosts", "/etc/hostname", "/etc/resolv.conf")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_caps(policy, caps):
    require(type(caps) is dict and set(caps) == {"/scratch", "/dev/shm", "/dev"}, "data_mount_set")
    policy["check_writable_mounts"]({key: caps[key] for key in ("/scratch", "/dev/shm")})
    require(type(caps["/dev"]) is int and 0 < caps["/dev"] <= DEV_BYTES, "dev_capacity")
    require(sum(caps.values()) < policy["LIMITS"]["scratch_bytes"], "aggregate_mount_capacity")


def collect(policy, text, info, writable, capacity, limits):
    """Validate raw mountinfo plus stat/access/statvfs, never an engine claim."""
    caps, seen = {}, set()
    for row in text.splitlines():
        left, separator, right = row.partition(" - ")
        fields, fs = left.split(), right.split()
        require(separator and len(fields) >= 6 and len(fs) >= 3, "mountinfo_format")
        point, options, kind = fields[4], set(fields[5].split(",")), fs[0]
        require(point not in seen and "\\" not in point, "mountinfo_duplicate_or_escaped")
        seen.add(point)
        if point == "/":
            require("ro" in options, "writable_root")
        elif point in ("/scratch", "/dev/shm", "/dev"):
            require(kind == "tmpfs" and fields[3] == "/" and {"rw", "nosuid"} <= options, "data_mount_type")
            if point != "/dev":
                require({"nodev", "noexec"} <= options, "data_mount_flags")
            value = info(point)
            require(stat.S_ISDIR(value.st_mode), "data_mount_directory")
            if point == "/dev":
                require((value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (0, 0, 0o755)
                        and not writable(point), "dev_directory_access")
            elif point == "/scratch":
                require((value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (1000, 1000, 0o700)
                        and writable(point), "scratch_directory_access")
            else:
                require((value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (0, 0, 0o1777), "shm_directory_access")
            caps[point] = capacity(point)
        elif point in ENGINE_FILES:
            value = info(point)
            require(stat.S_ISREG(value.st_mode) and value.st_uid == 0 and value.st_gid == 0
                    and stat.S_IMODE(value.st_mode) in (0o444, 0o644)
                    and value.st_size <= 65536 and not writable(point), "engine_file_access")
            # A root-owned rw bind is effectively read-only for the fixed UID,
            # with all capabilities absent and no writable parent directory.
        elif point == "/dev/pts":
            value = info(point)
            require(kind == "devpts" and fields[3] == "/" and {"rw", "nosuid", "noexec"} <= options
                    and stat.S_ISDIR(value.st_mode) and value.st_uid == 0 and value.st_gid == 0
                    and stat.S_IMODE(value.st_mode) == 0o755 and not writable(point)
                    and limits["nofile"] == (128, 128), "devpts_contract")
            # PTYs are kernel objects, capped by per-job memory/PIDs and each
            # process's fixed FD ceiling; no persistent data filesystem here.
        elif point == "/dev/mqueue":
            require(kind == "mqueue" and {"rw", "nosuid", "nodev", "noexec"} <= options
                    and limits["msgqueue"] == (0, 0), "message_queue_storage")
        elif point == "/proc":
            require(kind == "proc" and {"rw", "nosuid", "nodev", "noexec"} <= options
                    and not writable(point), "proc_contract")
        elif "rw" in options:
            # Standard masked /proc entries are null devices, not data sinks.
            require(point in ("/proc/interrupts", "/proc/kcore", "/proc/keys", "/proc/timer_list")
                    and stat.S_ISCHR(info(point).st_mode), "extra_rw_mount")
    require({"/", "/proc", "/proc/sys", "/dev", "/dev/pts", "/dev/mqueue", *ENGINE_FILES} <= seen,
            "builtin_mount_missing")
    check_caps(policy, caps)
    return caps
