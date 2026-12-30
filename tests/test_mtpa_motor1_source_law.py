import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.mtpa_motor1_source_law import (
    IMAX,
    PDF_SHA,
    VARIANTS,
    fits,
    optimum,
    run,
    write_fresh,
)

PDF = os.environ.get("OEAL_MTPA_MOTOR1_PDF")


class Motor1SourceLawTest(unittest.TestCase):
    def test_root_and_domain(self):
        for radius in (0.5, 6, 9, 12):
            for coeff in VARIANTS.values():
                x = optimum(radius, 0.02624, coeff)
                self.assertLess(x["root_formula_error_A"], 1e-10)
                self.assertGreaterEqual(
                    x["reference_model_torque_Nm"] + 1e-9, x["finite_grid_lower_bound_Nm"]
                )
        for q in (-1, IMAX + 0.1, float("nan")):
            with self.assertRaises(ValueError):
                fits(q, VARIANTS["Lq_and_PM"])
        with self.assertRaises(ValueError):
            optimum(IMAX + 0.1, 0.02624, VARIANTS["Lq_and_PM"])

    def test_output_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.json"
            write_fresh(p, {"test": 1})
            before = p.read_bytes()
            with self.assertRaises(ValueError):
                write_fresh(p, {})
            alias = Path(tmp) / "alias"
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                write_fresh(alias, {})
            alias.unlink()
            with self.assertRaises(ValueError):
                run(p)
            self.assertEqual(p.read_bytes(), before)

    @unittest.skipUnless(PDF, "exact source required")
    def test_source(self):
        p = Path(PDF).resolve()
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), PDF_SHA)
        r = run(p)
        self.assertEqual(len(r["records"]), 96)
        self.assertEqual(r["source_rated_current_A"], 12.0)
        self.assertTrue(r["source_rated_current_peak_or_rms_unknown"])
        self.assertEqual(r["conditional_peak_current_cap_A"], 12.0)
        self.assertNotIn("source_rated_peak_current_A", r)
        self.assertAlmostEqual(r["max_calculated_gain_high_current_percent"], 0.07668055292266995)
        self.assertFalse(r["source_2p1_gain_match"])
        self.assertAlmostEqual(r["fit_iq2_pm_Wb"], 0.42282)
        self.assertEqual(r["source_motor1_measured_at_iq2_pm_Wb"], 0.4214)
        for speed, n in ((0, 0), (600, 0), (800, 183)):
            count = sum(
                not c["plant_cases"][str(speed)]["voltage_feasible"]
                for row in r["records"]
                for c in row["cases"].values()
            )
            self.assertEqual(count, n)
        for row in r["records"]:
            for c in row["cases"].values():
                self.assertLess(abs(c["reference"]["independent_angular_derivative_Nm_rad"]), 1e-7)
                for v in c["plant_cases"].values():
                    self.assertLess(v["independent_torque_error_Nm"], 1e-10)
                    self.assertLess(v["equilibrium_current_derivative_A_s"], 1e-9)
        p0 = r["local_clamp"]["clipped_probe"]
        self.assertGreater(p0["requested_voltage_V"], p0["applied_voltage_V"])
        self.assertGreater(abs(p0["current_change_A"][0]), 0.03)
        self.assertLess(p0["independent_difference_A"], 1e-9)
        self.assertFalse(r["source_optimizer_or_hardware_reproduced"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), PDF_SHA)
