import math
from unittest import TestCase

import numpy as np

from benchmarks.reproduce_hu_fscd import (
    START,
    Case,
    closed_paper,
    closed_pi,
    crossing,
    frequency_grid,
    match_pi,
    paper_loop,
    simulate,
)


class HuReproductionTests(TestCase):
    def test_paper_condition_has_similar_crossover_and_dual_phase_gain(self):
        c = Case(0.57, 0.00375, 500, 200e-6, 4, 2)
        f = frequency_grid(c.ts)
        single, dual = (paper_loop(c, f, mode) for mode in (False, True))
        for loop in (single, dual):
            self.assertLess(np.abs(loop[:, 0, 1]).max(), 1e-10)
            self.assertLess(np.abs(loop[:, 1, 0]).max(), 1e-10)
            np.testing.assert_allclose(loop[:, 0, 0], loop[:, 1, 1], rtol=1e-12)
        fs, ps = crossing(f, single[:, 1, 1], 1)
        fd, pd = crossing(f, dual[:, 1, 1], 1)
        self.assertLess(abs(fd / fs - 1), 0.05)
        self.assertGreater(pd - ps, 8)

    def test_high_speed_benchmark_uses_matched_bandwidth_and_independent_plant(self):
        c = Case(0.3, 0.0008, 7000 * 10 / 60, 50e-6, 2, 1)
        f = frequency_grid(c.ts)
        threshold = 1 / math.sqrt(2)
        q = closed_paper(paper_loop(c, f, True))[:, 1, 1]
        bw, _ = crossing(f, q, threshold)
        tune = match_pi(c, bw)
        matched, _ = crossing(f, closed_pi(c, f, tune)[:, 1, 1], threshold)
        self.assertLess(abs(matched / bw - 1), 0.005)
        hu, limited = simulate(c, c, "hu_dual", tune)
        analytic, exact_limited = simulate(c, c, "hu_dual", tune, exact=True)
        pi, pi_limited = simulate(c, c, "pi", tune)
        self.assertEqual(limited + exact_limited + pi_limited, 0)
        np.testing.assert_allclose(hu[:, 1:3], analytic[:, 1:3], atol=2e-6, rtol=0)
        self.assertGreater(np.abs(pi[START:, 1]).max(), 0.03)
        self.assertLess(np.abs(hu[START:, 1]).max(), 1e-6)
        self.assertAlmostEqual(hu[-1, 2], 0.25, places=5)
