"""Feasibility is evaluated before clipping or comparing requested torques."""

import unittest
from importlib.util import find_spec

from experiments.track_f_engineering import magnet


@unittest.skipUnless(find_spec("scipy"), "optional research dependency")
class StaticMagneticGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.report = magnet.run()

    def test_coverage_and_independent_enclosure(self):
        stats = self.report["metrics"]
        self.assertEqual((stats["cases"], len(self.rows)), (116, 342))
        self.assertEqual((stats["paired_cases"], stats["constrained_only"]), (48, 40))
        self.assertEqual((stats["empty_circles"], stats["yan_current_rejected"]), (6, 4))
        self.assertEqual(stats["yan_accepted_above_half_bus"], 18)
        errors = magnet.verify([{k: float(x) for k, x in r.items()} for r in self.rows])
        self.assertLess(errors["power_w"], 1e-9)
        self.assertLess(errors["gradient_nm"], 1e-10)
        comparisons = self.report["paired_torque_delta_nm"]
        self.assertEqual(comparisons.keys(), errors["paired_torque_delta_nm"].keys())
        self.assertEqual(len(comparisons), 48)
        self.assertNotIn("25", comparisons)
        for case, delta in comparisons.items():
            self.assertAlmostEqual(delta, errors["paired_torque_delta_nm"][case], places=10)

    def test_voltage_support_and_current_are_separate(self):
        at = {(r["case_id"], r["branch"]): r for r in self.rows}
        yan, constrained = at[25, 1], at[25, 2]  # Motor 1 at 12 A and 800 rpm.
        self.assertGreater(yan["required_v"], yan["limit_v"]+1)
        self.assertAlmostEqual(yan["limited_v"], yan["limit_v"])
        self.assertEqual((yan["accepted"], constrained["accepted"], yan["paired"]), (0, 1, 0))
        self.assertAlmostEqual(constrained["iq_a"], 10.87887, places=5)
        self.assertAlmostEqual(constrained["required_v"], constrained["limit_v"])
        self.assertTrue(at[54, 1]["accepted"])  # Same case with nominal Ld.
        self.assertFalse(at[80, 1]["fit_ok"])  # Motor 2 at 4 A and zero speed.
        self.assertEqual(at[80, 2]["iq_a"], 3.5)
        self.assertEqual(at[29, 1]["limited_current_a"], 9)
        self.assertNotIn((29, 2), at)  # A derated reference fails despite low voltage.
        self.assertNotIn((7, 2), at)  # 3 A at 1200 rpm has no voltage-feasible point.

    def test_cannot_omit_or_replace_an_optimum(self):
        # A valid zero-d point at standstill is suboptimal on the same current circle.
        changed = self.rows.copy()
        changed[2] = changed[0] | {"branch": 2}
        with self.assertRaisesRegex(ValueError, "optimum"):
            magnet.verify(changed)
        changed = [r if r["case_id"] != 25 else r | {"domain_ok": 0} for r in self.rows
                   if (r["case_id"], r["branch"]) != (25, 2)]
        with self.assertRaisesRegex(ValueError, "feasible"):
            magnet.verify(changed)

    def test_corrupted_units_and_decisions(self):
        for key in ("rpm", "id_a", "required_v", "duty_b", "accepted", "paired", "torque_nm"):
            changed = self.rows.copy()
            changed[1] = changed[1] | {key: changed[1][key]+0.01}
            with self.subTest(key=key), self.assertRaises(ValueError):
                magnet.verify(changed)
