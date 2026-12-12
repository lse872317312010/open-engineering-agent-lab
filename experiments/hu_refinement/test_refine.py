"""Predeclared clock, coverage, direction and identity controls."""

import unittest

import numpy as np
from refinement import axes, classify, clock_grid, first_change, persist, subdivisions


class TestGrid(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(clock_grid(8), 819200)
        for bad in (0, 3, 5, 16, -1, True, 1.0):
            with self.assertRaises(ValueError):
                clock_grid(bad)
        # One count / eight is nonintegral on the parent lattice.
        self.assertNotEqual((204800 // 4096) % 8, 0)
        self.assertEqual((819200 // 4096) % 8, 0)
        self.assertEqual((819200 * 3 // 100) % 8, 0)
        self.assertEqual(819200 // 20, 40960)

    def test_physical_time(self):
        widths = np.array([200, 24576, 819200 - 24776])
        times = np.cumsum(np.repeat(widths // 8, 8)) * 25e-6 / 819200
        self.assertEqual(subdivisions(times, 8, 1)["dwell_count"], 3)
        for bad in (
            np.delete(times, 2),
            times + 1e-12,
            times * 0.99,
            times + (np.arange(len(times)) == 4) * 25e-6 / 819200,
        ):
            with self.assertRaises(ValueError):
                subdivisions(bad, 8, 1)

    def test_coverage(self):
        self.assertEqual(len(set(axes({}))), 4)
        for q in [
            dict(seed=1),
            dict(angle=360, direction=1, seed=0),
            dict(angle=0.0001, direction=-1, seed=77),
            dict(angle=3.75, direction=-1, seed=2**32),
            dict(angle=float("nan"), direction=1, seed=1),
        ]:
            with self.assertRaises(ValueError):
                axes(q)

    def test_threshold(self):
        self.assertEqual(classify([1, 1], [0, 0]), "lower")
        self.assertEqual(classify([1, 1], [0, 0.5]), "uncertain")
        self.assertEqual(classify([1, 1], [0, 2]), "uncertain")
        self.assertEqual(classify([1, 1], [2, 2]), "higher")
        self.assertEqual(classify([0, 0], [1e-10, 1e-10]), "uncertain")

    def test_persistence(self):
        self.assertEqual(persist(["higher", "lower", "lower"], True), "lower")
        self.assertEqual(persist(["lower", "lower", "uncertain"], True), "uncertain")
        self.assertEqual(persist(["lower", "higher", "lower"], True), "uncertain")
        self.assertEqual(persist(["lower"] * 3, False), "ineligible")

    def test_event(self):
        x = {"a": np.array([1, 2, 3]), "b": np.array([1, 1, 1])}
        y = {"a": np.array([1, 3, 4]), "b": np.array([1, 0, 1])}
        self.assertEqual(first_change(x, y, ("a", "b")), (1, 2))
        self.assertEqual(first_change(x, x, ("a", "b")), (None, 0))


if __name__ == "__main__":
    unittest.main()
