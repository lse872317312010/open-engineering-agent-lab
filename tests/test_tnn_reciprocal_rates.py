import importlib.util
import unittest

import numpy as np

from benchmarks import f_tnn_real_data as base
from benchmarks import tnn_reciprocal_rates as trial


class ReciprocalRateTests(unittest.TestCase):
    def test_common_capacity_and_one_way_failure(self):
        z = np.r_[np.log([2., 3., 4.]), np.ones(34)]
        c, g, a, b = trial.decode(z)
        self.assertTrue(np.allclose(c[:, None]*a, (c[:, None]*a).T))
        self.assertTrue(np.allclose(g, g.T))
        self.assertTrue(np.allclose(a.sum(axis=1), -b[:, :2].sum(axis=1)))
        self.assertLess(max(np.linalg.eigvals(a).real), 0)
        self.assertFalse(trial.reciprocity_audit(a)["one_sided_edges"])
        a[0, 1] = 0
        self.assertIn([base.NAMES[0], base.NAMES[1]],
                      trial.reciprocity_audit(a)["one_sided_edges"])

    def test_reject_holdout(self):
        data = np.zeros((121, len(base.HEADER)))
        data[:, -1] = next(iter(base.TEST))
        with self.assertRaisesRegex(ValueError, "holdout"):
            trial.windows(data, np.ones(5))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "research optional scipy")
    def test_known_reciprocal_parameters(self):
        generator = np.random.default_rng(21)
        z = np.r_[np.log([2., 3., 4.]), np.arange(34)/10+.3]
        c, _, a, b = trial.decode(z)
        designs = []
        for row in trial.coefficients(a, b):
            x = generator.normal(size=(200, 10))
            designs.append((x, x @ row[:-1]))
        cfit, _, afit, bfit, receipt = trial.fit_reciprocal(designs, a, b)
        np.testing.assert_allclose(cfit, c, rtol=1e-5)
        np.testing.assert_allclose(afit, a, atol=1e-8)
        np.testing.assert_allclose(bfit, b, atol=1e-8)
        self.assertLess(receipt["training_sse"], 1e-12)


if __name__ == "__main__":
    unittest.main()
