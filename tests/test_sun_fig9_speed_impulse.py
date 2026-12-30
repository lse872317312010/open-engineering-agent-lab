import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import sun_fig9_speed_impulse as s


class SunFig9Test(unittest.TestCase):
    def test_analytic_native(self):
        a = s.simulate(0)
        b = s.simulate(1)
        self.assertEqual(a["complete_ticks"], 600)
        self.assertAlmostEqual(
            b["sag_rpm"] - a["sag_rpm"], 3 / s.J * s.T * 60 / (2 * 3.141592653589793), places=8
        )
        self.assertLess(a["reference_max_error"]["iq_A"], 2e-9)
        self.assertLess(a["reference_max_error"]["speed_rad_s"], 3e-10)
        self.assertIsNone(a["stop"])
        self.assertLess(a["final_speed_rpm"], 400)
        with self.assertRaisesRegex(ValueError, "conditional delay"):
            s.simulate(-1)

    def test_source_reference_only(self):
        a, b = s.reference_requirements()
        self.assertAlmostEqual(a["mean_iq_A_if_exact_tracking"], 11.14798367)
        self.assertAlmostEqual(b["mean_iq_A_if_exact_tracking"], 73.97983675)
        self.assertFalse(s.equivalent_impulse([3.6, 9.4])["conditional_delay_ticks"] == [0, 1])

    def test_bad_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "exact operator-local Sun"):
                s.source_pages(p)

    def test_exact_source(self):
        pdf = os.getenv("OEAL_SUN_FIG9_PDF")
        pages = os.getenv("OEAL_SUN_FIG9_PAGES")
        if not pdf:
            self.skipTest("exact operator-provided source absent")
        r = s.run(Path(pdf), Path(pages) if pages else None)
        self.assertFalse(r["source"]["same_condition_current_speed_window_established"])
        self.assertFalse(r["source"]["source_plot_has_visible_800rpm_step"])
        self.assertEqual(r["source"]["visible_axis_time_s"], [0, 0.6])
        self.assertEqual(r["conditional_impulse"]["conditional_delay_ticks"], [15, 56])
        self.assertEqual(r["total_native_ticks"], 3000)
        self.assertEqual(r["native_rk4_substeps"], 12000)
        self.assertEqual(
            [a["delay_ticks"] for a in r["conditional_load_cases"]], [0, 1, 15, 56, 600]
        )
        self.assertGreater(r["conditional_load_cases"][-1]["sag_rpm"], 80)
