"""Short independent witnesses. Full-case and integrity checks live in run.py --verify."""

import unittest
from dataclasses import replace

import numpy as np
from kahsay_checks import graph, observer_error
from kahsay_loop import (
    CASES,
    CONFIG,
    INNER,
    OMEGA,
    OUTER,
    PAIRS,
    SPEED_DT,
    TORQUE,
    advance_observer,
    execute,
    hardware,
    parameters,
)

from benchmarks.track_e import kahsay as k
from oeal.multiphysics import run_joint
from oeal.studies import stream


class ClosedLoop(unittest.TestCase):
    def test_oeal_run_joint_prefix_and_actual_hold(self):
        # F7's request is above +10 A for this entire 4 ms prefix.
        # Native run_joint can therefore reproduce every mechanical,
        # electrical and thermal sample with its fixed 10 A reference.
        duration = .004
        case = CASES["step"]
        outer, inner = execute(case, duration=duration)
        motor, joint, c, _ = hardware(case, duration=duration)
        fixed = replace(c, iq_reference_a=c.current_limit_a)
        native = run_joint(motor, fixed, joint=joint)
        np.testing.assert_array_equal(inner[:, :10], native["samples"][:, :10])
        x = dict(zip(INNER, inner.T, strict=True))
        self.assertTrue(np.all(x["current_limited"] == 1))
        self.assertTrue(np.all(x["iq_reference_a"] == 10.))
        self.assertEqual(x["iq_a"][0], 0.)
        self.assertGreater(x["iq_request_a"][0], 34.)
        self.assertEqual(x["beta_v"][0], 0.)
        self.assertAlmostEqual(x["beta_v"][1], 16.3)
        self.assertEqual(x["iq_a"][1], 0.)
        self.assertGreater(x["iq_a"][2], 0.)
        self.assertTrue(np.all(outer[:, OUTER.index("integral_nm")] == 0))

    def test_mechanical_conversion_and_pairs(self):
        for name, direct in PAIRS.items():
            params = parameters(CASES[name])
            self.assertEqual(replace(CASES[name], mode="direct"), CASES[direct])
            self.assertAlmostEqual(params["motor"]["inertia_kg_m2"]*OMEGA/TORQUE, k.T1)
            self.assertAlmostEqual(params["joint"]["load_inertia_kg_m2"]*OMEGA/TORQUE,
                                   CASES[name].t2_s)
            self.assertAlmostEqual(OMEGA*params["joint"]["stiffness_nm_per_rad"]*k.TC, TORQUE)
            self.assertAlmostEqual(params["torque_constant_nm_per_a"], .315)
        self.assertLess(CASES["overload"].current_limit_a*.315, k.LOAD)
        self.assertGreater(CASES["clipped"].current_limit_a*.315, k.LOAD)

    def test_observer_stationarity_and_wrong_wiring(self):
        state = np.array([.5, .65, 0.])
        corrected = advance_observer(0., state, 50., .65, printed=False)
        drawn = advance_observer(0., state, 50., .65, printed=True)
        np.testing.assert_array_equal(state, corrected)
        self.assertGreater(abs(drawn[0]-.5), .001)
        outer, _ = execute(CASES["nominal"], duration=.02)
        data = dict(zip(OUTER, outer.T, strict=True))
        self.assertLess(np.max(observer_error(data, False)), 1e-10)
        self.assertGreater(np.max(observer_error(data, True)), .001)
        data["motor_torque_nm"] = data["torque_request_nm"]
        self.assertGreater(np.max(observer_error(data, False)), 1e-6)

    def test_view_and_no_hidden_sensor_edges(self):
        for name in ("direct", "nominal", "drawn"):
            outer, _ = execute(CASES[name], duration=.002)
            trace = stream(OUTER, outer, "control_ticks_and_endpoint")
            view = graph(name, CASES[name], trace)
            columns = {s["column"]: s["unit"] for s in view["signals"]}
            self.assertEqual(columns, dict(zip(OUTER, trace["units"], strict=True)))
            incoming = {e["signal"] for e in view["edges"] if e["target"] == "feedback"}
            fields = {"shaft_nm", "true_rate_term_nm"} if name == "direct" else {"motor_torque_nm"}
            self.assertEqual(incoming, {name+"."+x for x in fields | {"motor_speed_rad_s"}})

    def test_clock_and_alignment(self):
        self.assertEqual(round(SPEED_DT/CONFIG.control_period_s), 10)
        self.assertEqual(CONFIG.delay_samples, 1)
        with self.assertRaises(ValueError):
            execute(CASES["nominal"], duration=SPEED_DT+CONFIG.control_period_s)
        with self.assertRaises(ValueError):
            hardware(replace(CASES["nominal"], mode="unknown"))
        with self.assertRaises(ValueError):
            hardware(replace(CASES["nominal"], current_limit_a=-10.))


if __name__ == "__main__":
    unittest.main()
