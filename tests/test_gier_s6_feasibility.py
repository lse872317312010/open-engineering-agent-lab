import hashlib
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.gier_s6_feasibility import (
    FEM_SHA,
    PDF_SHA,
    UMAX,
    independent_lookup,
    run,
    write_fresh,
)

PDF = os.environ.get("OEAL_GIER_S6_PDF")
FEM = os.environ.get("OEAL_GIER_S6_FEM")


class GierS6Test(unittest.TestCase):
    def test_interpolation_and_domain(self):
        a = np.arange(57 * 57, dtype=float).reshape(57, 57)
        self.assertEqual(independent_lookup(a, -280, -280), a[0, 0])
        self.assertAlmostEqual(independent_lookup(a, -275, -275), np.mean(a[:2, :2]))
        with self.assertRaises(ValueError):
            independent_lookup(a, 281, 0)
        with self.assertRaises(ValueError):
            independent_lookup(a, 0, float("nan"))

    def test_fresh_output_and_source_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.json"
            write_fresh(p, {"test": 1})
            original = p.read_bytes()
            with self.assertRaises(ValueError):
                write_fresh(p, {})
            alias = Path(tmp) / "alias"
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                write_fresh(alias, {})
            alias.unlink()
            with self.assertRaises(ValueError):
                run(p, p)
            self.assertEqual(p.read_bytes(), original)

    @unittest.skipUnless(PDF and FEM, "exact local original sources required")
    def test_actual(self):
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            self.skipTest("optional workbook reader absent")
        p, z = Path(PDF).resolve(), Path(FEM).resolve()
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), PDF_SHA)
        self.assertEqual(hashlib.sha256(z.read_bytes()).hexdigest(), FEM_SHA)
        r = run(p, z)
        t = r["total"]
        self.assertEqual(r["source_rows"], 15048)
        self.assertEqual(t["rows"], 15046)
        self.assertEqual(
            [(x["speed_rpm"], x["target_label_Nm"]) for x in r["excluded"]],
            [(5900, 122.0), (6100, 116.0)],
        )
        self.assertEqual(t["saturated_request_count"], 6784)
        self.assertLess(t["compiled_error_Nm"]["max"], 1e-9)
        self.assertLess(t["compiled_equilibrium_residual_A_s"]["max"], 1e-7)
        self.assertAlmostEqual(t["clamped_label_error_Nm"]["max"], 0.3263017307417)
        self.assertEqual(t["current_strict_over_limit_count"], 0)
        self.assertEqual(t["voltage_strict_over_limit_count"], 1129)
        self.assertEqual(t["voltage_over_limit_0p1V_count"], 872)
        self.assertEqual(t["voltage_over_limit_1V_count"], 0)
        self.assertEqual(t["false_voltage_feasible_mechanical_speed_count"], 1129)
        self.assertEqual(t["target_equivalent_R_over_limit_count"], 9859)
        self.assertEqual(t["wrong_peak_as_rms_over_current_count"], 2218)
        for row in r["finite_sampled_search"]:
            self.assertLessEqual(row["finite_grid"][1]["voltage_peak_V"], UMAX)
            self.assertLessEqual(
                row["finite_grid"][0]["max_sampled_torque_Nm"],
                row["finite_grid"][1]["max_sampled_torque_Nm"],
            )
        self.assertAlmostEqual(r["computed_characteristic_current_A"], 97.35002313399434)
        probe = r["local_dq_voltage_clamp_probes"][0]
        self.assertAlmostEqual(probe["applied_voltage_V"], UMAX)
        self.assertGreater(abs(probe["current_change_A"][0]), 0.03)
        self.assertLess(probe["independent_difference_A"], 2e-6)
        self.assertFalse(r["source_optimizer_reproduced"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), PDF_SHA)
        self.assertEqual(hashlib.sha256(z.read_bytes()).hexdigest(), FEM_SHA)
