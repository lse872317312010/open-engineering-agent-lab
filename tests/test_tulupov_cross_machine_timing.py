"""Exact source gated Table5/6/8 checks, optional author archive."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

SOURCE = os.getenv("OEAL_TULUPOV_CROSS_SOURCE")
AVAILABLE = importlib.util.find_spec("openpyxl") and importlib.util.find_spec("numpy")


class TulupovCrossMachine(unittest.TestCase):
    def test_source_and_output_reject(self):
        from benchmarks import tulupov_cross_machine_timing as b

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with self.assertRaises(ValueError):
                b.publish(p, p / "result.json")
            with self.assertRaises(ValueError):
                b.assets(p)

    @unittest.skipUnless(SOURCE and AVAILABLE, "optional exact source and Excel reader")
    def test_actual_source(self):
        from benchmarks import tulupov_cross_machine_timing as b

        r = b.report(Path(SOURCE))
        self.assertEqual(r["native_static_arithmetic_count"], 937)
        self.assertLess(r["native_max_parity_Nm"], 1e-9)
        self.assertEqual(sum(sum(t["rounded_match"]) for t in r["table5"].values()), 30)
        self.assertEqual(sum(t["full_span_rounds_to_print"] for t in r["table5"].values()), 4)
        self.assertFalse(r["table5"]["MathWorks"]["full_span_rounds_to_print"])
        self.assertEqual(sum(sum(t["rounded_match"]) for t in r["table6"]), 25)
        self.assertEqual(sum(sum(t["rounded_match"]) for t in r["table8"].values()), 15)
        self.assertEqual(r["table6_rejected"], {"6000": 1})
        self.assertGreater(r["wrong_sqrt2_current_offgrid"]["rmse_Nm"], 79)
        self.assertLess(r["table8"]["LUT_DQ"]["intercept_us"], 0)
        self.assertAlmostEqual(
            r["table6_speed_change"]["6000"]["mean_MC_change_Nm"], -0.903912827, places=7
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "result.json"
            b.publish(SOURCE, p)
            original = p.read_bytes()
            b.publish(SOURCE, p, verify_only=True)
            self.assertEqual(p.read_bytes(), original)
            with self.assertRaises(FileExistsError):
                b.publish(SOURCE, p)
            p.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                b.publish(SOURCE, p, verify_only=True)
