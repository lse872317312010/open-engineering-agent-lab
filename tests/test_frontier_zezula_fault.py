import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.frontier_zezula_fault import (
    coefficients,
    compiled_probe,
    replay,
    verify_inputs,
)


class ZezulaFaultTest(unittest.TestCase):
    def test_compiler_matches_scalar_solution_and_wrong_epoch(self):
        report = compiled_probe()
        self.assertEqual(report["ticks"], 640)
        self.assertLess(report["max_abs_A"], 1e-12)
        self.assertGreater(report["wrong_epoch_max_A"], 0.1)

    def test_invalid_fault_domain(self):
        for sigma, resistance in (
            (0, 0.1),
            (1, 0.1),
            (0.24, -1),
            (0.24, math.nan),
            (math.nan, 0.1),
        ):
            with self.subTest(sigma=sigma, resistance=resistance), self.assertRaises(ValueError):
                coefficients(sigma, resistance)

    def test_bad_source_rejected_before_optional_decoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                verify_inputs(Path(tmp))

    @unittest.skipUnless(
        os.environ.get("OEAL_ZEZULA_SOURCE") and importlib.util.find_spec("matio"),
        "optional pinned original source/decoder",
    )
    def test_actual_paired_log(self):
        report = replay(Path(os.environ["OEAL_ZEZULA_SOURCE"]))
        d = report["source_comparison"]
        self.assertAlmostEqual(d["reduction_percent"]["Pin"], 22.28360624915502, places=8)
        self.assertAlmostEqual(d["reduction_percent"]["Pseg"], 18.288361123690034, places=8)
        for run in d["paired_runs"].values():
            self.assertEqual(run["Pin"]["counts"], [20, 20])
            self.assertEqual(run["Pout"]["counts"], [10000, 10000])
            self.assertLess(
                run["eq2_issued_voltage_one_step_rms_A"], run["eq2_zero_order_baseline_rms_A"]
            )
            self.assertLess(max(run["eq3_rms_A"]["true_sigma"]), 0.08)
            self.assertGreater(min(run["eq3_rms_A"]["swapped_trig_negative"]), 0.65)
            self.assertGreater(run["angle_clock"]["median_angle_speed_rad_s"], 1300)
        self.assertFalse(report["hardware_acceptance"])
