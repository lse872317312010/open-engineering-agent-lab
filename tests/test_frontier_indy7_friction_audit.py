"""Portable Indy7 source audit arithmetic and optional exact PDF replay."""

import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_indy7_friction_audit as i


class Indy7Tests(unittest.TestCase):
    def test_models_and_rounding(self):
        m, b, s = i.models()
        self.assertEqual(s["source_sha256"], i.SOURCE_SHA)
        result = m.step({"cold": .0068, "hot": .1295}, {})["outputs"]["ratio"]
        self.assertAlmostEqual(result, -1804.4117647058824, places=10)
        lo, hi = i.ratio_interval("0.0068", "0.1295", True)
        self.assertGreater(lo, 1700.)
        self.assertLess(hi, 1900.)
        r = i.bristle_audit(b)
        self.assertEqual(r["native_bristle_hold_ticks"], 5400)
        self.assertEqual(r["euler_unstable_conditional_cases"], 8)
        self.assertEqual(r["literal_negative_power_cases"], 54)
        self.assertEqual(r["odd_extension_negative_power_cases"], 0)
        self.assertLess(r["independent_bristle_torque_max_Nm"], 1e-10)

    def test_pdf_identity_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bad.pdf"
            with self.assertRaisesRegex(ValueError, "incorrect Indy7 PDF"):
                i.extract(p)
            with p.open("wb") as f:
                f.truncate(2136116)
            with self.assertRaisesRegex(ValueError, "PDF digest differs"):
                i.extract(p)
            link = Path(d)/"linked.pdf"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "linked"):
                i.extract(link)

    @unittest.skipUnless(os.getenv("OEAL_INDY7_PDF"), "operator-local exact PDF absent")
    def test_exact_pdf(self):
        r = i.run(i.extract(os.environ["OEAL_INDY7_PDF"]))
        self.assertEqual(r["source_a2_rows"], 58)
        self.assertEqual(r["source_rmse_cases"], 36)
        self.assertEqual(r["native_ratio_evaluations"], 152)
        a = r["source_table_a2_audit"]
        self.assertEqual([x["central_over20"] for x in a["methods"]], [39, 1])
        self.assertEqual([x["printed_over20"] for x in a["methods"]], [38, 0])
        self.assertEqual([(x["method"], x["row"]) for x in a["rounding_incompatible"]],
                         [("conventional", 1), ("conventional", 4), ("conventional", 27),
                          ("proposed", 18)])
        self.assertEqual(len(a["direction_incompatible"]), 2)
        self.assertEqual(len(a["displayed_symbolic_equal_pairs"]), 5)
        self.assertLess(a["native_table_reference_max_pp"], 1e-10)
        for v in r["source_table34_audit"]:
            self.assertTrue(v["all_improved"])
            self.assertEqual(v["rounding_incompatible"], [])
        self.assertEqual(r["source_raw_measurement_rows"], 0)
        self.assertFalse(r["full_paper_acceptance"])
        self.assertFalse(r["hardware_acceptance"])


if __name__ == "__main__":
    unittest.main()
