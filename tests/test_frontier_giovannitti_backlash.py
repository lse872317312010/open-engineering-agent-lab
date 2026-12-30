"""Giovannitti source asset guards and independent scope tests."""

import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_giovannitti_backlash as g


class GiovannittiTests(unittest.TestCase):
    def test_cubic_unit_negative(self):
        m, src = g.model()
        self.assertEqual(src["source_sha256"], g.TRANS_SHA)
        for i, a in enumerate(g.THEORY):
            truth = (3 + 2 * i) * 1e-4

            def calc(v):
                return m.step(dict(offset=0.0, amplitude=0.0, pair_sum=0.0, amp_cal=v), {})[
                    "outputs"
                ]["gap"]

            self.assertGreater(abs(calc(a) - truth), 2e-4)
            self.assertLess(abs(calc(a * 60) - truth), 2e-5)

    def test_gate_pair_independent_reference(self):
        # Constructed witness, not a source-fitted parameter vector.
        p = (0.8, 0.011, 12.0, 140.0, 100.0, 0.16, 0.02, 0.2, 0.4)
        t = np.arange(2401) * 0.002
        scalar = np.array([p[4] + p[0] * g.scalar_feature(float(x), p) for x in t])
        vector = g.vector_reference(t, p)
        np.testing.assert_allclose(scalar, vector, rtol=0.0, atol=1e-11)
        wrong = np.array([p[4] + p[0] * g.scalar_feature(float(x), p, paper_clock=True) for x in t])
        self.assertGreater(g.rmse(scalar, wrong), 0.1)

    def test_reject_unpinned_input(self):
        for f in (g.load_speed, g.parse_notebook):
            with self.assertRaises(ValueError):
                f(b"not source")
        with self.assertRaises(ValueError):
            g.parse_stdout("not source receipts")

    @unittest.skipUnless(os.getenv("OEAL_GIOVANNITTI_SOURCE"), "exact author assets absent")
    def test_actual_author_receipts(self):
        root = Path(os.environ["OEAL_GIOVANNITTI_SOURCE"]).absolute()
        a = g.source_inputs(root)
        r = g.run(a[g.BOOK], g.parse_notebook(a[g.NB]))
        self.assertEqual(r["native_evaluations"], 72030)
        self.assertLess(r["max_abs_rmse_replay_difference"], 1e-6)
        self.assertLess(r["max_native_vector_difference"], 1e-10)
        self.assertEqual(r["optimizer_receipt_groups"], dict(best=10, intermediate=1, higher=19))
        self.assertEqual(sum(x["outside_paper_A_bound"] for x in r["runs"]), 10)
        self.assertGreater(
            min(x["paper_clock_replay_rmse_rps"] - x["replay_rmse_rps"] for x in r["runs"]), 0.22
        )
        self.assertFalse(r["optimizer_rerun"])
        self.assertEqual(r["measured_hardware_rows"], 0)
        self.assertFalse(r["hardware_acceptance"])
