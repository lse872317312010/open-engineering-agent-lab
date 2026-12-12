"""Independent exhaustive reference for short wrapped angular histories."""

import unittest

import numpy as np
from speed_window import forced_change


class Windows(unittest.TestCase):
    def test_constant_residual(self):
        for count in (0, 1, 6):
            np.testing.assert_allclose(
                forced_change(np.full(8, 0.2), np.full(8, 0.4), count), count * 0.2
            )
            np.testing.assert_allclose(
                forced_change(np.full(8, -0.4), np.full(8, -0.2), count), count * 0.2
            )
            np.testing.assert_allclose(forced_change(np.full(8, -0.4), np.full(8, 0.2), count), 0)

    def test_all_origins_and_subarcs(self):
        center = np.array([0.1, -0.8, -0.6, 0.1, 0.2, 0.4, 0.2])
        lo, hi = center - 0.04, center + 0.05
        for n in range(1, 8):
            reference = []
            for p in range(7):
                scores = [0.0]
                for i in range(n):
                    for j in range(i, n):
                        indices = (np.arange(i, j + 1) + p) % 7
                        scores.extend((lo[indices].sum(), -hi[indices].sum()))
                reference.append(max(scores))
            np.testing.assert_allclose(forced_change(lo, hi, n), reference, atol=1e-12)


if __name__ == "__main__":
    unittest.main()
