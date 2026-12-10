"""Test geometric eligibility separately from realized line volt-seconds."""

import math
from unittest import TestCase

from benchmarks import fcl_voltage_boundary as gate


class FclVoltageBoundaryTest(TestCase):
    def test_closed_form_matches_brute_force_common_mode_options(self):
        for window in ((1, 7), (2, 5), (4, 3)):
            for first in range(9):
                for last in range(first, 9):
                    words = (first, (first + last) // 2, last)
                    brute = [m for m in range(-9, 10)
                             if all(window[0] <= k + m <= window[1] for k in words)]
                    expected = None if not brute else (brute[0], brute[-1])
                    self.assertEqual(gate.offset_range(words, window), expected)

    def test_pinned_voltage_and_deadline_ranges(self):
        bounds = gate.windows(1000, 240, 20)
        self.assertEqual(bounds["fixed"], (20, 980))
        self.assertEqual(bounds["all_new_up"], (260, 980))
        self.assertEqual(bounds["all_new_down"], (20, 740))
        self.assertEqual(bounds["same_words_both"], (260, 740))
        for key, fraction in (("fixed", .96), ("all_new_up", .72), ("same_words_both", .48)):
            self.assertAlmostEqual(gate.limit(1000, bounds[key])["inscribed_voltage_v"],
                                   48 * fraction / math.sqrt(3))
        self.assertLess(gate.limit(500, gate.windows(500, 240, 20)["all_new_up"])["width_ticks"],
                        250)

    def test_constructive_relocation_reuses_guard_in_both_directions(self):
        new = (200, 500, 800)
        for rising, old, shifted, shift in [
            (True, (280, 590, 900), (260, 560, 860), 60),
            (False, (100, 410, 720), (140, 440, 740), -60),
        ]:
            with self.subTest(rising=rising):
                baseline = gate.schedule(old, new, rising=rising, mode="centered")
                fast = gate.schedule(old, new, rising=rising, mode="relocated")
                self.assertEqual(baseline.plan.active, old)
                self.assertEqual(
                    (fast.reason, fast.attempted_shift), ("relocated_immediate", shift),
                )
                self.assertEqual((fast.plan.active, fast.plan.shadow), (shifted, new))
                self.assertEqual(gate.event_audit(shifted, old, rising)["line_area_ticks"],
                                 gate.target_area(new))
                self.assertEqual(gate.event_audit(new, old, not rising)["line_area_ticks"],
                                 gate.target_area(new))

    def test_previously_passed_old_edge_forces_unmodified_fallback(self):
        old, new = (200, 590, 900), (200, 500, 800)
        centered = gate.schedule(old, new, rising=True, mode="centered")
        self.assertEqual(centered.reason, "immediate")  # The already-passed leg is unchanged.
        old = (190, 590, 900)
        route = gate.schedule(old, new, rising=True, mode="relocated")
        self.assertEqual((route.reason, route.attempted_shift), ("fallback_old_edge", 60))
        self.assertEqual((route.plan.active, route.plan.shadow), (old, new))

    def test_strict_range_is_not_a_veto_for_selective_changed_edges(self):
        old, new = (100, 500, 900), (100, 520, 880)
        self.assertIsNone(gate.offset_range(new, (260, 980)))
        route = gate.schedule(old, new, rising=True, mode="relocated")
        self.assertEqual(route.reason, "immediate")
        self.assertIsNone(route.attempted_shift)

    def test_fixed_only_window_and_bad_input_do_not_get_clipped(self):
        old = (280, 590, 900)
        wide = (100, 500, 900)
        route = gate.schedule(old, wide, rising=True, mode="relocated")
        self.assertEqual((route.reason, route.plan.shadow), ("fallback_voltage", wide))
        for new, kwargs, reason in (
            ((5, 500, 900), {}, "compare_range"),
            (wide, {"fresh": False}, "stale"),
            (wide, {"ready": 1000}, "deadline"),
        ):
            route = gate.schedule(old, new, rising=True, mode="relocated", **kwargs)
            self.assertEqual(
                (route.reason, route.plan.active, route.plan.shadow), (reason, old, old),
            )

    def test_oracle_samples_each_logical_level(self):
        for rising in (True, False):
            old, new = (220, 510, 840), (260, 560, 860)

            def levels(words, tick, up=rising):
                states = [int(tick >= c) if up else int(tick < 1000 - c) for c in words]
                return states[0] - states[1], states[1] - states[2], states[2] - states[0]

            new_levels = [levels(new, tick) for tick in range(1000)]
            old_levels = [levels(old, tick) for tick in range(1000)]
            strength = [
                sum(abs(a - b) for a, b in zip(x, y, strict=True))
                for x, y in zip(new_levels, old_levels, strict=True)
            ]
            result = gate.event_audit(new, old, rising)
            expected_areas = tuple(map(sum, zip(*new_levels, strict=True)))
            self.assertEqual(result["line_area_ticks"], expected_areas)
            self.assertEqual(result["first_line_difference_tick"],
                             next(i for i, value in enumerate(strength) if value))
            centroid = sum((i + .5) * w for i, w in enumerate(strength)) / sum(strength)
            self.assertAlmostEqual(result["activity_centroid_tick"], centroid)

    def test_rotating_demand_keeps_equal_voltage_comparison(self):
        report = gate.summarize(list(gate.dense_rows()), list(gate.replay_rows()))
        self.assertTrue(report["passed"])
        self.assertEqual(report["half_attempts"], 8640)
        self.assertEqual(report["angle_fractions"]["emf"]["all_new_up"], 6162 / 36_000)
        self.assertEqual(report["angle_fractions"]["one_a"]["all_new_down"], 0.0)
        self.assertGreater(report["scheduler"]["relocated"]["admitted"], 0)
        self.assertEqual(report["scheduler"]["fixed"]["admitted"], 0)
