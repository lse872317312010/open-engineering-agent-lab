import json
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import zhou_variable_flux as z


class ZhouVariableFluxTests(unittest.TestCase):
    def test_gain_branches_and_unobservable_cases(self):
        self.assertEqual(z.update_gain(50000, 1.0, 1.0), 40000)
        self.assertAlmostEqual(z.update_gain(50000, -0.5, 1.0), 55000)
        self.assertEqual(z.update_gain(50000, -1.0, 1.0), 50000)
        self.assertEqual(z.update_gain(z.GMAX, -0.5, 1.0), z.GMAX)
        self.assertEqual(z.update_gain(z.GMIN, 1.0, 1.0), z.GMIN)
        with self.assertRaises(ValueError):
            z.update_gain(z.GMIN - 1, 0, 1)
        with self.assertRaises(ValueError):
            z.update_gain(z.GMIN, 0, -1)
        negative = z.numerical_negative()
        self.assertTrue(negative["opposite_stays"])
        self.assertTrue(negative["zero_state_stays"])
        self.assertEqual(negative["epsilon_zero"], 0)
        self.assertEqual(negative["zero_delta_gain"], z.GMIN)
        self.assertEqual(negative["angle_eigenvalue_at_standstill"], 1)

    def test_source_arithmetic_and_native(self):
        source = z.source_numbers()
        self.assertGreater(source["rated_peak_current_a"], 15 * math.sqrt(2))
        self.assertGreater(source["speed_conservative_separation_rpm"][0], 0)
        self.assertLess(source["speed_conservative_separation_rpm"][-1], 0)
        replay = z.native(100)
        self.assertEqual(replay["observer_epochs"], 2400)
        self.assertLess(replay["independent_max_a"], 1e-6)
        self.assertLess(replay["compiler_max_wb"], 1e-12)
        rows = {(b["init"], b["mode"], b["epoch"]): b for b in replay["branches"]}
        self.assertNotEqual(
            rows["offset", "adaptive", "prior_applied"]["mean_gain"],
            rows["offset", "adaptive_next", "prior_applied"]["mean_gain"],
        )
        self.assertNotEqual(
            rows["offset", "fixed", "prior_applied"]["angle_rms_rad"],
            rows["offset", "fixed", "future_command"]["angle_rms_rad"],
        )

    def test_exact_source_and_full_fixture_when_available(self):
        with tempfile.TemporaryDirectory() as d:
            x = Path(d) / "wrong.pdf"
            x.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "count mismatch"):
                z.pin(x)
            with x.open("wb") as f:
                f.truncate(z.PDF_SIZE)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                z.pin(x)
        pdf = os.environ.get("OEAL_ZHOU_PDF")
        if pdf:
            self.assertIn("oversized", z.pin(Path(pdf)))
        fixture = os.environ.get("OEAL_ZHOU_RESULT")
        if fixture:
            r = json.loads(Path(fixture).read_text())
            self.assertEqual(r["pdf_sha256"], z.PDF_SHA)
            self.assertEqual(r["native"]["held_intervals"], 110000)
            self.assertEqual(r["native"]["observer_epochs"], 2640000)
            self.assertFalse(r["scientific_acceptance"])
            self.assertLess(r["native"]["independent_max_a"], 1e-6)
            self.assertLess(r["native"]["compiler_max_wb"], 1e-12)
            self.assertEqual(len(r["native"]["branches"]), 24)


if __name__ == "__main__":
    unittest.main()
