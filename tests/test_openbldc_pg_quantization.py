import os
import shutil
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from benchmarks.openbldc_pg_quantization import (
    EDGES,
    RPM,
    grid_observations,
    run,
    synthetic_phase,
)


class OpenBLDCPGTest(unittest.TestCase):
    def test_constant_speed_counterexample(self):
        result = synthetic_phase(Fraction(0))
        self.assertEqual(result["observed_edge_tick_counts"], {9: 2178, 10: 51169})
        self.assertEqual(result["observed_revolution_tick_counts"], {59: 13068, 60: 40274})
        self.assertAlmostEqual(result["mean_rpm"], 1004.1522913543498)
        self.assertAlmostEqual(result["population_std_rpm"], 7.289464731641342)
        self.assertAlmostEqual(result["min_rpm"], 1000)
        self.assertAlmostEqual(result["max_rpm"], 60000 / 59)
        self.assertAlmostEqual(
            result["independent_ideal_uniform_phase_std_rpm"],
            result["population_std_rpm"],
            places=3,
        )
        lo, hi = result["conditional_end_to_end_bracket_rpm"]
        self.assertLess(lo, float(RPM))
        self.assertGreater(hi, float(RPM))

    def test_exact_quantization_boundaries_and_invalid(self):
        ticks, p = grid_observations(RPM, EDGES, Fraction(0))
        self.assertTrue(all(0 <= t - k * p < 1 for k, t in enumerate(ticks)))
        for rpm, n, phase in (
            (Fraction(0), EDGES, Fraction(0)),
            (RPM, 6, Fraction(0)),
            (RPM, EDGES, Fraction(1)),
            (Fraction(10000), EDGES, Fraction(0)),
        ):
            with self.assertRaises(ValueError):
                grid_observations(rpm, n, phase)

    @unittest.skipUnless(os.getenv("OEAL_OPENBLDC_NOTEBOOK_ROOT"), "exact notebook source absent")
    def test_exact_source_and_tamper(self):
        root = Path(os.environ["OEAL_OPENBLDC_NOTEBOOK_ROOT"]).resolve()
        result = run(root)
        self.assertFalse(result["source"]["raw_csv_acquired"])
        self.assertFalse(result["source"]["raw_csv_replayed"])
        self.assertEqual(result["paper_count_increment"], 0)
        self.assertEqual(result["notebook_saved_record"]["source_recorded_rows"], 531304)
        self.assertEqual(result["notebook_saved_record"]["overlapping_six_edge_estimates"], 53342)
        self.assertLess(
            result["synthetic_only"]["independent_uniform_endpoint_diff_sigma_rpm"],
            result["synthetic_only"]["notebook_style_one_tick_over_sqrt2_sigma_rpm"],
        )
        self.assertFalse(result["hardware_acceptance"])
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)
            for n in ("RPM_calculation.ipynb", "README.md", "LICENSE"):
                shutil.copyfile(root / n, copy / n)
            p = copy / "RPM_calculation.ipynb"
            raw = p.read_bytes()
            p.write_bytes(raw.replace(b"1004.1", b"1004.2", 1))
            with self.assertRaises(ValueError):
                run(copy)


if __name__ == "__main__":
    unittest.main()
