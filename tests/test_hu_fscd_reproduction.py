import math
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from benchmarks.reproduce_hu_fscd import (
    START,
    TARGET_A,
    Case,
    K,
    closed_paper,
    closed_pi,
    crossing,
    frequency_grid,
    match_pi,
    paper_loop,
    paper_parts,
    simulate,
)


class HuReproductionTests(TestCase):
    def test_full_delay_uses_only_y2_and_retains_the_previous_command_delay(self):
        for n in (1, 4):
            for hz in (-500.0, 0.0, 500.0):
                case = Case(0.57, 0.00375, hz, 200e-6, n, n)
                _, p1, p2, parts = paper_parts(case, True)
                self.assertEqual(p1, 0)
                self.assertEqual(parts[2:], (p2.conjugate(), 0j))
                freq = np.array([-1100.0, 25.0, 500.0, 1700.0])
                z = np.exp(2j * np.pi * freq * case.ts)
                for dual, lag in ((True, 1), (False, 2)):
                    with self.subTest(n=n, hz=hz, dual=dual):
                        scalar = K / (z**lag * (z - 1))
                        np.testing.assert_allclose(
                            paper_loop(case, freq, dual),
                            scalar[:, None, None] * np.eye(2), rtol=1e-12, atol=1e-13,
                        )

    def test_full_delay_native_step_starts_two_samples_later(self):
        case = Case(0.57, 0.00375, 500.0, 200e-6, 4, 4)
        native, clipped = simulate(case, case, "hu_dual", 1000.0)
        exact, other_clipped = simulate(case, case, "hu_dual", 1000.0, exact=True)
        self.assertEqual(clipped + other_clipped, 0)
        np.testing.assert_allclose(native[:, 1:3], exact[:, 1:3], atol=2e-6, rtol=0)
        np.testing.assert_allclose(native[:START + 2, 2], 0.0, atol=2e-6)
        self.assertAlmostEqual(native[START + 2, 2], K * TARGET_A, delta=2e-6)
        self.assertAlmostEqual(native[-1, 2], TARGET_A, delta=2e-6)

    def test_full_delay_does_not_make_an_unused_command_applicable(self):
        full = Case(0.57, 0.00375, 500.0, 200e-6, 4, 4)
        partial = Case(0.57, 0.00375, 500.0, 200e-6, 4, 3)
        with self.assertRaisesRegex(ValueError, "full-delay"):
            simulate(full, partial, "hu_dual", 1000.0)
        for n, m in ((0, 0), (4, -1), (4, 5)):
            with self.subTest(n=n, m=m), self.assertRaisesRegex(ValueError, "0 <= m <= n"):
                Case(0.57, 0.00375, 500.0, 200e-6, n, m)

    def test_full_delay_skips_the_inactive_port(self):
        full = Case(0.57, 0.00375, 125.0, 100e-6, 2, 2)
        g, p1, p2, (_, _, c, d) = paper_parts(full, True)
        # Neither sentinel can be multiplied, even to compute a discarded voltage.
        parts = g, p1, p2, (object(), object(), c, d)
        with patch("benchmarks.reproduce_hu_fscd.paper_parts", return_value=parts):
            masked, clips = simulate(full, full, "hu_dual", 1000.0, exact=True)
        self.assertEqual(clips, 0)
        self.assertAlmostEqual(masked[START + 2, 2], K * TARGET_A)

    def test_timing_names_are_explicit(self):
        full = Case(0.57, 0.00375, 125.0, 200e-6, 4, 4)
        for mode, delay in (("dual_dq", 2), ("single_dq", 3), ("hu_single", 3)):
            with self.subTest(mode=mode):
                rows, clips = simulate(full, full, mode, 1000.0, exact=True)
                self.assertEqual(clips, 0)
                np.testing.assert_allclose(rows[:START + delay, 2], 0, atol=1e-12)
                self.assertAlmostEqual(rows[START + delay, 2], K * TARGET_A)
        with self.assertRaisesRegex(ValueError, "mode"):
            simulate(full, full, "hu_dua1", 1000.0)
        early = Case(0.57, 0.00375, 125.0, 200e-6, 4, 0)
        with self.assertRaisesRegex(ValueError, "full-delay"):
            simulate(full, early, "dual_dq", 1000.0)

    def test_integer_clocks_and_no_delay(self):
        for n, m in ((True, 1), (1, False), (4, 1.5), (2.0, 1)):
            with self.subTest(n=n, m=m), self.assertRaisesRegex(ValueError, "integers"):
                Case(0.57, 0.00375, 0.0, 200e-6, n, m)
        early = Case(0.57, 0.00375, 0.0, 200e-6, 4, 0)
        rows, clips = simulate(early, early, "hu_dual", 1000.0, exact=True)
        self.assertEqual(clips, 0)
        self.assertAlmostEqual(rows[START + 1, 2], K * TARGET_A)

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
