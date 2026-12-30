import os
import unittest

from benchmarks import classic_lugre_breakaway as m


class LuGreBreakawayTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_LUGRE_PDF"), "original source absent")
    def test_source_ramp_display(self):
        r = m.run(os.environ["OEAL_LUGRE_PDF"])
        rows = r["rows"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(r["excluded_low_rate_near_axis_markers"], 3)
        self.assertEqual(sum(a[k]["native_steps"] for a in rows for k in ("coarse", "fine")), 52227)
        self.assertEqual(sum(a["peak_interval_match"] for a in rows), 12)
        self.assertEqual(
            [sum(a["threshold_interval_match"][i] for a in rows) for i in range(4)], [0, 2, 4, 1]
        )
        self.assertLess(max(a["reference"]["max_v_error_m_s"] for a in rows), 1e-10)
        self.assertLess(max(a["reference"]["max_scaled_bristle_error_N"] for a in rows), 1e-8)
        self.assertLess(max(a["compiler_peak_force_error_N"] for a in rows), 1e-12)
        self.assertFalse(r["hardware_acceptance"])
