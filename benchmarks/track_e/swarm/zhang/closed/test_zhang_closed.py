"""Independent counterexamples and interface checks for the native IP/F host."""
import unittest
from unittest.mock import patch

import drive
import numpy as np
from assess import settling
from run import inputs
from zhang_view import graph

from benchmarks.track_e import evidence
from oeal.multiphysics import joint_rhs
from oeal.studies import stream


class Tests(unittest.TestCase):
    @staticmethod
    def signals(law, label="equal", n=32):
        return dict(zip(drive.COLUMNS, drive.run(label, law, stop=n).T, strict=True))

    def test_native_parity_and_refinement(self):
        self.assertEqual(drive.baseline("equal")["max_abs_error"], 0)
        for label in ("equal", "current", "undervoltage"):
            data = drive.run(label, "ipf", stop=120)
            fine = drive.run(label, "ipf", stop=120, step=drive.DT/2)
            self.assertLess(np.max(abs(data-fine)), 2e-7)

    def test_first_action_and_latch(self):
        for law, first in (("ip", 1), ("ipf", 2)):
            cols = self.signals(law)
            q = cols["iq_request_a"]
            self.assertEqual(np.flatnonzero(q)[0], first)
            self.assertGreater(q[first], 0)
            cmd = cols["command_beta_v"]
            held = cols["held_beta_v"]
            np.testing.assert_array_equal(held[1:], cmd[:-1])
            self.assertEqual(np.flatnonzero(held)[0], first+1)
            self.assertEqual(np.flatnonzero(cols["iq_a"])[0], first+2)
            self.assertGreater(np.max(abs(held-cmd)), .001)
            self.assertEqual(cols["enabled"][-1], 0)
            self.assertEqual(cols["vd_v"][-1], cols["vd_v"][-2])

    def test_limits(self):
        current = self.signals("ip", "current", 240)
        self.assertEqual(np.flatnonzero(current["current_limited"])[0], 50)
        self.assertGreater(np.max(current["iq_request_a"]), .75)
        self.assertLessEqual(np.max(abs(current["iq_reference_a"])), .75)
        under = self.signals("ipf", "undervoltage", 630)
        self.assertEqual(np.flatnonzero(under["voltage_limited"])[0], 620)
        _, _, _, _, _, kt, pi = drive.setup("undervoltage", "ipf")
        for k, limited in ((619, False), (620, True)):
            ed = -under["id_a"][k]
            eq = under["torque_request_nm"][k]/kt-under["iq_a"][k]
            trial_d = (under["integral_d_v"][k]+under["feedforward_d_v"][k]
                       + (pi.kp_d_v_per_a+pi.ki_d_v_per_as*drive.H)*ed)
            trial_q = (under["integral_q_v"][k]+under["feedforward_q_v"][k]
                       + (pi.kp_q_v_per_a+pi.ki_q_v_per_as*drive.H)*eq)
            self.assertEqual(np.hypot(trial_d, trial_q) > 12/np.sqrt(3), limited)
        self.assertLessEqual(np.max(under["voltage_abs_v"]), 12/np.sqrt(3)+1e-10)

    def test_fixed_conditions_and_load_sign(self):
        rows = inputs()["cases"]
        self.assertEqual(len(rows), 12)
        for group in drive.SCENARIOS:
            ip, ipf = rows[group+"_ip"], rows[group+"_ipf"]
            for key in ("motor", "joint", "demand", "current_pi", "thermal", "control"):
                self.assertEqual(ip[key], ipf[key])
            self.assertGreater(ipf["speed_gains"]["td_s"], ip["speed_gains"]["td_s"])
        _, motor, joint, _, _, kt, _ = drive.setup("light", "ipf")
        right = joint_rhs(np.zeros(4), motor, joint, 0., kt)
        wrong = joint_rhs(np.zeros(4), motor, joint, 0., -kt)
        self.assertAlmostEqual(right[3]*drive.JL, -kt)
        self.assertGreater(wrong[3], 0)
        with patch.object(drive, "H", 1e-4), self.assertRaisesRegex(ValueError, "clock"):
            drive.setup("equal", "ip")

    def test_projection(self):
        trace = stream(drive.COLUMNS, drive.run("equal", "ipf", stop=8),
                       "control_ticks_and_endpoint")
        obj = dict(binding="zhang", runs=dict(control=dict(trace=trace)), **graph())
        view = evidence._view(obj)
        self.assertEqual(len(view["signals"]), len(drive.COLUMNS))
        self.assertTrue(any(e["source"] == "inverter" and e["target"] == "motor"
                            for e in view["edges"]))
        obj["targets"]["held_alpha_v"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "consumer"):
            evidence._view(obj)
        trace["units"][1] = "V"
        with self.assertRaisesRegex(ValueError, "invalid stream"):
            evidence._csv(trace)

    def test_window_semantics(self):
        y = np.array([[0., 0.], [50., 47.5], [52.5, 50.], [50., 52.6]])
        self.assertEqual(settling(y[:3], 50.), drive.H)
        self.assertIsNone(settling(y, 50.))
        self.assertEqual(settling(y[1:3], 50.), 0.)
        self.assertEqual(settling(np.vstack((y, y[1])), 50.), 4*drive.H)


if __name__ == "__main__":
    unittest.main()
