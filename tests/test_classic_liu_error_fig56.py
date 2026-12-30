import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_liu_error_fig56 as liu


class LiuErrorFig56(unittest.TestCase):
    def test_signed_cancellation(self):
        dp, dl = liu.PSI * 0.01, liu.LD * 0.1
        zero = -dp / dl
        self.assertAlmostEqual(liu.exact_error(zero, dp, dl), 0.0)
        self.assertGreater(abs(liu.exact_error(-3, dp, dl)), abs(liu.exact_error(zero, dp, dl)))
        with self.assertRaises(ValueError):
            liu.approximate_error(0.0, dp, dl)
        self.assertGreater(liu.exact_error(0, dp, dl), 0)

    @unittest.skipUnless(os.environ.get("OEAL_LIU_PDF"), "exact authorized source required")
    def test_original(self):
        r = liu.run(Path(os.environ["OEAL_LIU_PDF"]))
        self.assertEqual(len(r["fig5_analytic_features"]), 16)
        self.assertEqual(r["fig5_eq6_overlap_count"], 16)
        self.assertEqual(r["fig5_eq7_overlap_count"], 4)
        self.assertEqual(r["fig5_eq7_singular_windows"], 2)
        self.assertEqual(len(r["fig6_measured_markers"]), 13)
        self.assertEqual(
            r["fig6_overlap_counts_by_illustrative_case"], {"1": 5, "2": 3, "3": 3, "4": 3}
        )
        for err in r["max_generated_direct_errors"].values():
            self.assertLess(err, 1e-12)
        negative = next(x for x in r["fig6_measured_markers"] if x["id_a_nominal"] == -2)
        positive = next(x for x in r["fig6_measured_markers"] if x["id_a_nominal"] == 2)
        self.assertLess(
            negative["display_percent_interval"][1], positive["display_percent_interval"][0]
        )
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_experiment_reproduction"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "wrong.pdf"
            p.write_bytes(b"not exact source")
            with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                liu.run(p)
