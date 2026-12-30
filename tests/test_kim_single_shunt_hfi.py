"""Source geometry, voltage and measurement-epoch regression."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import kim_single_shunt_hfi as kim


class KimShunt(unittest.TestCase):
    def test_literal_rejection_and_candidate(self):
        with self.assertRaisesRegex(ValueError, "dimensions differ"):
            kim.compile_geometry(True)
        model = kim.compile_geometry()
        out = model.step({"vmin": kim.VQ_MIN, "vh": 50.0, "vref": 50.0}, {})["outputs"]
        self.assertAlmostEqual(out["q"], 6.06217782649, places=10)
        self.assertAlmostEqual(out["radicand"] + out["q"] ** 2, 2500.0)
        h, _, _ = kim.rvi_geometry(50.0, 50.0, 60)
        self.assertAlmostEqual(np.linalg.norm(h), 50.0)
        h, _, _ = kim.rvi_geometry(25.0, 50.0, 60)
        active = [d for s, d in kim.half_schedule(2 * h, True, True) if sum(s) in (1, 2)]
        self.assertAlmostEqual(min(active), 3.5e-6)

    def test_comparator_and_source_guards(self):
        h, _, _ = kim.rvi_geometry(50.0, 50.0, 60)
        for polarity, first_short in (("below", True), ("above_inverted_threshold", False)):
            active = [
                d for s, d in kim.half_schedule(2 * h, True, True, polarity) if sum(s) in (1, 2)
            ]
            self.assertEqual(active[0] < active[1], first_short)
            self.assertAlmostEqual(min(active), 7e-6)
        with self.assertRaisesRegex(ValueError, "infeasible"):
            kim.half_schedule([500.0, 0.0])
        with self.assertRaisesRegex(ValueError, "amplitude"):
            kim.rvi_geometry(50.0, 0.0, 60)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.pdf"
            path.write_bytes(b"%PDF- incorrect source")
            with patch.object(kim, "ingest_source") as intake:
                with self.assertRaisesRegex(ValueError, "exact original"):
                    kim.run(path)
                intake.assert_not_called()

    def test_native_late_sampling_distinct_epochs(self):
        try:
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("optional independent SciPy reference")
        h, _, _ = kim.rvi_geometry(50.0, 50.0, 60)
        args = (np.zeros(2), 2 * h, 0.0, 0.0, True, 1e-6)
        late = kim.acquisition(*args, False, "above_inverted_threshold")
        early = kim.acquisition(*args, True, "above_inverted_threshold")
        self.assertAlmostEqual(late["sample_spacing_us"], 7.0)
        self.assertGreater(early["sample_spacing_us"], 46.0)
        self.assertLess(late["second_epoch_error_a"], early["second_epoch_error_a"])
        self.assertGreater(late["midpoint_error_a"], early["midpoint_error_a"])
        self.assertLess(late["independent_current_error_a"], 1e-10)
        self.assertLess(late["voltage_balance_error_vs"], 1e-12)
        h, _, _ = kim.rvi_geometry(25.0, 50.0, 60)
        self.assertEqual(
            kim.acquisition(np.zeros(2), 2 * h, 0.0, 0.0, True, 1e-6)["status"],
            "sampling_window_reject",
        )
