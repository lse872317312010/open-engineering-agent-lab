import unittest
from importlib.util import find_spec

from benchmarks.track_e import round2_diagnostics as diag


class EDiagnosticsTests(unittest.TestCase):
    def test_native_acceleration_loop(self):
        for mu in (0.1, 0.5):
            with self.subTest(mu=mu):
                coherent = diag.wang_run("compatible", mu)
                printed = diag.wang_run("printed_estimate_substitution", mu)
                self.assertGreater(coherent[0, 5], 0)
                self.assertLess(printed[0, 5], 0)
                self.assertLess(abs(coherent[:, -2:]).max(), 1e-8)
                self.assertLess(abs(printed[:, -2:]).max(), 1e-8)
        with self.assertRaisesRegex(ValueError, "singular"):
            diag.wang_run("printed_estimate_substitution", 1.)

    def test_local_disturbance_rate(self):
        records = list(diag.liu_local())
        self.assertEqual(len(records), 22)
        for name, cols, data, metrics in records:
            with self.subTest(name=name):
                self.assertEqual(data.shape, (240, len(cols)))
                self.assertEqual(data[:, -1].sum(), 1)
                self.assertGreater(metrics["one_sided_max_abs_rho_dot_sample"], 280)
                self.assertGreater(metrics["sample_above_h2_280_count"], 100)

    @unittest.skipUnless(find_spec("sympy"), "optional exact symbolic reference")
    def test_feasible_lyapunov_state(self):
        report = diag.liu_symbolic()
        self.assertEqual(report["certified_bound_h2_example"], 280)
        self.assertAlmostEqual(report["upper_threshold_h2_numeric"], 283.882181415011)
        self.assertEqual(report["h2_300_feasible_positive_derivative"], "1799495491/100600000")


if __name__ == "__main__":
    unittest.main()
