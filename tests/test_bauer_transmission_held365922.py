"""Single new held-out condition: primary rejection, no regenerated old validation."""

import os
import tempfile
import unittest
from pathlib import Path

ROOT = os.getenv("OEAL_BAUER_HELD_ROOT")
FROZEN = os.getenv("OEAL_BAUER_HELD_FROZEN")


class BauerNewTrial(unittest.TestCase):
    def test_guards(self):
        from benchmarks import bauer_transmission_held365922 as b

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dummy.json"
            p.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "frozen training digest"):
                b.report(p, "bad", p, p, p)
            with self.assertRaises(FileExistsError):
                b.publish(p, {})
            self.assertEqual(p.read_bytes(), b"{}")

    @unittest.skipUnless(ROOT and FROZEN, "optional private exact source and frozen coefficients")
    def test_exact_single_held_trial(self):
        from benchmarks import bauer_transmission_held365922 as b

        root = Path(ROOT)
        r = b.report(
            FROZEN,
            b.FROZEN_SHA,
            root / "metadata.json",
            root / "validation-365922.csv",
            root / "OEAL-Bauer-DaRUS-4454-subset-author-inputs.zip",
        )
        self.assertTrue(r["inside_selected_hull"])
        self.assertEqual(r["native_attempted_conditions"], 1)
        self.assertEqual(r["native_rejected_conditions"], 1)
        self.assertEqual(r["native_guarded_points"], 0)
        self.assertEqual([v["harmonic"] for v in r["negative_harmonics"]], [13, 276])
        self.assertEqual(r["nearest_training_id"], 366057)
        self.assertLess(r["diagnostic_component_max_parity"], 1e-11)
        self.assertFalse(r["offset_applied"])
        self.assertFalse(r["old_validation_replayed"])
        self.assertAlmostEqual(
            r["models"]["source_like_fft_ap"]["offset_excluded_rmse_rad"],
            1.955077312692314e-5,
            places=12,
        )
        self.assertGreater(r["models"]["source_like_fft_ap"]["full_rmse_rad"], 1e-4)
