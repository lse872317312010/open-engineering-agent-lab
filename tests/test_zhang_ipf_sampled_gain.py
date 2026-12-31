import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import zhang_ipf_sampled_gain as m


class SampledIPFGain(unittest.TestCase):
    def test_independent_affine_and_equilibrium(self):
        g = m.zhang.design(0.75, 0.75, 1.0, 1.0, True)
        gains = tuple(g[k] for k in ("kp_nms_per_rad", "ki_nm_per_rad", "td_s"))
        for h in m.CLOCKS:
            A = m.sampled_matrix(gains, h)
            self.assertLess(max(abs(np.linalg.eigvals(A))), 1)
            steady = np.array([1.0, 1.0, 0.0, gains[0], 0.0, 1.0])
            np.testing.assert_allclose(m.exact_step(steady, gains, h, 1.0), steady, atol=1e-12)
            x = np.array([0.1, -0.3, 0.4, 1.0, -0.2, 0.5])
            np.testing.assert_allclose(
                m.exact_step(x, gains, h, 1.0),
                A @ x + m.exact_step(np.zeros(6), gains, h, 1.0),
                atol=1e-12,
            )
        with self.assertRaises(ValueError):
            m.run_case(0.75, "equation", 0.02)
        with self.assertRaises(ValueError):
            m.run_case(0.75, "unreviewed", 0.01)

    def test_source_and_native_cases(self):
        with patch.object(m, "NOTE_SHA", "0" * 64), self.assertRaises(ValueError):
            m.run()
        r = m.run()
        self.assertFalse(r["source_actual_clock_known"])
        self.assertFalse(r["source_pdf_freshly_verified"])
        self.assertEqual(len(r["cases"]), 12)
        self.assertEqual(sum(x["controller_ticks"] for x in r["cases"]), 54000)
        self.assertEqual(sum(x["native_substeps"] for x in r["cases"]), 72000)
        for x in r["cases"]:
            literal = x["gain_branch"] == "table3_literal"
            self.assertEqual(x["historical_display_peak_compatible"], not literal)
            self.assertEqual(x["sampled_load_peak_rad_s"] > 1.2, literal)
            self.assertLess(max(x["sampled_nonrigid_state_max_reference_error"]), 1e-9)
            self.assertLess(x["max_interval_work_energy_error_j"], 1e-9)
            self.assertLess(x["sampled_spectral_radius"], 1.0)
        self.assertEqual(
            sum(x["sampled_both_speed_last_exit_5pct_s"] is None for x in r["cases"]), 4
        )
