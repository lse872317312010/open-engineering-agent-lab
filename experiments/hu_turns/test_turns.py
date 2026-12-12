"""Regression examples for a continuous clock and rejection of stale evidence."""

import unittest
from dataclasses import replace

import numpy as np
from review import compare, events
from turns import BASE, CYCLE, TICKS, periods, prefix, trials

# isort: split
from verify_pairs import sensor_input


class ThreeTurns(unittest.TestCase):
    def setUp(self):
        self.c = trials()[0]
        self.trace = dict(
            speed=np.full(TICKS, -10.0),
            theta=-np.arange(TICKS) * 0.0005,
            phase=np.zeros(TICKS),
            winding=np.zeros(TICKS),
        )

    def test_matrix(self):
        grid = trials()
        self.assertEqual(len(grid), 24)
        self.assertEqual(len({c.parent for c in grid}), 8)
        self.assertEqual({c.plant_j_kg_m2 for c in grid}, {0.0016, 0.002, 0.0024})
        for c in grid:
            self.assertEqual(c.alpha_i, 200)
            self.assertEqual(c.setup["initial_rad_s"], c.direction * 9.0)
            self.assertEqual(c.parent, replace(c, plant_j_kg_m2=0.002).parent)

    def test_crossing_is_never_reset(self):
        self.trace["speed"][CYCLE - 100 : CYCLE + 100] += 0.15
        first, blocks = events(self.c, self.trace)
        self.assertEqual([b["windows"] for b in blocks], [12801, 13620, 13620])
        self.assertLess(blocks[0]["rms"], 0.12)
        self.assertGreater(blocks[1]["rms"], 0.12)
        self.assertEqual(blocks[1]["end_tick"], CYCLE + 99)
        self.assertTrue(CYCLE <= first < CYCLE + 99)
        self.assertEqual(first, periods(self.c, self.trace)["first_violation_tick"])

    def test_phase_is_strict_and_includes_startup(self):
        self.trace["phase"][0] = 0.95
        self.assertEqual(events(self.c, self.trace)[0], 0)
        self.trace["phase"][0] = np.nextafter(0.95, 0)
        self.assertIsNone(events(self.c, self.trace)[0])
        self.trace["speed"][620] += 0.21
        self.assertEqual(events(self.c, self.trace)[0], 620)

    def test_no_counterfeit_prefix(self):
        self.assertEqual(len(BASE[self.c.parent]["arrays"]), 73)
        with self.assertRaises(ValueError):
            prefix(self.c, {"speed": self.trace["speed"]})
        self.assertIsNone(prefix(replace(self.c, plant_j_kg_m2=0.0016), {}))

    def test_noise_cannot_restart(self):
        noisy = np.random.default_rng(self.c.seed).integers(-1, 2, size=(CYCLE, 4))
        noisy[0] = 0
        z = {"edge_half": np.arange(2 * TICKS), "noise_a": np.tile(noisy[:, 0], 3)}
        with self.assertRaisesRegex(ValueError, "sensor seed"):
            sensor_input(z, self.c)

    def test_changed_gate(self):
        with self.assertRaises(ValueError):
            compare({"grid_pass": True}, {"grid_pass": False})


if __name__ == "__main__":
    unittest.main()
