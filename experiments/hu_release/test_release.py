import unittest

import numpy as np
from basis import POLICIES, b, grid
from evidence import agreement, baseline, full_compare, metrics
from independent import command, physics
from policy import Schedule, calibration, local_limit


class Policies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = b.sources()
        cls.waves = {}
        for key in ("core-014", "core-056", "holdout-006", "bias-021"):
            t = grid()[key]
            tune, _ = calibration(cls.src, t.hz)
            group = {p: Schedule(cls.src, t, p, tune).run() for p in POLICIES}
            cls.waves[key] = t, tune, group

    def test_parent_anchor_and_valid_paths(self):
        for key, (t, tune, records) in self.waves.items():
            z = records["dual"]
            baseline(self.src, key, t, z, metrics(t, z))
            agreement(records, t)
            for policy, table in records.items():
                self.assertLess(max(physics(t, table).values()), 2e-8)
                self.assertLess(max(command(t, table, policy, tune[1]).values()), 2e-7)

    def test_all_three_reasons(self):
        for key, expected in (("core-014", 1), ("core-056", 0), ("holdout-006", 2)):
            t, _, records = self.waves[key]
            self.assertEqual(int(records["edge"]["trigger"][-1]), expected)
            self.assertFalse(records["edge"]["trigger"][: t.release].any())
            self.assertEqual(int(records["bounded"]["trigger"][-1]), int(expected == 1))

    def test_changed_record(self):
        t, tune, records = self.waves["core-014"]
        z = records["edge"]
        for name, tick, replacement in (
            ("trigger", 7, 1),
            ("trigger", t.release, 2),
            ("trigger", -1, 0),
            ("horizon", t.release, 40),
            ("charged", t.release, 0),
            ("u2_q", -1, 99),
            ("pending_d", 0, 99),
            ("mem_d", -1, 1),
        ):
            altered = dict(z)
            altered[name] = z[name].copy()
            altered[name][tick] = replacement
            with self.subTest(name=name, tick=tick), self.assertRaises(ValueError):
                command(t, altered, "edge", tune[1])
        for key in ("duty0_a", "mid_q", "end_d", "v0_d", "v1_d", "raw_q", "seen_d"):
            other = dict(z)
            other[key] = other[key].copy()
            other[key][8] += 0.1
            with self.subTest(channel=key), self.assertRaises(ValueError):
                physics(t, other)

    def test_no_newer_feedback_or_relabeling(self):
        t, tune, records = self.waves["holdout-006"]
        z = records["edge"]
        with self.assertRaisesRegex(ValueError, "feedback"):
            physics(t, dict(z, seen_q=z["i_q"]))
        with self.assertRaisesRegex(ValueError, "trigger"):
            command(t, z, "bounded", tune[1])
        broken = dict(records)
        broken["track"] = dict(records["track"])
        broken["track"]["mid_d"] = np.full(t.ticks, 11.0)
        with self.assertRaisesRegex(ValueError, "pre-trigger"):
            agreement(broken, t)

    def test_ill_conditioned_mismatch_kept(self):
        t, tune, _ = self.waves["core-056"]
        result = local_limit(self.src, t, tune)
        self.assertGreater(result["rho"], 1)
        with self.assertRaises(ValueError):
            full_compare(dict(ok=1), dict(ok=True))
