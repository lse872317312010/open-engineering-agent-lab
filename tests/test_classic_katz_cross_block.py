import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import classic_katz_cross_block as m


class KatzCrossBlockTests(unittest.TestCase):
    def test_collapse_products(self):
        raw = np.array(
            [
                [1.0, 1.0, 2.0, 3.0, 4.0, 0.0],
                [1.0, 2.0, 3.0, 4.0, 5.0, 1.0],
                [2.0, 1.0, 1.0, 1.0, 1.0, 0.0],
            ]
        )
        t, x, y, v = m.collapse(raw, np.array([True, False, True]), np.ones((3, 2)))
        self.assertEqual(t.tolist(), [1.0, 2.0])
        self.assertEqual(x[0, 4], 16.0)
        self.assertEqual(x[0, 5], 4.0)
        self.assertEqual(x[0, 3], 0.5)
        self.assertEqual(v.tolist(), [False, True])
        self.assertTrue(np.isnan(y[0]).all())

    @unittest.skipUnless(os.getenv("OEAL_KATZ_AUTHOR_REPO"), "exact author repository required")
    def test_actual_cross_block(self):
        r = m.run(Path(os.environ["OEAL_KATZ_AUTHOR_REPO"]))
        rows = r["rows"]
        self.assertEqual(len(rows), 6)
        self.assertEqual([a["supported"] for a in rows], [4352, 2632, 4, 5190, 2838, 3])
        self.assertEqual([a["thermal_segments"] for a in rows][2::3], [0, 0])
        self.assertEqual(sum(a["native_thermal_intervals"] for a in rows), 25410)
        self.assertGreater(rows[0]["input_power"]["mae_W"], 12.0)
        self.assertGreater(rows[3]["input_power"]["mae_W"], 18.0)
        self.assertLess(max(a.get("max_native_exact_K", 0.0) for a in rows), 1e-11)
        self.assertEqual(sum(a["independent_neighbor_distance_checks"] for a in rows), 107)
        self.assertFalse(r["hardware_acceptance"])
