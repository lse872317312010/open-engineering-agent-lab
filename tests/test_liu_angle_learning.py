"""Source and conditional native learning guards."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import liu_angle_learning as l


class LiuAngleTests(unittest.TestCase):
    def test_source_and_formula_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                l.pin(p, l.PDF)
        evidence = l.compiler_evidence()
        self.assertEqual(evidence["max_a"], 0)
        self.assertIn("dimensions differ", evidence["dimensionless_gain_rejection"])
        n = l.formula_negatives()
        self.assertLess(n["surface"][0]["sliding_e_dot"], 0)
        self.assertLess(n["surface"][0]["derivative_correct"], 0)
        self.assertGreater(n["surface"][0]["derivative_printed"], 0)
        self.assertFalse(n["zero_near_origin_finite_time_claim"])
        self.assertAlmostEqual(n["surface"][2]["nonlinear_over_linear"], 0.00792446596)
        self.assertAlmostEqual(n["negative_equilibrium"], -1788.8543819998)

    def test_native_local_map_and_unit_branch(self):
        a, b = l.reference_map(100)
        self.assertLess(max(abs(np.linalg.eigvals(a))), 1)
        z = np.exp(1j * math.tau * (100 * l.POLES / 60) * l.T)
        x = np.linalg.solve(z * np.eye(6) - a, b)
        actual = l.native_step(0.001 * x.real, 0.001, 100)
        self.assertLess(abs(actual[2] - 0.001 * (x[2] * z).real), 1e-10)
        self.assertLess(abs(l.learning_factor(x[2], l.GAIN, "whole")), 1)
        self.assertGreater(abs(l.learning_factor(x[2], l.GAIN / l.KT, "whole")), 1)
        with self.assertRaises(ValueError):
            l.learning_factor(x[2], l.GAIN, "bad")

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_ANGLE_SOURCE") and os.environ.get("OEAL_LIU_ANGLE_RESULT"),
        "operator-local exact Liu source and reviewed result required",
    )
    def test_actual_source_and_result(self):
        root = os.environ.get("OEAL_LIU_ANGLE_SOURCE")
        if root:
            p = Path(root)
            raw = l.pin(p / "source.pdf", l.PDF)
            self.assertEqual(len(raw), 4197402)
            d = l.source_display(p)
            self.assertEqual(sum(x["table_in_guard"] for x in d["bars"]), 11)
            bad = [x for x in d["bars"] if not x["table_in_guard"]]
            self.assertEqual((bad[0]["rpm"], bad[0]["order"], bad[0]["method"]), (50, 2, 1))
            self.assertGreater(bad[0]["bar"][1], 3.39)
            self.assertEqual(d["current_thd_percent"], [6.151, 6.656])
        result = os.environ.get("OEAL_LIU_ANGLE_RESULT")
        if result:
            r = json.loads(Path(result).read_text())
            self.assertFalse(r["scientific_acceptance"])
            self.assertEqual(r["intake"]["status"], "rejected")
            self.assertEqual(len(r["intake"]["control_glyphs"]), 24)
            self.assertEqual(len(r["conditional"]), 12)
            self.assertEqual(sum(c["native_ticks"] for c in r["conditional"]), 37500)
            self.assertLess(max(c["native_speed_max_error"] for c in r["conditional"]), 1e-10)
            for c in r["conditional"]:
                for b in c["options"]:
                    self.assertTrue(
                        math.isclose(b["twenty_iteration_abs"], b["analytic_abs"], rel_tol=1e-12)
                    )


class LiuPublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "out.json"
        self.receipt = self.root / "out.receipt.json"

    def assert_no_stage(self):
        self.assertEqual(list(self.root.glob(".liu-stage-*")), [])

    def test_both_existing_names_block_before_source(self):
        for preexisting, other in ((self.output, self.receipt), (self.receipt, self.output)):
            preexisting.write_bytes(b"existing")
            with patch.object(l, "pin", side_effect=AssertionError("source read before preflight")):
                with patch(
                    "sys.argv",
                    ["liu", "--pdf", "absent", "--pages", "absent", "--output", str(self.output)],
                ):
                    with self.assertRaises(FileExistsError):
                        l.main()
            self.assertEqual(preexisting.read_bytes(), b"existing")
            self.assertFalse(other.exists())
            preexisting.unlink()
        self.assert_no_stage()

    def test_alias_and_symlink_rejection(self):
        self.output.write_bytes(b"preserve")
        os.link(self.output, self.receipt)
        with self.assertRaises(FileExistsError):
            l.publish_pair(self.output, b"result", b"receipt")
        self.assertEqual(self.output.read_bytes(), b"preserve")
        self.assertEqual(self.receipt.read_bytes(), b"preserve")
        self.output.unlink()
        self.receipt.unlink()
        target = self.root / "missing"
        for symlink in (self.output, self.receipt):
            symlink.symlink_to(target)
            with self.assertRaises((ValueError, FileExistsError)):
                l.publish_pair(self.output, b"result", b"receipt")
            self.assertTrue(symlink.is_symlink())
            self.assertFalse(target.exists())
            symlink.unlink()
        alias = self.root / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            l.publish_pair(alias / "out.json", b"result", b"receipt")
        self.assertFalse(self.output.exists())
        self.assertFalse(self.receipt.exists())
        self.assert_no_stage()

    def test_publication_cleans_partial_and_preserves_collision(self):
        real_link = os.link
        for collision in (False, True):

            def second_failure(src, dst, *, collision=collision, **kwargs):
                if dst == self.receipt:
                    if collision:
                        self.receipt.write_bytes(b"other")
                    else:
                        raise OSError("forced link failure")
                return real_link(src, dst, **kwargs)

            with patch.object(l.os, "link", side_effect=second_failure):
                with self.assertRaises(OSError):
                    l.publish_pair(self.output, b"result", b"receipt")
            self.assertFalse(self.output.exists())
            if collision:
                self.assertEqual(self.receipt.read_bytes(), b"other")
                self.receipt.unlink()
            else:
                self.assertFalse(self.receipt.exists())
            self.assert_no_stage()
        with patch.object(l.os, "fsync", side_effect=OSError("forced stage failure")):
            with self.assertRaises(OSError):
                l.publish_pair(self.output, b"result", b"receipt")
        self.assertFalse(self.output.exists())
        self.assertFalse(self.receipt.exists())
        self.assert_no_stage()
        l.publish_pair(self.output, b"result", b"receipt")
        self.assertEqual(self.output.read_bytes(), b"result")
        self.assertEqual(self.receipt.read_bytes(), b"receipt")
        self.assert_no_stage()


if __name__ == "__main__":
    unittest.main()
