"""DRAFT no-app dispatch/refusal and finite mechanical supervisor.

There is no SDK, engine, shell, installed operation or trusted collector here.
All review/sample functions return launch_authorized=false. The actual dispatch
unconditionally refuses the absent trusted integration BEFORE any reservation.
"""
from pathlib import Path
import runpy
import time

C = runpy.run_path(str(Path(__file__).with_name("contract.py")))
P = runpy.run_path(str(Path(__file__).with_name("pipeline.py")))
require = C["require"]
OPCODES = frozenset({"ready", "users", "accounts", "package", "factory"})
SOURCE_NAMES = ("contract.py", "accounting.py", "pipeline.py", "candidate.py")


def dispatch(worker, valid, raw_request, root, cwd, approved_digest, contract, expected_sources):
    request = C["decode"](raw_request)
    require(type(request) is list and len(request) == 3
            and request[:2] == [C["ACTION"], "--source-manifest"]
            and type(request[2]) is str, "closed_compat_dispatch")
    owner = dict(valid()["owner"])
    worker["selected_path"](request[2], control=True)
    C["pin"](approved_digest)
    C["check_contract"](contract, expected_sources)
    require(valid()["owner"] == owner, "original_peer_changed")
    # Not injectable/serializable. No contract/proof digest makes a measured
    # kernel boundary, directory custody, Root admission or baseline binding.
    C["require_native_boundary"]()
    raise AssertionError("unreachable: native integration absent")


def check_pre_sdk_sample(sample):
    """Pure fixture validator; never wired to dispatch/admission."""
    require(type(sample) is dict and set(sample) == {"flags", "inherited_fds", "qualified"}, "SDK_sample_schema")
    require(type(sample["flags"]) is list and tuple(sample["flags"]) == C["FLAGS"], "fixed_flags")
    require(type(sample["inherited_fds"]) is list and sample["inherited_fds"] == [0, 1, 2]
            and all(type(n) is int for n in sample["inherited_fds"]), "fixed_FDs")
    qualified = sample["qualified"]
    require(type(qualified) is dict and set(qualified) == {"helpers", "keys", "paths", "features", "fallback", "sparse"}, "qualification_set")
    # A hash only identifies review text; not authenticated measurement evidence.
    for digest in qualified.values(): C["pin"](digest)
    return {"review_only": True, "launch_authorized": False}


def parse_reply(role, raw, baseline):
    """Bounded normalized query replies for a FUTURE fixed query collector.

    These are authored mechanical records, not a claimed adb/dumpsys protocol.
    The actual SDK query bridge/factory baseline and its authority are missing.
    No dump, account identifier, token or arbitrary query field is accepted.
    """
    require(role in OPCODES and type(raw) is bytes and len(raw) <= 4096, "fixed_query")
    value = C["decode"](raw)
    if role == "ready":
        require(type(value) is dict and set(value) == {"boot_completed"}
                and type(value["boot_completed"]) is int and value["boot_completed"] == 1, "boot_not_ready")
    else:
        require(type(baseline) is dict and set(baseline) == {"users", "profiles", "factory"}, "baseline_unqualified")
        require(type(baseline["users"]) is list and baseline["users"] == [0]
                and all(type(n) is int for n in baseline["users"])
                and type(baseline["profiles"]) is list and baseline["profiles"] == [], "baseline_users")
        factory = baseline["factory"]
        require(type(factory) is dict and set(factory) == {"device_provisioned", "user_setup_complete"}
                and all(type(n) is int and n in (0, 1) for n in factory.values()), "baseline_factory")
        if role == "users":
            require(type(value) is dict and set(value) == {"users", "profiles"}, "user_reply")
            for k in ("users", "profiles"):
                require(type(value[k]) is list and type(baseline[k]) is list
                        and all(type(n) is int and n >= 0 for n in value[k])
                        and value[k] == baseline[k] and len(set(value[k])) == len(value[k]), "restored_users")
        elif role == "accounts":
            require(type(value) is dict and set(value) == {"account_count"}
                    and type(value["account_count"]) is int and value["account_count"] == 0, "accounts_present_or_unknown")
        elif role == "package":
            require(type(value) is dict and set(value) == {"candidate_present"}
                    and value["candidate_present"] is False, "candidate_present_or_unknown")
        else:
            require(type(value) is dict and set(value) == {"factory"}
                    and type(value["factory"]) is dict
                    and C["canonical"](value["factory"]) == C["canonical"](factory),
                    "factory_unqualified_or_changed")
    return {"review_only": True, "launch_authorized": False}


class MechanicalSession:
    """Finite clocks/EOF/cleanup model; no runtime/provider injection or spawn.

    Cleanup booleans model outcomes only. There is no conversion of its result
    into reusable runtime state or Root authorization, even for a passing trace.
    """
    ORDER = ("ready", "users", "accounts", "package", "factory")

    def __init__(self, origin_ns, baseline, peer, clock=time.monotonic_ns):
        self.origin, self.clock, self.baseline, self.peer = origin_ns, clock, baseline, peer
        require(type(origin_ns) is int and 0 <= origin_ns <= clock(), "origin_clock")
        self.original_peer = peer()
        self.last = clock()
        self.phase, self.start = "startup", origin_ns
        self.index, self.output = 0, 65536
        self.state = "DRAFT_REVIEW"
        self.cleanup_start = None

    def tick(self):
        try:
            now = self.clock()
            require(type(now) is int and now >= self.last, "clock_regression")
            self.last = now
            require(self.origin <= self.start <= now, "phase_clock")
            reserve = 0 if self.phase == "cleanup" else 30000 * 10**6
            require(now < self.origin + 900000 * 10**6 - reserve
                    and now < self.start + C["PROFILE"][self.phase + "_ms"] * 10**6, "absolute_deadline")
            if self.phase != "cleanup":
                require(self.peer() == self.original_peer, "original_peer_lost")
            return now
        except BaseException:
            self.state = "CANCELLED"
            self.begin_cleanup()
            raise

    def consume(self, role, raw):
        try:
            require(self.state == "DRAFT_REVIEW" and self.index < len(self.ORDER)
                    and role == self.ORDER[self.index], "forbidden_or_out_of_order_opcode")
            self.tick()
            require(type(raw) is bytes and self.output + 6 * len(raw) <= C["PROFILE"]["output"], "output_aggregate")
            parse_reply(role, raw, self.baseline)
            self.output += 6 * len(raw); self.index += 1
            if role == "ready":
                self.phase, self.start = "run", self.clock()
            return {"review_only": True, "launch_authorized": False}
        except BaseException:
            self.state = "CANCELLED"
            self.begin_cleanup()
            raise

    def eof(self):
        self.state = "CANCELLED"
        self.begin_cleanup()

    def begin_cleanup(self):
        if self.cleanup_start is None:
            self.cleanup_start = self.clock()
            self.phase, self.start = "cleanup", self.cleanup_start
        # Repeated calls never renew the cleanup grace.

    def finish_cleanup_model(self, exact_absence):
        self.begin_cleanup()
        try:
            self.tick()
            require(exact_absence is True, "cleanup_unknown")
        except Exception:
            self.state = "UNSETTLED"
            return {"state": self.state, "reusable": False, "launch_authorized": False}
        self.state = "REVIEW_COMPLETE" if self.index == len(self.ORDER) else "REVIEW_CANCELLED"
        return {"state": self.state, "reusable": False, "review_only": True, "launch_authorized": False}


if __name__ == "__main__":
    raise SystemExit("DRAFT_UNADMITTED: no CLI, provider, SDK or admission binding")
