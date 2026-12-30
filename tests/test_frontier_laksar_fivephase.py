"""Laksar exact machine map + actual waveform and independent negative tests."""

import math
import os
import unittest
from pathlib import Path

from benchmarks import frontier_laksar_fivephase as l


class LaksarUnitTests(unittest.TestCase):
    def test_wrong_source_identity_before_decoder(self):
        with self.assertRaisesRegex(ValueError, "wrong source identity"):
            l.run(Path("missing-laksar-source").absolute())

    def test_triangular_coefficient_order(self):
        self.assertEqual(
            l.polynomial([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 0.3, 0.4),
            1 + 2 * 0.4 + 3 * 0.4**2 + 4 * 0.3 + 5 * 0.3 * 0.4 + 6 * 0.3**2,
        )

    def test_native_torque_phase_compiler(self):
        m = l.compile_phase()
        th = 0.4
        a = m.step(
            dict(
                d=-4.0,
                q=16.0,
                d3=1.0,
                q3=2.0,
                c=math.cos(th),
                s=math.sin(th),
                c3=math.cos(3 * th),
                s3=math.sin(3 * th),
            ),
            m.initial_state,
        )["outputs"]
        self.assertAlmostEqual(a["te"], -0.01 * (-4) + 0.244 * 16 + 0.006 * 2)
        self.assertAlmostEqual(
            a["ia"], -4 * math.cos(th) - 16 * math.sin(th) + math.cos(3 * th) - 2 * math.sin(3 * th)
        )


@unittest.skipUnless(os.getenv("OEAL_LAKSAR_SOURCE"), "exact source files required")
class LaksarActualTests(unittest.TestCase):
    def test_actual_author_numerical_map_and_scope(self):
        r = l.run(Path(os.environ["OEAL_LAKSAR_SOURCE"]).resolve())
        a = r["map"]
        self.assertEqual(a["feasible_nodes"], 616088)
        self.assertEqual(a["invalid_nodes"], 67312)
        self.assertEqual(a["coeff_arrays_compared"], 74)
        self.assertEqual(a["selector_mismatch"], 65020)
        self.assertEqual(a["lookup_nodes_over_point1_A"], 141108)
        self.assertEqual(a["oracle_region_nodes_over_point1_A"], 115855)
        self.assertGreater(a["lookup_component_max_error_A"], 8700)
        self.assertLess(a["max_torque_residual_Nm"], 5e-8)
        self.assertLess(a["sampled_mI_residual_A"], 1e-12)
        self.assertLess(a["sampled_mU_residual_V"], 1e-12)
        self.assertGreater(a["dense_source_current_peak_excess_A"], 0.001)
        self.assertLess(a["dense_source_voltage_peak_excess_V"], 0.001)
        self.assertEqual(a["compiler_probes"], 1000)
        self.assertLess(a["compiler_max_abs"], 1e-12)
        c = r["scope_waveform"]["8"]
        self.assertEqual(c["samples"], 1500000)
        self.assertEqual(c["unit"], "A")
        self.assertAlmostEqual(c["rms"], 13.56763013, places=6)
        self.assertAlmostEqual(c["fundamental_hz"], 180.74958, places=3)
        self.assertFalse(r["scope_point_identity_confirmed"])
        self.assertFalse(r["ch7_voltage_scale_confirmed"])
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
