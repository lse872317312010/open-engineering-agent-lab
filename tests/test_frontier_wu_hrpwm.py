"""Wu source pulse interval and bounded native loop checks."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.frontier_wu_hrpwm import (
    clocks,
    compare,
    compile_pi,
    native_case,
    replay,
    timing_audit,
    verify_pdf,
)


class WuHRPWMTest(unittest.TestCase):
    def test_every_source_compare_transition_boundary(self):
        r = timing_audit()
        self.assertEqual(r["valid_commands"], 15982)
        self.assertEqual(r["audited_boundary_bits"], 926552)
        self.assertEqual(r["appendix_interval_mismatches"], 0)
        self.assertEqual(r["literal_eq19_ambiguous_commands"], 9988)

    def test_source_domain_and_clock_mismatch(self):
        for n in (8, 15991, -1, 9.0, True):
            with self.assertRaises(ValueError):
                compare(n)
        self.assertEqual(compare(9), (4, 13, 9, 8))
        self.assertEqual(compare(15990), (7995, 8003, 8000, 7998))
        d = clocks()
        self.assertAlmostEqual(d["pwm_s"], 12.8e-6)
        self.assertGreater(d["half_line_Ts_from_Ki_s"], d["half_line_Ts_from_Kp_s"])
        self.assertAlmostEqual(d["cic_group_delay_s"], 19.125e-6)

    def test_compiler_update_is_candidate_not_source_timing(self):
        m = compile_pi(12.8e-6)
        out = m.step(dict(ed=0.1, eq=0.2))
        self.assertAlmostEqual(out["outputs"]["ud"], 0.1 * (11.849 + 3081.6 * 12.8e-6))
        self.assertAlmostEqual(out["state"]["zq"], 0.2 * 3081.6 * 12.8e-6)

    def test_reject_wrong_source_before_optional_numpy(self):
        with (
            tempfile.TemporaryDirectory() as d,
            self.assertRaisesRegex(ValueError, "wrong original"),
        ):
            verify_pdf(Path(d) / "bad.pdf")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "optional native numerical dependency")
    def test_native_quantization_and_clock_sensitivity(self):
        fine = native_case(0.1, 0.8e-9, 1)
        coarse = native_case(0.1, 6.4e-9, 1)
        slower = native_case(0.1, 6.4e-9, 2)
        self.assertLess(fine["max_native_error_A"], 1e-12)
        self.assertLess(fine["tail_q_pp_mA"], coarse["tail_q_pp_mA"])
        self.assertGreater(slower["tail_q_pp_mA"], coarse["tail_q_pp_mA"])
        self.assertEqual(fine["ticks"], 600)

    @unittest.skipUnless(
        os.environ.get("OEAL_WU_HRPWM_PDF") and importlib.util.find_spec("numpy"),
        "optional actual original PDF and native dependency",
    )
    def test_source_table_and_conditional_limits(self):
        d = replay(Path(os.environ["OEAL_WU_HRPWM_PDF"]))
        self.assertEqual(len(d["conditional_native"]), 30)
        self.assertEqual(sum(r["ticks"] for r in d["conditional_native"]), 18000)
        self.assertAlmostEqual(d["original_table6"][1]["calculated_pct"], 65.9090909090909)
        # Rounded table values differ from author reported percentage; no adjustment.
        self.assertEqual(d["original_table6"][1]["reported_pct"], 64)
        self.assertFalse(d["original_closed_loop_acceptance"])
        self.assertFalse(d["independent_hardware_acceptance"])
