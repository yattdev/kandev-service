"""Pure review arithmetic. Samples are not trusted collectors or admission."""
import runpy
from pathlib import Path
from fractions import Fraction

C = runpy.run_path(str(Path(__file__).with_name("contract.py")))
require, integer = C["require"], C["integer"]
MIB, GIB = C["MIB"], C["GIB"]
ROLES = {"raw": 6 * GIB, "qcow": 6 * GIB, "final": 6 * GIB,
         "apk": C["MAX_APK"], "other": 96 * MIB,
         "shm": 64 * MIB, "dev": 64 * MIB, "controller": 64 * MIB,
         "source_tar": GIB}
PLANES = {"oci", "controller", "producer", "transport"}


def capacities(sample):
    require(type(sample) is dict and set(sample) == {"scratch", "shm", "dev", "external"}, "capacities_schema")
    for key, cap in {"scratch": 15 * GIB // 2, "shm": 64 * MIB,
                     "dev": 64 * MIB, "external": 64 * MIB}.items():
        require(0 < integer(sample[key]) <= cap, "capacity_" + key)
    require(sum(sample.values()) < 8 * GIB, "aggregate_capacity")
    return {"review_only": True, "launch_authorized": False}


class AllocationLedger:
    """Separate logical and allocated counters; copies live until disposition.

    Pure samples never prove provenance. A runtime collector/FD-owner boundary
    is absent, so this ledger cannot authorize writes or clear a live resource.
    """
    def __init__(self):
        self.entries = {}

    def charge(self, handle, role, logical, allocated):
        require(type(handle) is str and handle and handle not in self.entries, "handle_reuse")
        require(role in ROLES, "unknown_artifact")
        integer(logical); integer(allocated)
        require(allocated % 512 == 0 and logical <= ROLES[role], "logical_or_block_cap")
        proposed = dict(self.entries, **{handle: (role, logical, allocated)})
        require(allocated <= ROLES[role], "allocated_role_cap")
        for kind in ROLES:
            values = [v for v in proposed.values() if v[0] == kind]
            if kind in {"raw", "qcow", "final", "source_tar"}:
                require(len(values) <= 1, "artifact_role_reuse")
            else:
                require(sum(v[1] for v in values) <= ROLES[kind], "logical_role_total")
        images = [v for v in proposed.values() if v[0] in {"raw", "qcow", "final"}]
        require(sum(v[1] for v in images) <= 12 * GIB, "simultaneous_logical_copies")
        require(all(v[2] <= 128 * MIB for v in images), "dense_or_unqualified_image_allocation")
        require(sum(v[2] for v in proposed.values() if v[0] not in {"controller", "source_tar"}) <= 768 * MIB,
                "allocated_tmpfs")
        require(sum(v[2] for v in proposed.values() if v[0] in {"controller", "source_tar"}) <= 64 * MIB,
                "external_overlap")
        require(sum(v[2] for v in proposed.values()) < 8 * GIB, "allocated_aggregate")
        self.entries = proposed

    def acknowledge_disposition(self, *args, **kwargs):
        # No caller boolean or sample may discharge a live copy. FD mechanics
        # exist separately; their future trusted collector binding is missing.
        raise C["MissingBoundary"]("UNIMPLEMENTED_AUTHENTICATED_DISPOSITION_TO_LEDGER_BINDING")

    def before_sdk(self):
        require(not any(v[0] == "source_tar" for v in self.entries.values()), "source_tar_retained")
        return {"review_only": True, "launch_authorized": False}


def free_space(previous, current, now_ns):
    """Conservative available-block race/rounding checks on review samples."""
    fields = {"mount_id", "epoch", "at_ns", "f_blocks", "f_bfree", "f_bavail", "f_frsize", "early_bytes"}
    require(type(previous) is dict and type(current) is dict
            and set(previous) == fields and set(current) == fields, "free_fields")
    for s in (previous, current):
        require(type(s["mount_id"]) is str and s["mount_id"], "free_identity")
        for k in fields - {"mount_id"}: integer(s[k])
        require(s["f_frsize"] > 0 and s["f_bavail"] <= s["f_bfree"] <= s["f_blocks"], "free_blocks")
        require(s["f_blocks"] * s["f_frsize"] <= 15 * GIB // 2, "free_capacity")
        require(s["early_bytes"] <= 32 * MIB, "early_writes")
    require(current["mount_id"] == previous["mount_id"] and current["epoch"] == previous["epoch"], "free_race")
    require(previous["at_ns"] <= current["at_ns"] <= now_ns
            and now_ns - previous["at_ns"] <= 100_000_000, "stale_free")
    require(current["early_bytes"] >= previous["early_bytes"], "early_counter_regression")
    require(previous["f_frsize"] == current["f_frsize"] and previous["f_blocks"] == current["f_blocks"], "free_geometry_race")
    available = current["f_bavail"] * current["f_frsize"]
    loss = previous["f_bavail"] * previous["f_frsize"] - available
    require(loss >= 0 and loss <= current["early_bytes"] - previous["early_bytes"] + current["f_frsize"], "unaccounted_free_race")
    # Reserve every not-yet-charged early byte; no success on failed statvfs.
    need = (6 * (6 * GIB) + 4) // 5
    require(available - (32 * MIB - current["early_bytes"]) >= need, "available_below_threshold")
    return {"review_only": True, "launch_authorized": False, "available_bytes": available}


def joint_resources(sample):
    require(type(sample) is dict and set(sample) == {"planes", "guest_bytes", "tmpfs_allocated", "at_ns", "now_ns"}, "joint_schema")
    planes = sample["planes"]
    require(type(planes) is dict and set(planes) == PLANES, "joint_plane_coverage")
    ram = pids = 0; cpu = Fraction(0); identities = set()
    for plane in planes.values():
        require(type(plane) is dict and set(plane) == {"identity", "ram", "swap", "pids", "quota", "period"}, "plane_schema")
        require(type(plane["identity"]) is str and plane["identity"] and plane["identity"] not in identities, "plane_identity")
        identities.add(plane["identity"])
        for k in {"ram", "swap", "pids", "quota", "period"}: integer(plane[k])
        require(plane["swap"] == 0 and plane["period"] > 0, "plane_swap_or_period")
        ram += plane["ram"]; pids += plane["pids"]; cpu += Fraction(plane["quota"], plane["period"])
    require(ram <= 4 * GIB and pids <= 128 and cpu <= 2, "joint_limit")
    integer(sample["guest_bytes"]); integer(sample["tmpfs_allocated"])
    require(planes["oci"]["ram"] >= sample["guest_bytes"] + sample["tmpfs_allocated"], "tmpfs_or_guest_omitted")
    integer(sample["at_ns"]); integer(sample["now_ns"])
    require(0 <= sample["now_ns"] - sample["at_ns"] <= 100_000_000, "joint_stale")
    return {"review_only": True, "launch_authorized": False}


if __name__ == "__main__":
    raise SystemExit("DRAFT_UNADMITTED: review arithmetic only")
