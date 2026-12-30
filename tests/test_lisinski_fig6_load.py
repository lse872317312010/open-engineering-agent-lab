import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.lisinski_fig6_load import display, limited_pi, run, source


class TestLisińskiLoad(unittest.TestCase):
    def test_pi_limit_and_release(self):
        self.assertEqual(limited_pi(100, 0, 1, 1, -5, 5), (5, 0, True))
        y, z, fr = limited_pi(-1, 10, 1, 1, -5, 5)
        self.assertEqual(y, 5)
        self.assertLess(z, 10)
        self.assertFalse(fr)

    def test_actual_branch_negative(self):
        a = run(0.0072, "full_CCS", "off", 100, "immediate")
        b = run(0.0072, "full_CCS", "oracle", 100, "immediate")
        self.assertTrue(a["completed"] and b["completed"])
        self.assertLess(a["extrema"][0]["theta_mrad"], -10)
        self.assertGreater(b["extrema"][0]["theta_mrad"], -0.3)
        self.assertLess(max(a["max_independent_local_abs"]), 1e-8)
        with self.assertRaises(ValueError):
            run(0.0072, "hybrid_CCS", "off", 100, "immediate", steps=10)

    def test_wrong_display(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.rgb"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "exact Fig6 RGB identity"):
                display(p)

    @unittest.skipUnless(os.getenv("LISINSKI_FIG6_SOURCE"), "exact operator source unavailable")
    def test_source(self):
        d = source(Path(os.environ["LISINSKI_FIG6_SOURCE"]))
        self.assertEqual(d["strict_status"], "rejected")
        self.assertEqual(len(d["control_glyphs"]), 10)
        lo, hi = d["display"]["full_CCS"][0]["theta_mrad_interval"]
        self.assertLess(lo, -8.3)
        self.assertGreater(hi, -8.3)
