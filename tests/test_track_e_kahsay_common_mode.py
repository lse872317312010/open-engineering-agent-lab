import unittest

from benchmarks.track_e.kahsay_common_mode import POLES, TS, compare, run


class CommonModeTests(unittest.TestCase):
    def test_equal_shaft_different_common_motion(self):
        for t2 in TS:
            for a, p in POLES:
                with self.subTest(t2=t2, a=a, p=p):
                    report = compare(run(t2, a, p), run(t2, a, p, pair=True))
                    self.assertLess(report["shaft_max_gap_nm"], 1e-12)
                    self.assertLess(report["shaft_rate_max_gap_nm_s"], 1e-10)
                    self.assertGreater(report["common_speed_max_gap_rad_s"], .1)
                    self.assertLess(report["corrected_m_max_gap_nm"], 1e-11)
                    self.assertLess(report["corrected_d_max_gap_nm_s"], 1e-9)
                    self.assertGreater(report["literal_m_numeric_max_gap"], .05)
                    self.assertLess(report["reduced_oracle_max_abs_error"], 1e-9)
                    self.assertGreater(report["actual_corrected_m_max_error_nm"], .001)

    def test_inertia_mismatch_breaks_invariance(self):
        t2 = TS[0]
        a, p = POLES[0]
        report = compare(run(t2, a, p, inertia_scale=1.05),
                         run(t2, a, p, pair=True, inertia_scale=1.05))
        self.assertLess(report["shaft_max_gap_nm"], 1e-12)
        self.assertGreater(report["corrected_m_max_gap_nm"], .001)
        self.assertLess(report["reduced_oracle_max_abs_error"], 1e-9)


if __name__ == "__main__":
    unittest.main()
