"""Independent source-bound static and negative controls."""

import unittest

from benchmarks import frontier_wolf_iskandar_friction as w


class WolfIskandarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = w.run()

    def test_scoped_result(self):
        row = self.result
        self.assertEqual(row["native_static_count"], 1659)
        self.assertLess(row["max_reference_error_Nm"], 1e-14)
        self.assertEqual(row["measured_raw_rows"], 0)
        self.assertFalse(row["hardware_acceptance"])
        self.assertFalse(row["full_dynamic_model_reproduced"])
        self.assertFalse(row["original_numeric_MSE_reproduced"])
        self.assertEqual(row["source_transcription_sha256"], w.TRANS_SHA)
        self.assertEqual(row["model_description_sha256"], w.MODEL_SHA)
        self.assertTrue(row["reducer_display"]["ratio_compatible"])

    def test_retained_display_mismatch(self):
        counts = [
            sum(r["central_intersects_display"] for r in x["display_checks"])
            for x in self.result["static_cases"]
        ]
        self.assertEqual(counts, [5, 8, 4])
        b = self.result["reducer_display"]["visually_implied_ratio_range"]
        self.assertLess(b[0], .42)
        self.assertGreater(b[1], .42)

    def test_correlation_negative_controls(self):
        for r in self.result["synthetic_correlation"]["cases"]:
            e = r["relative_error"]
            if r["mode"] == "closed_static":
                self.assertAlmostEqual(e, 0., places=12)
            elif r["mode"] == "open_endpoint":
                self.assertGreater(e, .34)
            elif r["mode"] == "history_dependent":
                self.assertGreater(e, .64)
            elif r["mode"] == "manufacturer_kt":
                self.assertAlmostEqual(e, .13/w.KT-1., places=12)
            else:
                self.fail("unreviewed correlation branch")
        z = self.result["printed_eq8_signed_denominator_witness"]
        self.assertGreater(z["negative_velocity_literal_growth"], 1.)
        self.assertLess(z["magnitude_denominator_relaxation"], 1.)

    def test_invalid_conditions(self):
        m, _ = w.model()
        for case, v, p in (
            (4, 1., w.TABLE[0]), (1, float("nan"), w.TABLE[0]),
            (2, 1., w.TABLE[0]), (1, 1., (.01, .02, 2., .0001)),
            (2, 1., (.0325, .0145, 2.893, .0015, -1.)),
        ):
            with self.subTest(case=case, p=p), self.assertRaises(ValueError):
                w.evaluate(m, case, v, p)
