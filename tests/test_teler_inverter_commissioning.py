import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import teler_inverter_commissioning as t


class TestTelerInverterCommissioning(unittest.TestCase):
    def test_native_and_guard(self):
        physical = t.native_one(4, 4 * t.R_IC, t.R_IC, 0.0001)
        self.assertAlmostEqual(physical["final_a"], 4.0)
        self.assertIsNone(physical["guard_stop"])
        wrong = t.native_one(4, 27.0, t.R_VCS, 0.0001)
        self.assertLess(wrong["max_reference_error_a"], 1e-8)
        self.assertIsNotNone(wrong["guard_stop"])
        self.assertEqual(wrong["final_q_a"], 0.0)
        with self.assertRaises(ValueError):
            t.native_one(7.0, 5.0, t.R_IC, 0.0001)

    def test_pin_negative(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"not source")
            with self.assertRaisesRegex(ValueError, "exact PDF"):
                t.figure(p)

    def test_exact_source(self):
        pdf = os.environ.get("OEAL_TELER_IC_PDF")
        rgb = os.environ.get("OEAL_TELER_IC_RGB")
        if not pdf:
            self.skipTest("exact operator-local PDF absent")
        r = t.result(Path(pdf), Path(rgb) if rgb else None)
        self.assertEqual(r["native_case_count"], 96)
        self.assertEqual(r["native_hold_count"], 4915)
        self.assertEqual(r["native_guard_stops"], 28)
        self.assertLess(r["native_reference_max_error_a"], 2e-10)
        self.assertEqual(r["epoch_witness_native_holds"], 4)
        for epoch in r["epoch_witness"]:
            self.assertGreater(epoch["difference_a"], 0)
            self.assertLess(epoch["reference_error_a"], 1e-12)
        self.assertTrue(r["inverse_timing"]["high_current_intersection_nonempty"])
        self.assertFalse(r["inverse_timing"]["all_current_intersection_nonempty"])
        lo, hi = r["source_display"][4]["voltage_v"]["post"]
        self.assertLess(lo, 5.4)
        self.assertGreater(hi, 5.4)
