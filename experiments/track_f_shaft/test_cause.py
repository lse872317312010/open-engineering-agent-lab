"""Checks on the isolated 19-decision history. No other study runs."""

import unittest
from importlib.util import find_spec

from experiments.track_f_engineering import drive
from experiments.track_f_shaft import cause


@unittest.skipUnless(find_spec("scipy"), "optional research dependency")
class CauseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rig = drive.Mechanics(drive.bound_inputs("wrobel")[2]["stand"])
        rows, info = drive._trial(1, 1, rig)
        cls.rows, cls.meta = cause.run(rows, info["rejection"])

    def test_crossed_maps_and_state(self):
        ref = cause.verify(self.rows)
        self.assertLess(ref["peak_reference_pu"], 2e-11)
        self.assertLess(ref["peak_integration_pu"], 1e-8)
        ticks = self.meta["metrics"]["over_limit_ticks"]
        self.assertEqual([ticks[c] for c in cause.CELLS[:4]], [[], [16, 17], [17], [15, 16, 17]])
        for r in self.rows[:-1]:
            gap = r["native_shaft_pu"]-r["queued_nominal_estimate_pu"]
            self.assertAlmostEqual(gap, r["state_pu"]+r["model_pu"]+r["interaction_pu"]+
                                   r["integration_pu"], places=12)

    def test_local_timing_and_fixed_sequence_are_different(self):
        for i, r in enumerate(self.rows[1:18], 1):
            self.assertEqual(r["fixed_queued_pu"], self.rows[i-1]["fixed_no_delay_pu"])
        self.assertGreater(self.rows[14]["fixed_no_delay_pu"], .6)
        for r in self.rows[15:18]:
            self.assertEqual(r["timing_pu"], 0.)
            self.assertNotEqual(r["fixed_history_pu"], 0.)
        final = self.rows[-1]
        self.assertEqual(final["completed"], 0)
        self.assertTrue(all(final[k] == 0 for k in self.meta["masked_if_incomplete"]))
        self.assertLess(final["queued_nominal_estimate_pu"], .6)
        self.assertGreater(final["queued_stand_truth_pu"], .6)

    def test_corrupt_fields_and_refusal(self):
        for tick, col in [(8, "queue_pu"), (11, "forecast_time_s"), (15, "pre_shaft_pu"),
                          (15, "interaction_pu"), (16, "immediate_nominal_truth_pu"),
                          (17, "fixed_history_pu"), (18, "issued_pu"), (18, "native_shaft_pu")]:
            changed = self.rows.copy()
            changed[tick] = changed[tick] | {col: changed[tick][col]+1e-4}
            with self.subTest(tick=tick, col=col), self.assertRaises(ValueError):
                cause.verify(changed)
