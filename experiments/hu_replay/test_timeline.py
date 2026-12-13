"""Run in the unpacked tree with timeline.py. No motor solver needed."""

import unittest

import numpy as np
from isolates import discrepancy
from timeline import digital, first_at_lattice, first_distinct, physical


class TimelineTests(unittest.TestCase):
    def test_exhaustive_small_clocks(self):
        """Eight-unit slow/fast states on independently subdivided intervals."""
        rng = np.random.default_rng(25221)
        for n in range(1, 65):
            for _ in range(12):
                a, b = [np.unique(np.r_[rng.integers(1, n + 1, n), n]) for _ in range(2)]
                x, y = [rng.integers(0, 8, len(end)) for end in [a, b]]
                y[0] = x[0]
                u, v = [np.repeat(z, np.diff(t, prepend=0)) for t, z in ((a, x), (b, y))]
                mismatch = np.flatnonzero(u != v)
                t = mismatch[0] if mismatch.size else None
                want = None if t is None else dict(units=t, left=u[t], right=v[t])
                self.assertEqual(first_distinct(a, x, b, y), want)
        a = np.array([5, 15, 20, 30])
        b = np.array([10, 15, 30])
        self.assertIsNone(first_distinct(a, np.array([0, 0, 3, 3]), b, np.array([0, 0, 3])))
        self.assertEqual(
            first_distinct(a, np.array([0, 0, 3, 4]), b, np.array([0, 0, 3]))["units"], 20
        )

    def test_latch_ownership_and_dead_time(self):
        z = {
            k: np.zeros(3, dtype=int)
            for k in ("adc_time_ns", "release_ns", "compute_ns", "slack_ns", "u2a", "u2b", "u2c")
        }
        w = dict(z, u2c=np.array([10, 1, 1]))
        event = dict(first_issue=0, first_applied_half=2, thresholds=[])
        self.assertEqual(
            digital(z, w, event)["latched"],
            dict(units=1638400, owner=0, slot=2, left=[0] * 3, right=[0, 0, 10]),
        )
        with self.assertRaises(ValueError):
            digital(z, z, event)
        a = dict(
            end=np.array([10, 20]),
            command=np.array([0, 0]),
            blank=np.array([0, 0]),
            rails=np.array([0, 0]),
        )
        b = dict(
            end=np.array([10, 13, 20]),
            command=np.array([0, 1, 1]),
            blank=np.array([0, 1, 0]),
            rails=np.array([0, 0, 1]),
        )
        self.assertEqual(physical(a, b, 10)["rails"]["units"], 13)
        with self.assertRaises(ValueError):
            physical(a, b, 11)
        b["command"][:] = 0
        with self.assertRaises(ValueError):
            physical(a, b, 10)

    def test_causes_separated(self):
        a = dict(end=np.array([10, 30]), rails=np.array([0, 1]))
        b = dict(
            end=np.array([5, 10, 20, 30]),
            rails=np.array([0, 1, 1, 1]),
            blank=np.array([1, 1, 0, 0]),
            command=np.array([1, 1, 1, 1]),
        )
        d = discrepancy(a["rails"].repeat(2), b["rails"], b["end"])
        self.assertEqual(first_at_lattice(a, b, d)["units"], 5)
        with self.assertRaises(ValueError):
            first_at_lattice(a, dict(b, blank=b["blank"] * 0), d)


if __name__ == "__main__":
    unittest.main()
