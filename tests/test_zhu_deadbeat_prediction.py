"""Zhu paper-scoped timing, equation and actual-source fixture guards."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import zhu_deadbeat_prediction as z


class ZhuPredictionTests(unittest.TestCase):
    def test_scalar_source_and_stability(self):
        a = z.scalar_audit()
        self.assertEqual(a["compiler_max_v"], 0)
        self.assertIn("dimensions differ", a["literal_eq22_rejection"])
        self.assertLess(a["eq25_literal_flux_number_not_a"], 0)
        self.assertGreater(a["eq25_independent_flux_term_a"], 0)
        self.assertTrue(
            math.isclose(
                a["eq25_independent_flux_term_a"], -6 * z.T * a["eq25_literal_flux_number_not_a"]
            )
        )
        b = {(x["ratio"], x["kts"]): x for x in a["jury"]}
        self.assertTrue(b[1.5, 0.05]["strict_stable"])
        self.assertFalse(b[1.5, 2 / 3]["strict_stable"])
        self.assertFalse(b[1.5, 0.7]["strict_stable"])
        self.assertGreater(b[1.5, 0.7]["radius"], 1)

    def test_native_sample_vs_boundary(self):
        x = z.native_case("exact_horizon", 1.0, 1.0, 0.0, 0.5, n=100)
        self.assertTrue(x["completed"])
        self.assertLess(x["native_max_diff_a"], 1e-6)
        self.assertGreater(x["sample_rms_a"], x["boundary_rms_a"])
        a = z.native_case("source29", 1.5, 1.0, 0.05, 0.5, n=200)
        b = z.native_case("derived22", 1.5, 1.0, 0.05, 0.5, n=200)
        self.assertGreater(a["sample_rms_a"], b["sample_rms_a"])
        self.assertGreater(a["rated_current_exceed_samples"], 0)
        self.assertEqual(b["rated_current_exceed_samples"], 0)

    def test_source_and_publication_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root / "result.json"
            receipt = root / "result.receipt.json"
            path = root / "wrong.pdf"
            path.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                z.pin(path, z.PDF)
            receipt.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                z.publish(out, b"new", b"new")
            self.assertFalse(out.exists())
            self.assertEqual(receipt.read_bytes(), b"existing")
            receipt.unlink()
            real = z.os.link

            def fail(p, t, **kwargs):
                if t == receipt:
                    receipt.write_bytes(b"late")
                return real(p, t, **kwargs)

            with patch.object(z.os, "link", side_effect=fail):
                with self.assertRaises(FileExistsError):
                    z.publish(out, b"result", b"receipt")
            self.assertFalse(out.exists())
            self.assertEqual(receipt.read_bytes(), b"late")
            self.assertFalse(list(root.glob(".zhu-stage-*")))
            receipt.unlink()
            z.publish(out, b"result", b"receipt")
            self.assertEqual(out.read_bytes(), b"result")
            self.assertEqual(receipt.read_bytes(), b"receipt")

    @unittest.skipUnless(
        os.environ.get("OEAL_ZHU_PREDICTION_SOURCE")
        and os.environ.get("OEAL_ZHU_PREDICTION_RESULT"),
        "operator-local exact Zhu source and reviewed result required",
    )
    def test_actual_source_and_result(self):
        root = Path(os.environ["OEAL_ZHU_PREDICTION_SOURCE"])
        self.assertEqual(len(z.pin(root / "source.pdf", z.PDF)), 18226586)
        figures = z.source_figures(root)
        bad = [x["figure"] for x in figures if x["claim_applies"] and x["outside_3px"]]
        self.assertEqual(bad, ["10b", "10d", "14a"])
        r = json.loads(Path(os.environ["OEAL_ZHU_PREDICTION_RESULT"]).read_text())
        self.assertFalse(r["scientific_acceptance"])
        self.assertEqual(len(r["intake"]["control_glyphs"]), 33)
        self.assertEqual(len(r["native"]), 18)
        self.assertEqual(sum(x["ticks"] for x in r["native"]), 10800)
        self.assertEqual(sum(x["rated_current_exceed_samples"] for x in r["native"]), 1372)
        self.assertLess(max(x["native_max_diff_a"] for x in r["native"]), 1e-6)


if __name__ == "__main__":
    unittest.main()
