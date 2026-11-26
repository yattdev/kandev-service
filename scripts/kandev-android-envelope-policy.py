"""N450 source-only policy arithmetic; no collector, launcher or admission API.

All arguments are synthetic/untrusted review data. Passing these checks is NOT
runtime attestation. A future trusted adapter must collect/enforce every field;
this module deliberately cannot authorize execution, even for a passing sample.
"""

import re
from types import MappingProxyType


class Rejected(ValueError):
    """A proposed envelope cannot satisfy the incident's fixed policy."""


GIB = 1024**3
MIB = 1024**2
LIMITS = MappingProxyType({
    "memory_bytes": 4 * GIB, "swap_bytes": 0, "pids": 128,
    "scratch_bytes": 8 * GIB, "output_bytes": 50 * MIB,
    "prepare_ms": 90_000, "startup_ms": 180_000, "run_ms": 600_000,
    "whole_ms": 900_000, "cleanup_ms": 30_000,
})
INPUT = MappingProxyType({
    "task_id": "d539a10e-9488-4caa-99b8-de33e96ddd07",
    "session_id": "45211e78-d418-4f48-b5f5-404df620e66f",
    "candidate_sha": "351de0b0d7ce3d80e91331f684d98812a125348f",
    "apk_sha256": "f1b434a13a688825e8934d9645acc8c99a632e5afa6ace62346b64c6d9513767",
})
# Data writes outside these two mounts must be impossible. /tmp, /run and HOME
# are image-owned symlinks into /scratch. No persistent writable volume is used.
WRITABLE_CAPS = MappingProxyType({"/scratch": 7 * GIB, "/dev/shm": 64 * MIB})
CONTAINMENT = MappingProxyType({
    "network_mode": "none", "external_interfaces": (), "published_ports": (),
    "shared_namespaces": (), "host_binds": (), "host_sockets": (),
    "extra_devices": ("/dev/kvm",), "capabilities": (), "privileged": False,
    "rootfs_readonly": True, "no_new_privileges": True,
    "writable_cgroupfs": False, "inherited_fds": (0, 1, 2),
    "log_driver": "none", "restart_policy": "no", "fresh_userdata": True,
    "adb_endpoint": "127.0.0.1:5037", "serial": "emulator-5580",
})
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
SHA = re.compile(r"[0-9a-f]{64}")


def require(value, reason):
    if not value:
        raise Rejected(reason)


def integer(value):
    require(type(value) is int and 0 <= value <= 2**63 - 1, "invalid_counter")
    return value


def decimal(value):
    require(type(value) is str and re.fullmatch(r"0|[1-9][0-9]{0,18}", value),
            "unbounded_or_invalid_kernel_limit")
    return integer(int(value))


def check_binding(expected, observed):
    """Compare review samples, never authenticate their producer or caller."""
    extra = {"launch_id", "job_id", "runner_sha256", "payload_sha256"}
    require(type(expected) is dict and set(expected) == set(INPUT) | extra,
            "binding_schema")
    require(all(expected[key] == value for key, value in INPUT.items()),
            "incident_input_changed")
    for key in ("launch_id", "job_id"):
        require(type(expected[key]) is str and UUID.fullmatch(expected[key]), "binding_uuid")
    for key in ("runner_sha256", "payload_sha256"):
        require(type(expected[key]) is str and SHA.fullmatch(expected[key])
                and expected[key] != "0" * 64, "unprovisioned_payload")
    require(type(observed) is dict and observed == expected, "binding_changed")


def check_kernel(snapshot):
    """Require a finite leaf boundary; a tighter ancestor may only reduce it."""
    require(type(snapshot) is dict and set(snapshot) == {
        "cpu.max", "memory.max", "memory.swap.max", "pids.max"}, "kernel_schema")
    cpu = snapshot["cpu.max"]
    require(type(cpu) is str and len(cpu) <= 40, "cpu_limit")
    parts = cpu.split()
    require(len(parts) == 2, "cpu_limit")
    quota, period = map(decimal, parts)
    require(0 < quota <= 2 * period and period > 0, "cpu_limit")
    require(0 < decimal(snapshot["memory.max"]) <= LIMITS["memory_bytes"], "memory_limit")
    require(decimal(snapshot["memory.swap.max"]) == 0, "swap_limit")
    require(0 < decimal(snapshot["pids.max"]) <= LIMITS["pids"], "pid_limit")


def check_containment(snapshot):
    require(type(snapshot) is dict and set(snapshot) == set(CONTAINMENT), "containment_schema")
    for key, expected in CONTAINMENT.items():
        value = snapshot[key]
        matches = type(value) is type(expected) and value == expected
        if matches and type(expected) is tuple:
            matches = all(type(actual) is type(wanted) for actual, wanted in zip(value, expected))
        require(matches, "containment_" + key)


def check_writable_mounts(capacities):
    require(type(capacities) is dict and set(capacities) == set(WRITABLE_CAPS),
            "writable_mount_set")
    for path, maximum in WRITABLE_CAPS.items():
        require(0 < integer(capacities[path]) <= maximum, "writable_mount_cap")
    require(sum(capacities.values()) <= LIMITS["scratch_bytes"], "aggregate_scratch_limit")


def charge_output(used, chunk_bytes):
    """Shared byte ledger: reserve BEFORE writing any stream/artifact chunk."""
    result = integer(used) + integer(chunk_bytes)
    require(result <= LIMITS["output_bytes"], "aggregate_output_limit")
    return result


def remaining_ms(phase, whole_start, phase_start, now):
    """Pure deadline arithmetic. Non-cleanup phases reserve teardown time."""
    require(type(phase) is str and phase in ("prepare", "startup", "run", "cleanup"),
            "phase")
    whole_start, phase_start, now = map(integer, (whole_start, phase_start, now))
    require(whole_start <= phase_start <= now, "clock_order")
    reserve = 0 if phase == "cleanup" else LIMITS["cleanup_ms"]
    left = min(LIMITS[phase + "_ms"] - (now - phase_start),
               LIMITS["whole_ms"] - reserve - (now - whole_start))
    require(left > 0, "deadline_reached")
    return left


def review(expected, observed, kernel, containment, writable_caps):
    check_binding(expected, observed)
    check_kernel(kernel)
    check_containment(containment)
    check_writable_mounts(writable_caps)
    return {"synthetic_policy_checks": "PASS", "native_execution": "UNADMITTED",
            "runtime_attested": False, "launch_authorized": False}


if __name__ == "__main__":
    raise SystemExit("SOURCE_ONLY_UNADMITTED: no execution or collection interface")
