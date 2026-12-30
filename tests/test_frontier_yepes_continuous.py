import importlib.util
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_yepes_continuous as m

BASE = Path(__file__).resolve().parent.parent


class Gates(unittest.TestCase):
    def test_simple(self):
        c = np.zeros(10)
        c[0] = 3
        c[1] = 4
        row = m.node(c)
        self.assertAlmostEqual(row["root_candidate_A"], 5, places=12)
        self.assertLessEqual(row["lower_A"], 5)
        self.assertGreaterEqual(row["upper_A"], 5)
        self.assertEqual(row["classification"]["4.34"], "above")

    def test_phase_shift_and_odd(self):
        c = np.array([2.0, -0.3, 0.1, 0.2, 0.4, -0.3, 0.12, 0.2, -0.12, 0.01])
        t = np.arange(1000) * math.tau / 1000
        self.assertLess(np.max(np.abs(m.values(c, t) + m.values(c, t + math.pi))), 1e-12)
        row = m.node(c)
        for phase in range(6):
            peak = np.max(np.abs(m.values(c, t + phase * math.tau / 6)))
            self.assertLessEqual(peak, row["upper_A"] + 1e-10)
        self.assertLess(row["root_derivative_residual_A_per_rad"], 1e-6)

    def test_uncertain_and_zero(self):
        c = np.zeros(10)
        c[1] = 4.34
        row = m.node(c)
        self.assertEqual(row["classification"]["4.34"], "undecided")
        self.assertEqual(m.node(np.zeros(10))["classification"]["4.34"], "at_or_below")
        self.assertEqual(m.classify(4.339, 4.341, 4.34), "undecided")
        with self.assertRaises(ValueError):
            m.classify(5, 4, 4.34)
        with self.assertRaises(ValueError):
            m.classify(4, 5, math.inf)

    def test_failures(self):
        for c in (np.ones(9), np.full(10, float("nan")), np.full(10, 101.0)):
            with self.assertRaises(ValueError):
                m.node(c)
        with self.assertRaises(ValueError):
            m.enclosure(np.ones(10), 2)
        with tempfile.TemporaryDirectory() as temp:
            wrong = Path(temp) / "wrong.py"
            wrong.write_text("raise RuntimeError('must not run')")
            with self.assertRaisesRegex(ValueError, "decoder differs"):
                m.verified_base(wrong)

    @unittest.skipUnless(
        importlib.util.find_spec("scipy")
        and all(
            os.getenv(k)
            for k in (
                "OEAL_YEPES_CONTINUOUS_SOURCE",
                "OEAL_YEPES_CONTINUOUS_PRIOR",
                "OEAL_YEPES_CONTINUOUS_RESULT",
            )
        ),
        "optional SciPy exact MAT decoder",
    )
    def test_actual(self):
        r = m.run(
            Path(os.environ["OEAL_YEPES_CONTINUOUS_SOURCE"]),
            Path(os.environ["OEAL_YEPES_CONTINUOUS_PRIOR"]),
        )
        self.assertEqual(r["selected_nodes"], 257)
        self.assertEqual(r["classification"]["4.34"], dict(above=160, at_or_below=97, undecided=0))
        self.assertEqual(r["root_candidate_outside_count"], 0)
        self.assertLessEqual(r["max_bound_width_A"], 2e-6)
        self.assertEqual(r["invalid_zero_padding"], 88441)
        self.assertEqual(r["valid_zero_rows"], 332)
        expected = json.loads(Path(os.environ["OEAL_YEPES_CONTINUOUS_RESULT"]).read_text())
        self.assertEqual(json.loads(json.dumps(r)), expected)


if __name__ == "__main__":
    unittest.main()
