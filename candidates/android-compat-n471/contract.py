"""DRAFT v2 A-only mechanical contract. No admission or installed binding."""
import hashlib
import json
import re
from types import MappingProxyType

MIB = 1024**2
GIB = 1024**3
ACTION = "android-compat-no-app-draft-v2"
MAX_APK = 32 * MIB
MAX_RECORD = 131072
PROFILE = MappingProxyType({
    "generation": "DRAFT-compat-7.5GiB-6GiB-v2", "scratch": 15 * GIB // 2,
    "shm": 64 * MIB, "dev": 64 * MIB, "external": 64 * MIB,
    "userdata_logical": 6 * GIB, "early_writes": 32 * MIB,
    "cpu": 2, "ram": 4 * GIB, "swap": 0, "pids": 128, "output": 50 * MIB,
    "prepare_ms": 90000, "startup_ms": 180000, "run_ms": 600000,
    "whole_ms": 900000, "cleanup_ms": 30000,
})
FLAGS = ("-read-only", "-wipe-data", "-no-snapshot", "-no-snapstorage",
         "-no-window", "-no-audio", "-no-boot-anim", "-no-metrics",
         "-gpu", "swiftshader_indirect", "-memory", "2048", "-cores", "2")
SEMANTICS = {
    "mode": "publisher-empty-marker-v1", "api": 35, "revision": 2,
    "abi": "x86_64", "tag": "default", "emulator": "35.6.11",
    "emulator_build": "13610412", "platform_tools": "36.0.0",
    "initial_userdata": "absent", "marker_bytes": 107,
    "marker_sha256": "e4dc7c33a83013f3d9eb9b5a5693c912e83a9c7f978933b5c7600039dbfde903",
    "publisher_archive_sha256": "6dd7de33e63ef105cf2fabea6badda1dbe7665c96d8908e5f6e1407e63ff4556",
}
MATERIALS = {"emulator.tar", "platform-tools.tar", "system-image.tar", "rootfs.tar", "builder"}
SOURCE_PATHS = frozenset({
    "candidates/android-compat-n471/contract.py", "candidates/android-compat-n471/accounting.py",
    "candidates/android-compat-n471/pipeline.py", "candidates/android-compat-n471/candidate.py",
    "candidates/android-n452/seal_exec.py", "scripts/kandev-test-worker.py",
})
PROOFS = {"source_binding", "kernel_planes", "helper_paths", "key_paths", "features",
          "no_fallback", "sparse_copy", "factory_baseline"}


class Rejected(ValueError):
    pass


class MissingBoundary(Rejected):
    pass


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def integer(value, minimum=0):
    require(type(value) is int and minimum <= value <= 2**63 - 1, "integer")
    return value


def pin(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
            and value != "0" * 64, "missing_pin")
    return value


def decode(raw):
    require(type(raw) is bytes and len(raw) <= MAX_RECORD, "record_size")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate_key")
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError):
        raise Rejected("record_encoding") from None


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def check_contract(value, sources):
    """Validate static pinned material descriptions, NEVER authenticate proofs.

    Proof hashes are documentation references. Passing this function does not
    establish the referenced facts or authorize any reservation/SDK operation.
    """
    require(type(value) is dict and set(value) == {
        "version", "state", "action", "profile", "semantics", "materials", "sources", "proofs"}, "contract_schema")
    require(type(value["version"]) is int and value["version"] == 2
            and value["state"] == "DRAFT" and value["action"] == ACTION, "contract_version")
    require(canonical(value["profile"]) == canonical(dict(PROFILE)), "profile_mixed")
    require(canonical(value["semantics"]) == canonical(SEMANTICS), "mode_or_image_mixed")
    require(type(value["materials"]) is dict and set(value["materials"]) == MATERIALS, "materials_schema")
    require(type(value["proofs"]) is dict and set(value["proofs"]) == PROOFS, "proofs_schema")
    require(type(sources) is dict and set(sources) == SOURCE_PATHS and value["sources"] == sources, "source_pins")
    require(value["materials"]["emulator.tar"] == "d9e597f5cb9ca3abeb3ae53e05c47716a5ae7342ecb7046dfebfa84d1a1cc8c1"
            and value["materials"]["platform-tools.tar"] == "57ab2bb97acfbe718830d73ca4dbd4652cf81681915ea9b216fcc646a63e9290", "selected_SDK_pins")
    for collection in (value["materials"], value["sources"], value["proofs"]):
        for digest in collection.values():
            pin(digest)
    return {"review_only": True, "launch_authorized": False,
            "contract_sha256": hashlib.sha256(canonical(value)).hexdigest()}


def require_native_boundary():
    # Deliberately no success constructor, proof-token parameter or provider
    # registration interface. Existing shared worker cannot attest these facts.
    raise MissingBoundary("UNIMPLEMENTED_TRUSTED_JOINT_CONTROLLER_OCI_FREE_SPACE_AND_HELPER_BOUNDARY")


if __name__ == "__main__":
    raise SystemExit("DRAFT_UNADMITTED: no operation")


def provision_review(value, sources):
    check_contract(value, sources)
    raise MissingBoundary("DRAFT_NO_QUALIFIED_ACTUAL_MATERIAL_OR_BUILD_BINDING")
