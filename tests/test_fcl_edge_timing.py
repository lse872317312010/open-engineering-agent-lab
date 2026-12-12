"""Input faults, independent level oracle, and same-plant closed-loop smoke."""

from unittest import TestCase

from benchmarks import fcl_edge_timing as fcl


def oracle_up_word(edge):
    # Bit zero is clock zero; a rise at tick e makes clocks e..999 high.
    return ((1 << 1000) - 1) ^ ((1 << edge) - 1)


def splice(old, new, ready):
    # Live comparator can only produce an equality event when written before
    # the match. Find whether either event actually exists via one-hot masks.
    before = (1 << ready) - 1
    event = ((1 << old) & before) | ((1 << new) & ~before)
    return (event & -event).bit_length() - 1 if event else None


def checked_plan(old, proposal, **changes):
    inputs = dict(
        epoch=8, old_epoch=7, adc_epoch=8, angle_epoch=8,
        rising=True, ready=240, guarded=True,
    )
    return fcl.decide(old, proposal, **(inputs | changes))


class FCLEdgeTimingTests(TestCase):
    def test_single_leg_missing_edge_counterexample_and_mirror(self):
        self.assertIsNone(fcl.naive_edge(600, 160, 240))
        self.assertAlmostEqual(fcl.pole_vus(fcl.high_ticks(None, True)), 0.0)
        self.assertAlmostEqual(fcl.pole_vus(fcl.high_ticks(600, True)), 96.0)
        self.assertAlmostEqual(fcl.pole_vus(fcl.high_ticks(160, True)), 201.6)
        self.assertAlmostEqual(fcl.pole_vus(fcl.high_ticks(None, False)), 240.0)
        self.assertAlmostEqual(fcl.pole_vus(fcl.high_ticks(600, False)), 144.0)
        self.assertAlmostEqual(fcl.pole_vus(fcl.high_ticks(160, False)), 38.4)
        up = checked_plan((600, 620, 640), (160, 520, 540))
        dn = checked_plan((400, 380, 360), (840, 480, 460), rising=False)
        self.assertEqual(up.reason, "deferred_guard")
        self.assertEqual(dn.reason, "deferred_guard")
        self.assertEqual(up.active, (600, 620, 640))
        self.assertEqual(dn.active, (400, 380, 360))

    def test_guard_before_equal_after_and_unchanged_near_edge(self):
        old = (500, 100, 650)
        self.assertEqual(checked_plan(old, (259, 100, 650)).reason, "deferred_guard")
        self.assertEqual(checked_plan(old, (260, 100, 650)).reason, "immediate")
        self.assertEqual(checked_plan(old, (261, 100, 650)).reason, "immediate")
        self.assertEqual(checked_plan((259, 100, 650), old).reason, "deferred_guard")
        self.assertEqual(checked_plan(old, old).reason, "unchanged")
        self.assertEqual(checked_plan(old, (260, 100, 650), guarded=False).reason, "shadow")
        self.assertEqual(checked_plan((800, 900, 350), (740, 900, 350),
                                      rising=False).reason, "deferred_guard")
        self.assertEqual(checked_plan((650, 900, 350), (740, 900, 350),
                                      rising=False).reason, "immediate")

    def test_invalid_or_stale_neither_applies_nor_replaces_shadow(self):
        old = (500, 600, 700)
        valid = (400, 450, 550)
        for guarded in (False, True):
            for proposal, changes, reason in (
                (valid, {"adc_epoch": 7}, "stale"),
                (valid, {"angle_epoch": 7}, "stale"),
                (valid, {"adc_epoch": 9}, "stale"),
                ((400, 450, 981), {}, "compare_range"),
                ((400, 450, 19), {}, "compare_range"),
                ((400, 450), {}, "compare_range"),
                (valid, {"ready": 1000}, "deadline"),
                (valid, {"ready": -1}, "deadline"),
            ):
                with self.subTest(guarded=guarded, reason=reason, changes=changes):
                    plan = checked_plan(old, proposal, guarded=guarded, **changes)
                    self.assertEqual((plan.active, plan.shadow), (old, old))
                    self.assertEqual((plan.active_epoch, plan.shadow_epoch), (7, 7))
                    self.assertEqual(plan.reason, reason)
        deferred = checked_plan(old, (400, 450, 210))
        self.assertEqual(deferred.active, old)
        self.assertEqual(deferred.active_epoch, 7)
        self.assertEqual(deferred.shadow, (400, 450, 210))
        self.assertEqual(deferred.shadow_epoch, 8)

    def test_two_direction_grid_against_level_words(self):
        both_naive_losses = 0
        both_guard_eligible = 0
        edges = range(4, 1000, 4)
        for rising in (True, False):
            for old in edges:
                for new in edges:
                    # Guard eligibility independently expressed as either an
                    # unchanged event or equality over the forbidden prefix.
                    prefix = (1 << 260) - 1
                    onset = (1 << old) | (1 << new)
                    allowed = old == new or (onset & prefix) == 0
                    if fcl.admit_edge(old, new, 240) != allowed:
                        self.fail((rising, old, new, "guard mismatch"))
                    candidate = fcl.naive_edge(old, new, 240)
                    if candidate != splice(old, new, 240):
                        self.fail((rising, old, new, "equality mismatch"))
                    both_naive_losses += candidate is None
                    both_guard_eligible += allowed
                    ideal_edge = new if allowed else old
                    observed = fcl.high_ticks(ideal_edge, rising)
                    level = oracle_up_word(ideal_edge)
                    if not rising:
                        level ^= (1 << 1000) - 1
                    if observed != level.bit_count() or not 0 < observed < 1000:
                        self.fail((rising, old, new, "guarded area/edge mismatch"))
        self.assertEqual(both_naive_losses, 22_420)
        self.assertEqual(both_guard_eligible, 68_578)

    def test_closed_loop_contract_and_pole_ledger(self):
        for rpm, step in fcl.CASES:
            for guarded in (False, True):
                with self.subTest(rpm=rpm, step=step, guarded=guarded):
                    trace = list(fcl.trace(rpm, step, guarded))
                    self.assertEqual(len(trace), 800)
                    result = fcl.metrics(trace)
                    self.assertLess(result["max_oracle_error_a"], 1e-8)
                    if rpm == 0 and step == 1:
                        self.assertAlmostEqual(
                            result["step_sample_to_first_revised_edge_us"],
                            1.995 if guarded else 6.995, places=5,
                        )
                    last_edges = (-500, -500, -500)
                    for row in trace:
                        start = row["sample_tick"]
                        self.assertEqual(row["ready_tick"] - start, 240)
                        edge = row["edge_ticks"]
                        self.assertTrue(all(e - p >= 40 for p, e in
                                            zip(last_edges, edge, strict=True)))
                        last_edges = edge
                        was_rising = row["direction"] == "up"
                        for e, actual in zip(edge, row["applied_pole_vus"], strict=True):
                            count = oracle_up_word(e - start).bit_count()
                            if not was_rising:
                                count = 1000 - count
                            self.assertAlmostEqual(actual, count * 0.24)
                        self.assertAlmostEqual(sum(row["applied_line_vus"]), 0.0)
                        commit = row["active_compare_commit_tick"]
                        if commit is not None:
                            self.assertLessEqual(commit, row["first_level_difference_tick"])
                            self.assertLessEqual(row["first_level_difference_tick"],
                                                 row["first_revised_edge_tick"])
                        if row["reason"] == "immediate":
                            self.assertEqual(commit, row["ready_tick"])
                            self.assertGreaterEqual(row["first_level_difference_tick"] - commit,
                                                    20)
