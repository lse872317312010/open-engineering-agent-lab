"""Check the RL energy integral and unchanged #117 control interface before paired replay."""

import unittest
from math import exp

import numpy as np
from frozen import CFG, REGRESSION, b, grid


class Limits(unittest.TestCase):
    def test_contract(self):
        tasks = grid()
        self.assertEqual({(tasks[k].hz, tasks[k].target_a) for k in REGRESSION}, {(-700, -5)})
        hold = [t for t in tasks.values() if t.group == "reserve"]
        self.assertEqual(len(hold), 24)
        self.assertEqual({t.age_ns for t in hold}, {0, 14750})
        self.assertTrue(all(t.ticks == 298 for t in hold))

    def test_constant_zero_speed(self):
        ref = b.independent()
        h = CFG["period_s"] / 2
        r = CFG["resistance_ohm"]
        for s in (0.4, 0.65, 1.0, 1.3):
            inductance = CFG["nominal_inductance_h"] * s
            u = 2 - 3j
            for v0 in (0j, u):
                for start in (0j, 0.4 - 2j, v0 / r):
                    g, b0, d = ref.plant(CFG, 0, s)
                    x = start - v0 / r
                    c = exp(-r * h / inductance)
                    current = v0 / r + x * c
                    self.assertLess(abs(current - (g * start + b0 * v0 + d)), 1e-13)
                    work = 1.5 * (v0 * (h * v0 / r + x * (1 - c) * inductance / r).conjugate()).real
                    copper = (
                        1.5
                        * r
                        * (
                            abs(v0 / r) ** 2 * h
                            + 2 * (v0 / r * x.conjugate()).real * (1 - c) * inductance / r
                            + abs(x) ** 2 * (1 - c * c) * inductance / (2 * r)
                        )
                    )
                    self.assertLess(
                        abs(
                            work
                            - copper
                            - 0.75 * inductance * (abs(current) ** 2 - abs(start) ** 2)
                        ),
                        2e-16,
                    )

    def test_gain_is_a_memory_only_input(self):
        source = b.sources()
        ref = b.independent()
        for hz in (-615, 0, 615):
            case, tune, _ = source.producer.calibrate(source.hu, CFG, hz)
            args = (source.hu, CFG, case, 1)
            dual = source.producer.Loop(*args, "hu_dual", tune)
            edge = source.producer.Loop(*args, "hu_return_edge", tune)
            self.assertGreater(edge.tracking_beta, 0.0)
            # Direct single calls, no evaluation of stored tasks.
            for current in (0j, 18 - 14j):
                state = (current, 8 - 3j, 1j, 5j)
                a = dual.command(*state)
                c = edge.command(*state)
                self.assertEqual(a[:2], c[:2])
                self.assertEqual(a[3], c[3])
                if current:
                    self.assertGreater(abs(a[2] - c[2]), 1e-6)
                before = edge.tracking_beta
                edge.tracking_beta = 0.0
                self.assertEqual(a, edge.command(*state))
                edge.tracking_beta = before
            m, n = (ref.Reference(CFG, hz, 1, "hu_return_edge", v) for v in [0, tune])
            self.assertEqual(m.back_calculation, 0.0)
            for k in ("A", "B", "local_A", "word_map", "v1", "v2", "next_mem"):
                np.testing.assert_array_equal(getattr(m, k), getattr(n, k))

    def test_original_strata_preserve_both_holdouts(self):
        from frozen import base
        from pairs import partitions

        p = partitions(grid())
        original = {k for k, t in base.b.grid().items() if t.group != "long"}
        self.assertEqual(original, set(p["large"]) | set(p["small"]))
        self.assertFalse(original & (set(p["fresh"]) | set(p["reserve"])))
        self.assertEqual(set(p["all"]), original | set(p["fresh"]) | set(p["reserve"]))
