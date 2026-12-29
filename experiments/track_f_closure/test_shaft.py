"""Regression and negative checks for the terminal coast question."""

import unittest
from importlib.util import find_spec
from unittest.mock import patch

from experiments.track_f.wrobel.reference import mechanical
from experiments.track_f_closure import shaft


@unittest.skipUnless(find_spec("scipy"), "optional research dependency")
class CoastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.report = shaft.run()
        with (
            patch.object(shaft, "_search", side_effect=AssertionError),
            patch.object(shaft.Mechanics, "advance", side_effect=AssertionError),
            patch.object(shaft.interval, "_hold", side_effect=AssertionError),
            patch.object(shaft.control.Stand, "estimate", side_effect=AssertionError),
            patch.object(shaft.encoder, "_forward", side_effect=AssertionError),
        ):
            cls.checks = shaft.verify(cls.data, cls.report)
        cls.layers = {(r["start_tick"], r["mode"], r["holds"]): r for r in cls.data["shaft_reach"]}

    def test_delayed_minimum_and_neutral_tail(self):
        self.assertEqual(self.checks["words_by_depth"], 1679699)
        d = self.report["metrics"]["branches"]
        self.assertEqual(d["k14_immediate"]["half_holds"], 5)
        self.assertEqual(d["k14_queued"]["neutral_holds"], 2)
        self.assertGreater(self.layers[14, 1, 6]["best_radius_pu"], 0.312)
        self.assertEqual(self.layers[14, 1, 7]["half"], 90)
        raw = [r for r in self.data["shaft_native"] if (r["start_tick"], r["mode"]) == (14, 1)]
        self.assertEqual([r["applied_pu"] for r in raw[:7]], [0.5, -1, -1, 0.5, 1, 1, 1])
        self.assertEqual(raw[-1]["tick"], 79)
        self.assertTrue(all(r["issued_pu"] == 0 and r["coast_radius_pu"] < 0.3 for r in raw[6:]))
        self.assertTrue(all(r["coasting"] and not r["applied_pu"] for r in raw[7:]))

    def test_intersample_witness(self):
        row = self.layers[14, 1, 3]
        self.assertEqual((row["sampled"], row["safe"], row["hidden_code"]), (12, 10, 85))
        # 85 = 320 in base 5. Direct sub-sampling independently witnesses the overshoot.
        x = [self.data["shaft_seed"][14][c] for c in shaft.STATE] + [0.0]
        stand = self.report["parameters"]["stand"]
        peak = 0.0
        for u in (0.5, 0.0, -1.0):
            peak = max(peak, *(abs(mechanical(stand, x, u, i * 0.00005)[2]) for i in range(101)))
            x = mechanical(stand, x, u, 0.005)
            self.assertLess(abs(x[2]), 0.6)
        self.assertGreater(peak, 0.602)
        self.assertAlmostEqual(peak, row["hidden_peak_pu"], delta=2e-6)

    def test_mandatory_failure_and_original_refusal(self):
        self.assertGreater(self.layers[14, 2, 2]["min_peak_pu"], 0.608)
        self.assertEqual(self.layers[15, 1, 1]["safe"], 0)
        self.assertFalse(self.data["shaft_seed"][18]["accepted"])
        self.assertEqual(self.layers[18, 0, 0]["safe"], 0)
        self.assertNotIn((18, 2, 0), self.layers)
        self.assertNotIn((18, 1, 1), self.layers)

    def test_motor_only_recovery_and_fixed_word_budget(self):
        cases = self.data["shaft_sensing"]
        self.assertEqual([(r["start_tick"], r["mode"]) for r in cases], [(13, 1), (13, 2), (14, 1)])
        for r in cases:
            self.assertEqual((r["causal_holds"], r["causal_code"]), (r["holds"], r["best_code"]))
            self.assertGreater(r["legacy_r_pu"], 0.34)
            self.assertLess(r["causal_r_pu"], 2e-8)
            self.assertLess(r["causal_e_pu"], 1e-9)
            radius = r["noise_bound_pu"] * r["radial_gain"]
            mean = r["noise_bound_pu"] * r["mean_gain"]
            self.assertGreater(r["noise_bound_pu"], 1.25e-5)
            self.assertLess(radius, min(r["shaft_slack_pu"], r["terminal_slack_pu"]))
            self.assertLess(mean + shaft.TC * shaft.F * radius / 2, r["speed_slack_pu"])

    def test_common_encoder_phase_and_reselection(self):
        rows = self.data["shaft_encoder"]
        summary = self.report["metrics"]["encoder"]
        self.assertEqual((len(rows), summary["intervals"]), (18, 6))
        self.assertEqual(
            [summary[c] for c in ("one_count_ok", "selected", "safe", "half")], [0, 11, 11, 6]
        )
        for i, row in enumerate(rows):
            self.assertEqual(row["phase_lo"], rows[i % 6]["phase_lo"])
            self.assertEqual(row["phase_hi"], rows[i % 6]["phase_hi"])
            self.assertGreater(row["naive_r_pu"], 0.84)
            self.assertLess(row["mean_r_pu"], 2e-8)
            self.assertGreater(row["quant_added_r_pu"], 0.03)
            self.assertLess(row["fixed_noise_pu"], 1 / 4350)
            if row["selected_holds"] < 0:
                self.assertEqual(
                    (row["selected_code"], row["true_safe_slack_pu"], row["true_half_slack_pu"]),
                    (-1, 0.0, 0.0),
                )
            else:
                self.assertGreater(row["true_safe_slack_pu"], 0.0)
                self.assertEqual(row["true_half_slack_pu"] > 0, i < 6)
        self.assertEqual([r["pulses_km1"] for r in rows[:2]], [313, 314])
        with self.assertRaisesRegex(ValueError, "phase partition"):
            shaft.encoder._cover([rows[0] | {"phase_lo": 1e-14}, *rows[1:]])

    def test_corruption_and_grazing_fail_closed(self):
        for name, field in (
            ("shaft_seed", "queued_pu"),
            ("shaft_reach", "neutral"),
            ("shaft_native", "issued_pu"),
            ("shaft_sensing", "noise_bound_pu"),
            ("shaft_encoder", "pulses_km1"),
        ):
            records = self.data[name]
            changed = [records[0] | {field: records[0][field] + 1}, *records[1:]]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                shaft.verify(self.data | {name: changed}, self.report)
        with self.assertRaisesRegex(ValueError, "boundary"):
            next(shaft._search([0.0, 0.0, 0.6], []))
