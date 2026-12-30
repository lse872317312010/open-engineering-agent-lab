import os
import unittest

from benchmarks import classic_briz_l_sensitivity as m


class BrizLSourceSensitivityTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_BRIZ_PDF"), "source absent")
    def test_source_display_robustness(self):
        r = m.run(os.environ["OEAL_BRIZ_PDF"])
        rows = r["rows"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(v["native_steps"] for a in rows for v in a["checks"]), 120000)
        self.assertLess(max(v["native_max_current_error"] for a in rows for v in a["checks"]), 1e-9)
        self.assertLess(
            max(v["independent_matrix_difference"] for a in rows for v in a["checks"]), 1e-12
        )
        for a in rows:
            px = max(
                v[k]
                for v in a["checks"]
                for k in ("nearest_unlabeled_mag_ink_px", "nearest_unlabeled_phase_ink_px")
            )
            self.assertLess(px, 1 if a["branch"] == "estimate" else 3)
        for a in r["label_order"]:
            self.assertEqual(a["high_label_magnitude_greater"], a["branch"] == "estimate")
            self.assertEqual(a["high_label_phase_greater"], a["branch"] == "estimate")
        self.assertEqual(
            [a["peak_frequency_hz"] for a in r["conditional_sensitivity"]], [293, 340, 379, 421]
        )
        self.assertFalse(r["hardware_acceptance"])
