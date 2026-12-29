"""Queue, common-prefix and independent shaft reference tests."""

import unittest
from importlib.util import find_spec
from unittest.mock import patch

from experiments.track_f_engineering import drive


@unittest.skipUnless(find_spec("scipy"), "optional benchmark transition")
class MatchedShaft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.report = drive.run()

    def test_paired_outcomes_and_refusal(self):
        with patch.object(drive.b, "native_advance", side_effect=AssertionError), \
             patch.object(drive.b, "select_move", side_effect=AssertionError):
            result = drive.verify(self.rows)
        self.assertEqual((result["matched_ticks"], result["stopped_pairs"]), (1550, 6))
        for delay in (0, 1):
            scores = self.report["metrics"][f"stress_d{delay}"]
            self.assertTrue(scores["complete"])
            pi, mpc = scores["pi"], scores["mpc"]
            self.assertLess(pi["load_speed_mae_pu"], mpc["load_speed_mae_pu"])
            self.assertEqual((pi["shaft_violations"], mpc["shaft_violations"]), (19+2*delay, 0))
            end = self.report["metrics"][f"rejection_d{delay}"]
            self.assertFalse(end["complete"])
            self.assertEqual(end["rejection"]["tick"], 20+delay)
            self.assertLess(end["rejection"]["best_margin_pu"], 0.)
            last = [r for r in self.rows if r["case"] == 2 and r["delay"] == delay
                    and not r["stand"]][-1]
            self.assertEqual(last["tick"]+1, end["rejection"]["tick"])
            self.assertEqual(last["rejected_at_next_tick"], 1)

    def test_frozen_nominal_predictor_misses_stand_limit(self):
        for d in (0, 1):
            metrics = self.report["metrics"]
            self.assertTrue(metrics[f"stand_nominal_d{d}"]["complete"])
            end = metrics[f"stand_stress_d{d}"]
            self.assertEqual(end["rejection"]["tick"], 17+d)
            self.assertEqual(end["mpc"]["shaft_violations"], 3)
            rows = [r for r in self.rows if r["case"] == 1 and r["delay"] == d and r["stand"]]
            for r in rows[-3:]:
                self.assertGreater(r["mpc_pred_shaft_margin_pu"], 0.)
                self.assertLess(r["mpc_shaft_margin_pu"], 0.)
                self.assertAlmostEqual(r["mpc_shaft_nm"], r["mpc_twist_rad"]*.0044/.203/.0026)
        bad = self.rows.copy()
        bad[1001] = bad[1001] | {"pi_load_rad_s": .02}
        with self.assertRaises(ValueError):
            drive.verify(bad)

    def test_queue_at_saturation_and_conditional_integration(self):
        step = [r for r in self.rows if r["case"] == 1 and r["delay"] == 1]
        for name in ("pi", "mpc"):
            self.assertEqual(step[8][name+"_command_pu"], 1.)
            self.assertEqual(step[8][name+"_applied_pu"], 0.)
            self.assertEqual(step[9][name+"_applied_pu"], 1.)
        self.assertGreater(step[8]["pi_raw_pu"], 1.)
        self.assertEqual(step[8]["pi_i_old_pu"], step[8]["pi_i_next_pu"])
        self.assertGreater(step[10]["pi_i_next_pu"], step[10]["pi_i_old_pu"])

    def test_reject_changed_state_decision_or_clock(self):
        for key in ("pi_i_next_pu", "mpc_feasible_pairs", "mpc_cost", "mpc_est_load_pu",
                    "next_time_s", "pi_applied_pu", "mpc_second_pu", "rejected_at_next_tick"):
            rows = self.rows.copy()
            rows[8] = rows[8] | {key: rows[8][key]+1}
            with self.subTest(signal=key), self.assertRaises(ValueError):
                drive.verify(rows)
        # Even a self-consistent altered shaft margin fails the RK polynomial identity.
        rows = self.rows.copy()
        rows[0] = rows[0] | {"mpc_shaft_pu": 1e-8, "mpc_shaft_margin_pu": .6-1e-8}
        with self.assertRaises(ValueError):
            drive.verify(rows)
