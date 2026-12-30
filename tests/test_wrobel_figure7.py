import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wrobel_figure7 as w

SCIPY = importlib.util.find_spec("scipy") is not None


class WrobelFigure7Test(unittest.TestCase):
    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as a:
            p = Path(a) / "wrong.pdf"
            p.write_bytes(b"not paper")
            with self.assertRaisesRegex(ValueError, "size/identity"):
                w.verify_source(p)
            p.write_bytes(b"x" * w.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "SHA"):
                w.verify_source(p)
            alias = Path(a) / "alias.pdf"
            alias.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "size/identity"):
                w.verify_source(alias)
        if os.environ.get("OEAL_WROBEL_PDF"):
            w.verify_source(Path(os.environ["OEAL_WROBEL_PDF"]))

    def test_independent_poles_and_collinearity(self):
        a = w.observer_modes()
        self.assertLess(a["pole_polynomial_rel_error"], 1e-12)
        self.assertLess(a["collinear_bank_error_max_pu"], 1e-12)
        self.assertLess(a["euler_spectral_radius"], 1)
        np.testing.assert_array_equal(
            np.asarray(a["exact_zero_error_fusion"]) @ w.INITIAL, np.zeros(4)
        )

    def test_prediction_real_horizon_clock(self):
        S, U = w.prediction()
        x = np.array([0.12, -0.07, 0.4, 0.25])
        v = [0.8, -0.6]
        y = []
        for k in range(w.N):
            x = x + w.DT * (w.A @ x + w.B * v[min(k, 1)])
            y.extend(x[:3])
        z = S @ np.array([0.12, -0.07, 0.4, 0.25]) + U @ v
        np.testing.assert_allclose(z, y, rtol=0, atol=1e-14)
        self.assertEqual(S.shape, (30, 4))
        self.assertEqual(U.shape, (30, 2))

    @unittest.skipUnless(SCIPY, "SciPy optional")
    def test_infeasible_negative_and_closed_loop(self):
        # A true impossible initial shaft state, not a failed optimizer mislabel.
        cmd, _, _, slack = w.select(np.array([0.0, 0.0, 3.0, 0.0]), 0.0, w.qp_setup())
        self.assertIsNone(cmd)
        self.assertGreater(slack, 1)
        r = w.simulate("single", "euler")
        self.assertEqual(r["failure"]["classification"], "infeasible")
        self.assertGreater(r["failure"]["independent_min_common_constraint_slack_pu"], 0.001)
        self.assertLess(r["max_observer_error_map_gap"], 1e-10)
        self.assertEqual(r["rise_90_stay_until_load_s"], [None, None])
        r = w.simulate("multi_memory", "rk4")
        self.assertEqual(r["ticks"], w.TICKS)
        self.assertLess(r["max_exact_local_gap"], 1e-7)
        self.assertIsNone(r["failure"])


if __name__ == "__main__":
    unittest.main()
