from unittest import TestCase
from unittest.mock import patch

import numpy as np

from benchmarks.track_e import wang


class WangTests(TestCase):
    def test_analytic_rigid_and_cubic_motion(self):
        # Output angle 3t²−2, motor angle 81 times output plus t³−t.
        t = np.array([-1.0, 0.0, 0.5, 2.0])
        out = np.column_stack((3*t**2-2, 6*t, 6*np.ones_like(t)))
        error = np.column_stack((t**3-t, 3*t**2-1, 6*t))
        np.testing.assert_array_equal(wang.encoder(81*out, out), np.zeros_like(out))
        np.testing.assert_array_equal(wang.encoder(81*out + error, out), error)
        with self.assertRaises(ValueError):
            wang.encoder(out[0], out)
        with self.assertRaises(ValueError):
            wang.encoder(out[0], (0, 1, np.nan))

    def test_equation_19_force_partition(self):
        # Algebra fixture only. No conversion from N to rad/s² is supplied.
        self.assertEqual(wang.forces((2, 3, -5), m=3, c=7, k=11, alpha=0.5), (11, 3))

    def test_rigid_delay_bias_uses_motor_speed(self):
        offsets = wang._timing_audit()
        self.assertAlmostEqual(offsets["common_delay_arcsec"], 0)
        motor_turns_in_40us = 1500*40e-6/60
        bias = 360*3600*motor_turns_in_40us
        self.assertAlmostEqual(offsets["output_only_delay_arcsec"], bias)
        self.assertAlmostEqual(offsets["motor_only_delay_arcsec"], -bias)

    def test_resolution_and_phase_interpretations(self):
        record = wang.probe()
        checks = record["checks"]["resolution"]
        self.assertEqual(checks["period_ticks"], 405)
        self.assertEqual(sorted(checks["counts"]), sorted(list(range(-40, 41))*5))
        self.assertEqual(checks["rigid_peak_abs_arcsec"], 49.4384765625)
        self.assertEqual(checks["half_code_bound_arcsec"], 50.6744384765625)
        self.assertEqual(record["settings"]["table1_phase_override"], {
            "stator_resistance_ohm": .25, "d_inductance_h": .0049, "q_inductance_h": .0049})
        self.assertEqual(set(record["runs"]), {"native_control", "encoder",
                                               "phase_control", "phase_encoder"})
        for name in ("encoder", "phase_encoder"):
            raw = record["runs"][name]["trace"]
            data = dict(zip(raw["columns"], np.array(raw["samples"]).T, strict=True))
            # Recover code positions from integer counts, independent of np.rint.
            scale = 2**20/(2*np.pi)
            counts = [round(x*scale)-81*round(y*scale)
                      for x, y in zip(data["motor_angle_rad"], data["load_angle_rad"], strict=True)]
            np.testing.assert_allclose(data["theta_code_rad"]*scale, counts, atol=1e-10, rtol=0)
            np.testing.assert_allclose(data["code_error_rad"], np.array(counts)/scale -
                                       data["theta_e1_rad"], atol=1e-14, rtol=0)
            self.assertGreater(abs(data["code_error_rad"]).max(), 1e-5)
        self.assertAlmostEqual(data["theta_e1_rad"][-1], .17904087412645037, delta=1e-10)

    def test_literal_observer_and_command_with_external_inputs(self):
        # Integer test vector, unrelated to the simulation or paper tuning.
        case = dict(theta=3, omega_ref=10, accel_ref=9, integral=2, f=6, fn=-4,
                    beta=(2, 3, 5), kps=4, kis=3, b0=2)
        rates, torque, error = wang.printed_adrc((5, 7, 11), **case)
        self.assertEqual(rates, (3, 12, -10))
        self.assertEqual(torque, 5.5)
        self.assertEqual(error, 3)
        for invalid in (dict(b0=0), dict(f=np.inf), dict(beta=(1, 2))):
            with self.assertRaises(ValueError):
                wang.printed_adrc((5, 7, 11), **(case | invalid))

    def test_source_clock_joint_binding_and_sign_audit(self):
        record = wang.probe()
        full = record["runs"]["native_control"]["trace"]
        obs = record["runs"]["encoder"]["trace"]
        samples = np.array(full["samples"])
        self.assertEqual(len(samples), 601)
        signals = dict(zip(obs["columns"], np.array(obs["samples"]).T, strict=True))
        np.testing.assert_allclose(signals["time_s"], np.arange(31) / 1000, rtol=0, atol=1e-16)
        for name in ("motor_angle_rad", "load_angle_rad", "motor_speed_rad_s", "load_speed_rad_s"):
            np.testing.assert_array_equal(signals[name], samples[::20, full["columns"].index(name)])
        self.assertAlmostEqual(signals["theta_e1_rad"][-1], 0.17898752092088088, delta=1e-10)
        self.assertAlmostEqual(signals["omega_e1_rad_s"][-1], 11.8224085894849, delta=1e-9)
        self.assertAlmostEqual(signals["a_e1_rad_s2"][-1], 53.1139798945195, delta=1e-7)
        self.assertEqual(record["checks"]["observer_minus_plant_rad_s2"], [-1, 1, 0])
        self.assertEqual(record["checks"]["plant_minus_reference_rad_s2"], [2, 2, -2])
        reported = record["checks"]["table2_vs_abstract"]
        self.assertEqual([r["direct_decrease"] for r in reported], [0.368, 4.88, 140])
        self.assertFalse(any(r["matches"] for r in reported))
        self.assertEqual(set(record["owners"]), set(full["columns"]) | set(obs["columns"]))
        # A plausible-looking one-tick shift must fail even with unchanged states.
        samples[:, 0] += 50e-6
        bad = dict(columns=full["columns"], samples=samples, parameters=record["settings"])
        with patch.object(wang, "run_joint", return_value=bad), self.assertRaisesRegex(
            ValueError, "clock"
        ):
            wang.probe()
