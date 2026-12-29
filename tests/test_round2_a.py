"""Independent checks for round2 A paper-boundary candidates."""

import unittest

from benchmarks.fang_timing_limits import simulate
from benchmarks.hu_full_delay import trial as hu_trial
from benchmarks.reproduce_hu_fscd import Case, paper_parts
from benchmarks.wang_disturbance_probe import trial as wang_trial
from benchmarks.yuan_rotation_residual import probe


class Round2A(unittest.TestCase):
    def test_fang_delay_feedback_and_saturation(self):
        base = simulate("issue", "raw", 0., 48.)
        step = simulate("issue", "raw", .1, 48.)
        cols = step["trace"]["columns"]
        d, q = cols.index("measured_d_a"), cols.index("measured_q_a")
        delta = [abs(complex(a[d] - b[d], a[q] - b[q]))
                 for a, b in zip(base["trace"]["samples"], step["trace"]["samples"], strict=True)]
        self.assertLess(max(delta[:52]), 1e-10)
        self.assertGreater(delta[52], .01)
        raw = simulate("issue", "raw", 2., 48.)
        applied = simulate("issue", "applied", 2., 48.)
        load = simulate("load", "applied", 2., 48.)
        for record in (raw, applied, load):
            self.assertEqual(record["status"], "completed_hypothesis")
            self.assertGreater(record["metrics"]["clipped_ticks"], 0)
            self.assertLess(record["metrics"]["max_native_error_a"], 1e-9)
            self.assertLess(record["metrics"]["max_controller_error_v"], 1e-9)
            self.assertEqual(record["metrics"]["max_replay_error_v"], 0)
            self.assertEqual(record["scientific_acceptance"], "not_evaluated")
        self.assertGreater(raw["metrics"]["max_prior_vs_applied_v"], 100)
        self.assertGreater(applied["metrics"]["max_terminal_tracking_error_a"], .005)
        self.assertLess(load["metrics"]["max_terminal_tracking_error_a"], 1e-6)
        blocked = simulate("load", "applied", 2., 24.)
        self.assertEqual(blocked["status"], "blocked_equilibrium")
        self.assertNotIn("trace", blocked)

    def test_hu_full_delay_and_adjacent(self):
        for n, ts in ((2, .0001), (4, .001)):
            adjacent = hu_trial(n, ts, n - 1)
            endpoint = hu_trial(n, ts, n)
            # Preserve the old Eq. (16) failure independently of the new Y2-only branch.
            m = endpoint["m"]
            with self.assertRaises(ZeroDivisionError):
                _ = 1 + m / (n - m)
            self.assertEqual(endpoint["legacy_status"], "legacy_endpoint_now_supported")
            case = Case(.57, .00375, 125., ts, n, m)
            _, p1, p2, commands = paper_parts(case, True)
            self.assertEqual(p1, 0)
            self.assertEqual(commands[2:], (p2.conjugate(), 0j))
            self.assertEqual(adjacent["first_application"], [10, n - 1, "u1"])
            self.assertEqual(endpoint["first_application"], [11, 0, "u2"])
            self.assertEqual(adjacent["first_response"], 11)
            self.assertEqual(endpoint["first_response"], 12)
            self.assertFalse(any(s["command"] == "u1" for s in endpoint["subslots"]))
            self.assertLess(endpoint["max_reduced_error_a"], 1e-9)
            self.assertLess(endpoint["max_native_error_a"], 1e-9)
            self.assertGreater(endpoint["voltage_margin_v"], 0)
            self.assertEqual(endpoint["scientific_acceptance"], "not_evaluated")

    def test_wang_correct_disturbance_port(self):
        for hz in (50, 200):
            for design in (1, 2):
                for port in ("issued_voltage", "sensor"):
                    record = wang_trial(hz, design, port)
                    self.assertLess(record["max_native_error_a"], 1e-9)
                    self.assertGreater(record["incorrect_denominator_error_a"], .01)
                    self.assertEqual(record["max_replay_error_v"], 0)
                    self.assertEqual(record["scientific_acceptance"], "not_evaluated")
                    trace = record["trace"]["samples"]
                    self.assertLess(max(abs(complex(row[1], row[2])) for row in trace[:12]), 1e-9)
                    self.assertGreater(abs(complex(trace[12][1], trace[12][2])), .001)

    def test_yuan_coordinate_residual(self):
        result = probe()
        self.assertLess(result["max_corrected_error_v"], 1e-10)
        self.assertGreater(result["max_incorrect_epoch_error_v"], 10)
        for row in result["rows"]:
            if not row["clipped"] or not row["rpm"]:
                self.assertLess(row["incorrect_epoch_error_v"], 1e-10)
        self.assertEqual(result["closed_loop_admission"], "blocked")
