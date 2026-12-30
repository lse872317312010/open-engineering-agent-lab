import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_wensing_unilateral import (
    KI,
    V0,
    G,
    effective_mass,
    exact_normal,
    run,
    simulate,
)


class WensingUnilateralTest(unittest.TestCase):
    def test_wrong_source_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                run(p)

    def test_exact_release_flight(self):
        m = effective_mass(3.0, 0.01)
        w = math.sqrt(KI / m)
        release = (math.pi + 2 * math.atan(G / (w * V0))) / w
        x, v, f = exact_normal(release, m, True)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(v, -V0)
        self.assertAlmostEqual(f, 0.0)
        x, v, f = exact_normal(release + V0 / G, m, True)
        self.assertLess(x, 0.0)
        self.assertAlmostEqual(v, 0.0)
        self.assertEqual(f, 0.0)
        x, v, f = exact_normal(release + 2 * V0 / G, m, True)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(v, V0)
        self.assertAlmostEqual(f, 0.0)

    def test_native_central_negative_and_refinement(self):
        bilateral = simulate(3.0, 0.01, False)
        unilateral = simulate(3.0, 0.01, True)
        fine = simulate(3.0, 0.01, True, 1e-5)
        self.assertAlmostEqual(bilateral["first_native_peak_n"], unilateral["first_native_peak_n"])
        self.assertLess(bilateral["min_reaction_n"], -1900)
        self.assertEqual(unilateral["min_reaction_n"], 0)
        self.assertEqual(unilateral["negative_reaction_impulse_ns"], 0)
        self.assertGreater(bilateral["negative_reaction_impulse_ns"], 150)
        self.assertLess(abs(unilateral["first_recontact_s"] - 0.210210814), 1e-6)
        self.assertLess(fine["max_force_error_n"], unilateral["max_force_error_n"])
        self.assertLess(fine["max_total_energy_error_j"], unilateral["max_total_energy_error_j"])

    @unittest.skipUnless(os.environ.get("OEAL_WENSING_PDF"), "authorized exact PDF required")
    def test_source_whole_matrix(self):
        result = run(os.environ["OEAL_WENSING_PDF"])
        rows = result["cases"]
        self.assertEqual(len(rows), 20)
        self.assertEqual(sum(c["native_steps"] for c in rows), 275000)
        self.assertFalse(result["hardware_acceptance"])
        self.assertFalse(result["original_scientific_acceptance"])
        for c in rows:
            self.assertLess(c["matrix_mass_error_kg"], 1e-12)
            self.assertLess(c["compiled_frequency_error_rad_s"], 1e-9)
            self.assertLess(c["peak_sample_abs_error_n"], 0.03)
            self.assertLess(c["max_force_error_n"], 1.1)
            self.assertLess(c["max_total_energy_error_j"], 3e-5)
            self.assertLess(c["normal_impulse_balance_error_ns"], 1e-4)
            if c["unilateral"]:
                self.assertEqual(c["negative_reaction_impulse_ns"], 0)
                self.assertEqual(c["native_recontact_count"], 1)
                self.assertLess(
                    abs(c["first_recontact_s"] - c["conditional_ballistic_recontact_s"]), 3e-6
                )
