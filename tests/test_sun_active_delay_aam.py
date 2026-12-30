import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.sun_active_delay_aam import (
    bandwidth,
    controller_algebra,
    feedback_identity,
    physical_audit,
    run,
    source,
)


class TestSunActiveDelay(unittest.TestCase):
    def test_independent_equations(self):
        f = physical_audit()
        self.assertLess(max(x["native_independent_max_A"] for x in f), 5e-9)
        self.assertGreater(min(x["printed_eq4_F_error_A_per_V"] for x in f), 0.0018)
        a = controller_algebra()
        self.assertLess(max(x["direct_vs_consistent_partial_V"] for x in a), 1e-12)
        self.assertGreater(min(x["direct_vs_printed_current_epoch_V"] for x in a), 2.0)
        h = feedback_identity()
        self.assertLess(max(x["physical_feedback_identity_max_A_per_V"] for x in h), 1e-15)
        self.assertGreater(min(x["printed_without_FH_difference_A_per_V"] for x in h), 0.14)
        self.assertAlmostEqual(bandwidth(500 * math.tau * 0.0001, "DPI"), 1121.55, places=1)
        self.assertIsNone(bandwidth(1.0, "PIL"))

    def test_native_and_negative(self):
        a = run("PIL_consistent", 783)
        b = run("PIL_literal_H", 783)
        self.assertTrue(a["completed"])
        self.assertFalse(b["completed"])
        self.assertLess(a["local_native_reference_max_A"], 1e-8)
        self.assertEqual(b["ticks"], 4)
        with self.assertRaises(ValueError):
            run("invented", 783)

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.pdf"
            p.write_bytes(b"%PDF-invalid")
            with self.assertRaisesRegex(ValueError, "exact institutional AAM differs"):
                source(p)

    @unittest.skipUnless(os.getenv("SUN_ACTIVE_AAM"), "exact source unavailable")
    def test_actual_source(self):
        s = source(Path(os.environ["SUN_ACTIVE_AAM"]))
        self.assertEqual(s["strict_intake"], "rejected")
        self.assertEqual(len(s["control_glyphs"]), 52)
        self.assertEqual(s["edition"], "accepted-author-manuscript-not-VOR")
