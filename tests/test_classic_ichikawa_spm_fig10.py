import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_ichikawa_spm_fig10 as ichi


class IchikawaSpmFig10(unittest.TestCase):
    def test_scalar_hold_reference(self):
        a, b, r, inductance = ichi.equivalent_zoh(0.6, 0.0035)
        self.assertAlmostEqual((1 - a) / b, r)
        self.assertLess(inductance, 0.0035)
        with self.assertRaises(ValueError):
            ichi.equivalent_zoh(100, 0.00001)

    @unittest.skipUnless(os.environ.get("OEAL_ICHIKAWA_PDF"), "exact authorized source required")
    def test_source(self):
        r = ichi.run(Path(os.environ["OEAL_ICHIKAWA_PDF"]))
        self.assertEqual(len(r["records"]), 5)
        for row in r["records"].values():
            self.assertLess(row["generated_recovery_error"], 1e-12)
            self.assertLess(
                row["scalar_zoh_inverse_sensitivity"]["max_pair_reference_error"], 1e-12
            )
        c = next(
            v
            for v in r["comparisons"]
            if v["first"] == "fig6_no_load" and v["second"] == "fig10_post"
        )
        self.assertFalse(c["L_mH"]["pad2_overlap"])
        self.assertTrue(c["L_mH"]["pad4_overlap"])
        self.assertTrue(all(v["R_ohm"]["pad2_overlap"] for v in r["comparisons"]))
        self.assertTrue(
            all(
                v["nominal_centerline_columns_outside_3deg"] == 0
                for v in r["angle_display"]["fig10_load_change"]
            )
        )
        self.assertTrue(
            all(
                v["centerline_interval_pad2_deg"][1] > 3
                for v in r["angle_display"]["fig10_load_change"]
            )
        )
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_experiment_reproduction"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "wrong.pdf"
            path.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                ichi.run(path)
