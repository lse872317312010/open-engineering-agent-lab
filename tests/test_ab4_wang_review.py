"""Readback witnesses for the new Wang check, with no archive edits."""

import unittest
from copy import deepcopy

from benchmarks import ab4_verify as original
from benchmarks import ab4_wang as wang
from benchmarks import ab4_wang_review as extra


class WangPhysical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = "f50_v75_d2_fig8"
        cls.m, cls.rows = wang.trial(50, 2, 75, "fig8")

    def test_whole_case(self):
        original.check_case("Wang", self.key, self.m, self.rows)
        extra.check_case(self.key, self.m, self.rows)

    def test_labels_and_derived_metrics(self):
        for change in ({"bus_v": 48}, {"hz": 200}, {"release_ticks": 0}, {"plateau_error_a": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                extra.check_case(self.key, self.m | change, self.rows)

    def test_paired_words_and_endpoints(self):
        for i, field, j, following in (
            (30, "staged_alpha_v", 31, "held_alpha_v"),
            (30, "next_q_a", 31, "q_a"),
        ):
            with self.subTest(field=field):
                rows = deepcopy(self.rows)
                rows[i][field] += 0.01
                rows[j][following] = rows[i][field]
                # Matching adjacent words alone do not prove correct physics.
                self.assertEqual(rows[i][field], rows[j][following])
                with self.assertRaises(ValueError):
                    extra.check_case(self.key, self.m, rows)

    def test_same_plant_but_swapped_design(self):
        # With the Fig.8 correction and the matched plant the two
        # reference responses cannot be identified by a label swap.
        self.assertTrue(extra.also_fits_other_design(self.key, self.m, self.rows))
        m, rows = wang.trial(50, 2, 75, "raw")
        wrong = m | {"design": 1}
        key = "f50_v75_d1_raw"
        original.check_case("Wang", key, wrong, rows)
        with self.assertRaisesRegex(ValueError, "controller recurrence"):
            extra.check_case(key, wrong, rows)
        self.assertFalse(extra.also_fits_other_design("f50_v75_d2_raw", m, rows))

    def test_zero_preload_and_negative_gaps(self):
        for name, value in (("held_alpha_v", 0), ("exact_gap_a", -1), ("voltage", 100)):
            rows = deepcopy(self.rows)
            if name == "voltage":
                rows[-1]["staged_alpha_v"] = value
            else:
                rows[0][name] = value
            with self.subTest(field=name), self.assertRaises(ValueError):
                extra.check_case(self.key, self.m, rows)
