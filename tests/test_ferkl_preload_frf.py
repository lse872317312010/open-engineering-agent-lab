import importlib.util
import unittest

import numpy as np

from benchmarks import ferkl_preload_frf as frf


class FerklPorts(unittest.TestCase):
    def test_torque_and_coordinates(self):
        t, theta, k, b = frf.operating_point(0.7, 1)
        self.assertAlmostEqual(t[0] - t[1], 179.9)
        self.assertTrue(np.all(k > 0))
        self.assertTrue(np.all(b > 0))
        self.assertLess(
            max(
                abs(
                    np.array([frf.torque(x, p) for x, p in zip(theta, frf.PARAMS, strict=True)]) - t
                )
            ),
            1e-10,
        )
        g, e, _ = frf.sweep(k, b, np.array([53.17, 100.0]))
        self.assertLess(e, 1e-8)
        self.assertGreater(abs(g[0, 0]), 10 * abs(g[0, 2]))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional matrix exponential")
    def test_dense_grid_and_native_negative(self):
        r = frf.run()
        self.assertEqual(r["frf_points"], 553014)
        self.assertIsNone(r["source_pdf_sha256"])
        self.assertFalse(r["hardware_acceptance"])
        x = next(
            x for x in r["rows"] if x["preload_fraction"] == 0.7 and x["master_bias_sign"] == 1
        )
        self.assertAlmostEqual(x["peak_hz"], 53.17, places=2)
        self.assertGreater(x["peak_db"], 20)
        self.assertGreater(x["estimated_linear_branch_elastic_torque_swing_nm"][0], 89.95)
        self.assertAlmostEqual(
            x["peak_db"] - x["total_torque_wrong_peak_db"], 6.020599913, places=7
        )
        self.assertAlmostEqual(
            x["unreflected_wrong_peak_db"] - x["peak_db"], 19.371339948, places=7
        )
        self.assertLess(
            r["finite_native"][1]["native_exact_max_abs_mixed_units"],
            r["finite_native"][0]["native_exact_max_abs_mixed_units"],
        )
