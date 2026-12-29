"""Thermal scope, causal split, independent scores and damaged trace controls."""

import unittest
from importlib.util import find_spec
from unittest.mock import patch

from experiments.track_f_engineering import heat


@unittest.skipUnless(find_spec("scipy"), "optional thermal research dependency")
class HeatGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = heat.run()

    def test_independent_scores_and_blind_start(self):
        result = heat.verify(self.rows)
        self.assertEqual(self.meta["metrics"]["holdout_intervals"], 384)
        for name in heat.PRED:
            key = name+"_rmse_k"
            self.assertAlmostEqual(result[key], self.meta["metrics"][key], places=8)
        cases = self.meta["profiles"]
        self.assertEqual(cases["0"]["rmse_k"], {})
        first = [r for r in self.rows if r["profile"] and not r["time_s"]]
        self.assertEqual(len(first), 8)
        for op in ("tnn", "oltem"):
            for mode, distinct in (("blind", 1), ("measured", 2)):
                self.assertEqual(len({r[f"{op}_{mode}_winding_c"] for r in first}), distinct)
            # Better coefficients need not improve a rollout seeded from the wrong temperature.
            score = cases["8"]["rmse_k"]
            self.assertLess(score["known_measured"], score[op+"_measured"])
            self.assertGreater(score["known_blind"], score[op+"_blind"])

    def test_last_input_cannot_change_scaler_fit_or_earlier_rollout(self):
        p = heat.TEST.copy()
        p[-1, 0] = 60
        with patch.object(heat, "TEST", p):
            rows, meta = heat.run()
        for key in ("train_power_max_w", "capacities_j_per_k", "conductance_w_per_k"):
            self.assertEqual(self.meta[key], meta[key])
        for a, b in zip(self.rows, rows, strict=True):
            self.assertEqual(a != b, a["next_time_s"] == 24)

    def test_damage(self):
        for i, col in ((0, "power_sink_w"), (12, "profile"), (12, "time_s"),
                       (60, "capacity_ratio"), (108, "conductance_ratio"), (-1, "next_sink_c"),
                       (-48, "start_case_c"), (-48, "tnn_blind_board_c"),
                       (-1, "oltem_measured_core_c"), (-1, "known_measured_winding_c"),
                       (-2, "hold_blind_junction_c")):
            rows = self.rows.copy()
            rows[i] = rows[i] | {col: rows[i][col]+.1}
            with self.subTest(column=col), self.assertRaises(ValueError):
                heat.verify(rows)
