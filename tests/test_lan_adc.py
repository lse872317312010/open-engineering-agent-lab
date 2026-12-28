"""Pulse observation constraints do not authorize controller or hardware use."""

import math
import unittest

import numpy as np

from benchmarks import lan_adc as a
from oeal.algorithm_model import compile_model


class SamplingTests(unittest.TestCase):
    def test_quiet_window(self):
        width, ticks, phases = a.events()
        self.assertTrue(np.all(np.diff(phases) > 0))
        self.assertLessEqual(max(abs(ticks/a.TB)), width)
        self.assertLessEqual(max(abs(ticks/a.TB-a.LATENCY)), width)
        self.assertTrue(np.all(np.isin(np.sign(ticks), (-1, 0, 1))))
        self.assertFalse(np.any((ticks > 0) & (ticks/a.TB < a.LATENCY)))
        self.assertEqual(len(set(ticks)), len(phases))

    def test_matched_early_read_inversion_with_nonzero_initial_carry(self):
        src = a.source()
        model = compile_model(a.specification(src), src)
        for idx in a.l.MOTORS:
            r, inductance, u1, u2 = a.motor(idx)
            h = 2*a.T
            for time in (a.T*.75, a.T*1.6, h):
                p = math.exp(-r*time/inductance)
                lo, hi = -.01*p+(1-p)*u1/r, .023*p+(1-p)*u2/r
                x = dict(i1=lo, i2=hi, u1=u1, u2=u2, h=h)
                pole, reconstructed = a.invert(x, .033, r, time)
                self.assertAlmostEqual(reconstructed, inductance, 14)
                packet = dict(p1a=lo, p1b=lo, p1c=lo, p2a=hi, p2b=hi, p2c=hi,
                              u1=u1, u2=u2, r=r, h=h, d0=.033)
                y = model.step(packet)["outputs"]
                self.assertAlmostEqual(y["decay"], pole)
                self.assertAlmostEqual(y["Lq_est"], h*(u2-u1)/(hi-lo))
                with self.assertRaises(ValueError):
                    a.invert(x, .033, r, 1.1*h)
                with self.assertRaises(ValueError):
                    a.invert(x | {"i1": hi}, .033, r, time)

    def test_enclosures_and_observation_error(self):
        for width in (1, 2):
            self.assertEqual(a.common_leads(a.T*width)["interpretation"], "excluded")
            broad = a.common_leads(a.T*width, math.sqrt(3)*a.LSB)
            self.assertEqual(broad["interpretation"], "inconclusive")
        for i in a.l.MOTORS:
            b = a.bounds(i, 2*a.T)
            self.assertGreater(b["difference_low_A"], b["gap_rounding_alone_A"])
            self.assertGreater(b["matched_floor_H"], a.REPORTED[i])

    def test_shunts_and_clip_rejection(self):
        rng = np.random.default_rng(74)
        d, q = rng.uniform(-12., 12., (2, 1000))
        _, _, actual = a.read_abc(d, q)
        self.assertLess(np.max(abs(actual-q)), math.sqrt(3)*a.LSB/2)
        with self.assertRaises(ValueError):
            a.read_abc(d+50, q)

    def test_signed_center_filter_can_overshoot(self):
        # A positive averaging kernel cannot produce this overshoot.
        rows = []
        for _ in range(6):
            for q in [0., 0., 1., 1., 1., 0., 0.]:
                rows.append([0.]*5+[q]+[0.]*4+[q])
        fit, raw = a.local_peaks(rows, 1, 5, 2, "adc")
        self.assertTrue(np.all(fit > raw))
        self.assertTrue(np.all(raw == 1))
