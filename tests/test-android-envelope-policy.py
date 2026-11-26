"""Synthetic N450 boundary tests. Never import a runtime adapter or use a device."""

from pathlib import Path
import runpy
import unittest


P = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                      "scripts/kandev-android-envelope-policy.py"))
Reject = P["Rejected"]


def binding():
    return dict(P["INPUT"], launch_id="11111111-1111-4111-8111-111111111111",
                job_id="22222222-2222-4222-8222-222222222222",
                runner_sha256="a" * 64, payload_sha256="b" * 64)


def kernel():
    return {"cpu.max": "200000 100000", "memory.max": str(4 * 1024**3),
            "memory.swap.max": "0", "pids.max": "128"}


class AndroidPolicyTests(unittest.TestCase):
    def test_valid_synthetic_sample_never_admits_execution(self):
        result = P["review"](binding(), binding(), kernel(), dict(P["CONTAINMENT"]),
                             dict(P["WRITABLE_CAPS"]))
        self.assertEqual(result["synthetic_policy_checks"], "PASS")
        self.assertEqual(result["native_execution"], "UNADMITTED")
        self.assertIs(result["launch_authorized"], False)
        self.assertIs(result["runtime_attested"], False)

    def test_measured_n450_unbounded_values_reject_independently(self):
        for field, value in {"cpu.max": "max 100000", "memory.max": "max",
                             "memory.swap.max": "max", "pids.max": "70930"}.items():
            with self.subTest(field=field), self.assertRaises(Reject):
                P["check_kernel"](dict(kernel(), **{field: value}))

    def test_over_limits_and_malformed_kernel_values_reject(self):
        bad = {"cpu.max": ["200001 100000", "0 100000", "1 0", "1 -1", "1 1 extra"],
               "memory.max": [str(4 * 1024**3 + 1), "0", True, 4096, "1" * 1000],
               "memory.swap.max": ["1", "-1"], "pids.max": ["129", "0", "1.0"]}
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(Reject):
                    P["check_kernel"](dict(kernel(), **{field: value}))

    def test_lower_finite_kernel_limits_pass(self):
        P["check_kernel"]({"cpu.max": "1 100000", "memory.max": "1",
                            "memory.swap.max": "0", "pids.max": "1"})

    def test_missing_kernel_controller_rejects(self):
        for key in kernel():
            sample = kernel()
            del sample[key]
            with self.subTest(key=key), self.assertRaises(Reject):
                P["check_kernel"](sample)

    def test_changed_owner_session_job_or_payload_rejects(self):
        for key in binding():
            observed = binding()
            observed[key] = "changed"
            with self.subTest(key=key), self.assertRaises(Reject):
                P["check_binding"](binding(), observed)
        for key, value in [("runner_sha256", "0" * 64), ("payload_sha256", None),
                           ("launch_id", ""), ("session_id", "another-session")]:
            sample = dict(binding(), **{key: value})
            with self.subTest(key=key), self.assertRaises(Reject):
                P["check_binding"](sample, sample)

    def test_each_missing_or_changed_containment_requirement_rejects(self):
        for key, value in P["CONTAINMENT"].items():
            for replacement in [None, not value if type(value) is bool else "unexpected"]:
                sample = dict(P["CONTAINMENT"], **{key: replacement})
                with self.subTest(key=key, value=replacement), self.assertRaises(Reject):
                    P["check_containment"](sample)
            sample = dict(P["CONTAINMENT"])
            del sample[key]
            with self.subTest(missing=key), self.assertRaises(Reject):
                P["check_containment"](sample)

    def test_existing_serials_shared_adb_and_host_network_reject(self):
        for key, value in [("serial", "emulator-5554"), ("serial", "emulator-5556"),
                           ("adb_endpoint", "127.0.0.1:5038"), ("network_mode", "host"),
                           ("host_sockets", ("docker.sock",)), ("inherited_fds", (0, 1, 2, 3)),
                           ("inherited_fds", (False, True, 2)), ("privileged", 0)]:
            with self.subTest(key=key, value=value), self.assertRaises(Reject):
                P["check_containment"](dict(P["CONTAINMENT"], **{key: value}))

    def test_direct_execution_has_no_launch_interface(self):
        with self.assertRaisesRegex(SystemExit, "SOURCE_ONLY_UNADMITTED"):
            runpy.run_path(str(Path(__file__).resolve().parents[1] /
                              "scripts/kandev-android-envelope-policy.py"), run_name="__main__")

    def test_all_writable_data_mounts_have_one_aggregate_budget(self):
        P["check_writable_mounts"](dict(P["WRITABLE_CAPS"]))
        for caps in [{}, {"/scratch": 8 * 1024**3, "/dev/shm": 64 * 1024**2},
                     dict(P["WRITABLE_CAPS"], **{"/tmp": 1}),
                     dict(P["WRITABLE_CAPS"], **{"/scratch": True})]:
            with self.subTest(caps=caps), self.assertRaises(Reject):
                P["check_writable_mounts"](caps)

    def test_output_budget_is_shared_across_streams_and_artifacts(self):
        used = 0
        # Synthetic stdout, stderr, logcat, screenshot and final receipt bytes.
        for size in [10, 20, 30, 40, P["LIMITS"]["output_bytes"] - 100]:
            used = P["charge_output"](used, size)
        self.assertEqual(used, 50 * 1024**2)
        with self.assertRaises(Reject):
            P["charge_output"](used, 1)
        for value in [-1, True, 1.1]:
            with self.subTest(value=value), self.assertRaises(Reject):
                P["charge_output"](0, value)

    def test_phase_deadlines_stop_at_boundary(self):
        for phase in ["prepare", "startup", "run", "cleanup"]:
            limit = P["LIMITS"][phase + "_ms"]
            self.assertEqual(P["remaining_ms"](phase, 0, 0, limit - 1), 1)
            with self.subTest(phase=phase), self.assertRaises(Reject):
                P["remaining_ms"](phase, 0, 0, limit)

    def test_whole_deadline_reserves_cleanup_and_cannot_reset_per_phase(self):
        self.assertEqual(P["remaining_ms"]("run", 0, 860_000, 869_999), 1)
        with self.assertRaises(Reject):
            P["remaining_ms"]("run", 0, 870_000, 870_000)
        self.assertEqual(P["remaining_ms"]("cleanup", 0, 870_000, 899_999), 1)
        with self.assertRaises(Reject):
            P["remaining_ms"]("cleanup", 0, 899_999, 900_000)
        for times in [(2, 1, 3), (0, 2, 1), (0, 0, -1), (0, 0, True)]:
            with self.subTest(times=times), self.assertRaises(Reject):
                P["remaining_ms"]("run", *times)


if __name__ == "__main__":
    unittest.main()
