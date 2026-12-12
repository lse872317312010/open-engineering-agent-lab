"""Counterexamples against an actual delivered trace, run from a complete kit."""

import unittest
from copy import deepcopy

import numpy as np
from clock_check import reference
from timing import ROOT, matrix, read

# isort: split
from inspect_timing import MASK, check_record, rescue
from probe_check import bounds
from timing_kernel import launch


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = ROOT / "expected/timing"
        cls.rows = read(cls.folder / "report.json")["cases"]
        cls.cell = next(c for c in matrix() if c.profile == "joint")
        cls.row = next(r for r in cls.rows if r["key"] == cls.cell.key)
        with np.load(cls.folder / cls.row["trace"], allow_pickle=False) as f:
            cls.trace = dict(f)

    def test_schedule(self):
        for profile in ("fixed", "adc", "late", "joint", "early"):
            for k, v in launch(profile).items():
                np.testing.assert_array_equal(v, reference(profile)[k])
        self.assertEqual(int(MASK.sum()), self.row["affected_ticks"])
        self.assertLess(int(MASK.sum()), 5 * self.row["missed_count"])
        self.assertTrue(MASK[7220] and MASK[7227] and not MASK[7228])

    def test_hold_and_same_time_controls(self):
        check_record(self.cell, self.row, self.trace)
        for key in ["owner", "slot", "latch_a", "adc_time_ns", "adc_a", "probe_ia", "compute_ns"]:
            with self.subTest(key=key):
                altered = dict(self.trace)
                altered[key] = altered[key].copy()
                altered[key][40] += 1
                with self.assertRaises(ValueError):
                    check_record(self.cell, self.row, altered)

    def test_timing_cannot_be_promoted_by_a_clean_physical_trace(self):
        wrong = dict(self.row, joint_pass=True)
        with self.assertRaisesRegex(ValueError, "joint decision"):
            check_record(self.cell, wrong, self.trace)

    def test_touched_plant_is_not_recovery(self):
        def record(name):
            return next(
                r["arrays"]
                for r in self.rows
                if r["original"] == self.cell.original and r["profile"] == name
            )

        a = record("adc")
        b = deepcopy(record("early"))
        self.assertTrue(rescue(a, b))
        b["edge_speed_rad_s"][2] = "0" * 64
        self.assertFalse(rescue(a, b))

    def test_invalid_partial_balance(self):
        with self.assertRaisesRegex(ValueError, "charge_c"):
            bounds(dict(self.row["probe"], charge_c=3.01e-14))


if __name__ == "__main__":
    unittest.main()
