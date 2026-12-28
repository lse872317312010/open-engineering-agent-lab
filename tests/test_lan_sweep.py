"""Independent pulse timing, phase orientation, gain and closed-loop guards."""

import cmath
import math
import unittest

import numpy as np

from benchmarks import lan_sweep as lan
from oeal.algorithm_model import compile_model
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm


class LanSweep(unittest.TestCase):
    def test_three_pairs_plus_gap_at_two_widths(self):
        for index in (1, 2):
            for width in (1, 2):
                volts, starts = lan.timed_voltages(index, width)
                self.assertEqual(starts, [1000, 1500, 2000, 3000, 3500, 4000])
                self.assertEqual(np.count_nonzero(volts[:, 1]), 12*width)
                for j, k in enumerate(starts):
                    ud, uq = (v[j//3] for v in lan.LEVELS[index])
                    np.testing.assert_array_equal(volts[k:k+3*width, 0], ud)
                    np.testing.assert_array_equal(volts[k:k+3*width, 1],
                                                  np.repeat([uq, 0., -uq], width))
        with self.assertRaises(ValueError):
            lan.timed_voltages(1, 3)

    def test_q_pair_domain(self):
        sample = dict(h=lan.T, u1=1., u2=2., i1=1., i2=2.)
        lan.q_guard(sample)
        for change in (dict(i2=1.), dict(i2=.9), dict(i2=1.001), dict(u2=.5),
                       dict(h=0.), dict(h=float("nan"))):
            with self.assertRaises(ValueError):
                lan.q_guard(sample | change)

    def test_matched_continuous_loop_inverts_to_parameters(self):
        source = lan.source()
        spec = lan.specification(source)
        model = compile_model(spec, source)
        for motor in lan.MOTORS.values():
            r, inductance = motor.stator_resistance_ohm, motor.d_inductance_h
            for f in lan.LOW:
                w = math.tau*f
                g = cmath.exp(-1j*w*lan.T)/(1j*w*lan.T)
                sample = lan.correction_input(f, r, inductance, lan.T, abs(g), cmath.phase(g))
                res = model.step(sample)["outputs"]
                self.assertAlmostEqual(res["resistance"], r, places=12)
                self.assertAlmostEqual(res["inductance"], inductance, places=14)
                with self.assertRaises(ValueError):
                    lan.correction_input(f, r, inductance, lan.T, abs(1/g), cmath.phase(1/g))
        with self.assertRaises(ValueError):
            confirm_generated(generate_algorithm(spec, source), source, "lan-eq16")

    def test_nonunity_mismatch_and_ignored_imaginary_part(self):
        source = lan.source()
        model = compile_model(lan.specification(source), source)
        r, inductance = .063, .00013
        rs, ls = 1.08*r, .94*inductance
        w = math.tau*75
        ratio = (r+1j*w*inductance)/(rs+1j*w*ls)
        g = cmath.exp(-1j*w*lan.T)/(1j*w*lan.T*ratio)
        s = lan.correction_input(75, rs, ls, lan.T, abs(g), cmath.phase(g))
        res = model.step(s)["outputs"]
        self.assertGreater(abs(res["resistance"]-r), 1e-5)
        self.assertAlmostEqual(res["resistance"]/r, abs(ratio)/ratio.real, places=13)
        self.assertAlmostEqual(res["inductance"]/inductance, abs(ratio)/ratio.real, places=13)

    def test_native_closed_and_parallel_gain(self):
        src = lan.source()
        params = dict(r=.063, l0=.00013, delay=lan.T, gamma=.5)
        gains = compile_model(lan.gains_spec(src), src).step(params)["outputs"]
        kp, ki = gains["prop"], gains["series"]
        self.assertAlmostEqual(kp*ki, gains["integral"])
        with self.assertRaisesRegex(ValueError, "series/parallel"):
            lan.closed(lan.MOTORS[1], params, kp, ki, ki)
        rows, _, metrics = lan.closed(lan.MOTORS[1], params, kp, ki, kp*ki)
        self.assertEqual(len(rows), 301)
        self.assertTrue((rows[:, 12] == 0).all())
        self.assertLess(metrics["max_reference_error_a"], lan.NATIVE_TOL)
        self.assertLess(metrics["step_fft_error"], lan.FRF_RTOL)
        self.assertAlmostEqual(metrics["bandwidth_hz"], metrics["observed_bandwidth_hz"], places=4)

    def test_chirp_and_pilot_tones_have_enough_energy(self):
        for kind in ("chirp", "multisine"):
            series = lan.excitation(kind)
            np.testing.assert_array_equal(series[:1000], series[-1000:])
            self.assertAlmostEqual(float(np.mean(series[1000:])), 0., places=14)
            spectrum = np.fft.rfft(series[1000:])[lan.FREQ]
            self.assertTrue(np.all(np.abs(spectrum) > 1e-6))
        with self.assertRaises(ValueError):
            lan.excitation("custom")
