"""Independent normal and failure checks on the short synthetic study."""
import math
import unittest
from unittest.mock import patch

import liu_loop as loop
import numpy as np

from benchmarks.track_e import evidence
from oeal.current_control import CurrentPIState
from oeal.foc import FOCConfig
from oeal.models import PMSMState


class ClosedLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {name: loop.simulate(name, "modified") for name in loop.CASES}

    def test_native_forced_current_and_clock(self):
        self.assertEqual(loop.preflight()["native_exact_ticks"], 20)
        self.assertEqual(loop.TS, FOCConfig().control_period_s)
        self.assertEqual(loop.DT, FOCConfig().integration_step_s)
        self.assertEqual(loop.provenance()["base"], loop.MAIN)
        with patch.object(loop, "TS", 5e-6), self.assertRaisesRegex(ValueError, "clock"):
            loop.preflight()

    def test_first_move_saturation_boundaries(self):
        # At rest the half-cosine acceleration is 0.04*(pi/T)^2.
        # Compare the native law on the two adjacent realizable clocks.
        qv = 300/math.sqrt(3)/(50*math.pi+50e-6*1500*math.pi)
        for threshold, expected_tick in ((4., 354), (qv, 675)):
            limit = math.pi*math.sqrt(.04/(314*threshold))
            self.assertEqual(math.floor(limit/50e-6), expected_tick)
            for ticks in (expected_tick, expected_tick+1):
                duration = ticks*50e-6
                ref = loop.reference(loop.MOVE, duration)
                x = PMSMState()
                q, _ = loop.liu.control(x, ref, (0., 0., 0.), "modified")
                self.assertAlmostEqual(q, .04*(math.pi/duration)**2/314)
                _, cmd, _ = loop.drive(x, x, CurrentPIState(), q, 0.)
                self.assertEqual(cmd.current_reference_limited, ticks <= 354)
                self.assertEqual(cmd.voltage_limited, ticks <= 675)

    def test_recovery_and_failure(self):
        a, b, c = (self.runs[k]["metrics"] for k in ("nominal", "rapid", "overload"))
        self.assertEqual(a["current_limited_ticks"]+a["voltage_limited_ticks"], 0)
        self.assertTrue(a["tail_within_band"] and b["tail_within_band"])
        self.assertGreater(b["current_limited_ticks"], 0)
        self.assertGreater(b["voltage_limited_ticks"], 0)
        self.assertAlmostEqual(b["peak_voltage_v"], 300/math.sqrt(3))
        self.assertGreater(b["peak_abs_tracking_deg"], .1)
        self.assertGreater(b["post_move_settling_s"], 0)
        self.assertLess(b["post_move_settling_s"], .16-.035)
        self.assertGreater(c["required_rest_iq_a"], 4.)
        self.assertGreater(c["peak_iq_request_a"], 4.)
        self.assertEqual(c["peak_iq_command_a"], 4.)
        self.assertAlmostEqual(c["steady_command_torque_cap_nm"], 3.768)
        self.assertTrue(c["load_exceeds_command_cap"])
        self.assertFalse(c["tail_within_band"])
        self.assertIsNone(c["post_load_settling_s"])
        self.assertGreater(c["final_error_deg"], .1)

    def test_load_causality_and_epoch(self):
        x = np.array(self.runs["nominal"]["trace"]["samples"])
        y = np.array(self.runs["overload"]["trace"]["samples"])
        k = loop.LOAD
        self.assertTrue(np.array_equal(x[:k], y[:k]))
        for col in ["angle_rad", "speed_rad_s", "iq_a", "iq_ref_a", "vd_v", "vq_v"]:
            self.assertEqual(x[k, loop.COLS.index(col)], y[k, loop.COLS.index(col)])
        j = loop.COLS.index("speed_rad_s")
        self.assertAlmostEqual(y[k+1, j]-x[k+1, j], -4.35*50e-6/.003, delta=2e-6)

    def test_reject_altered_rows(self):
        run = self.runs["rapid"]
        x = np.array(run["trace"]["samples"])
        for column, cause in [
            ("time_s", "time or load"), ("previous_angle_rad", "speed epoch"),
            ("speed_error_rad_s", "feedback"), ("iq_limited_a", "current clipping"),
            ("voltage_limited", "voltage clipping"), ("speed_hat_rad_s", "recurrence"),
            ("integral_q_v", "recurrence"), ("speed_rad_s", "plant defect"),
        ]:
            changed = x.copy()
            changed[loop.MOVE+1, loop.COLS.index(column)] += .01
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, cause):
                loop.check(changed, run["endpoint"], "rapid", "modified")

    def test_nodes_and_ports(self):
        nodes, owners = loop.graph()
        run = dict(self.runs["nominal"], targets=loop.links("modified"))
        view = evidence._view(dict(binding="liu", owners=owners, targets={}, nodes=nodes,
                                   runs=dict(modified=run)))
        self.assertEqual(len(view["signals"]), len(loop.COLS))
        self.assertEqual({s["column"] for s in view["signals"]}, set(loop.COLS))
        targets = loop.links("modified")
        self.assertEqual(targets["iq_ref_a"], ["limit"])
        self.assertIn("observer", targets["iq_a"])
        self.assertNotIn("observer", loop.links("cta")["iq_a"])
        self.assertEqual(set(targets["measured_speed_rad_s"]), {"cta", "pi", "observer"})
        self.assertNotIn("speed_rad_s", targets)
