"""Numerical and causal invariants of the long-frame encoder replay."""

import math
from dataclasses import replace
from unittest import TestCase

from benchmarks import encoder_angle_replay as enc


class EncoderReplayTests(TestCase):
    def test_missing_middle_sample_needs_true_elapsed_time(self):
        # For 10 pole pairs at 7000 rpm the angular velocity is 0.42 el. deg/us.
        self.assertAlmostEqual(enc.line(25.2, 0.0, 60.0, 35.0), 39.9)
        self.assertAlmostEqual(enc.line(25.2, 0.0, 30.0, 35.0) - 39.9, 14.7)
        self.assertAlmostEqual(enc.true_d(2.1), -0.36643708, places=6)

    def test_nonuniform_quadratic_exact_for_constant_acceleration(self):
        def angle(t):
            return 100 + 0.4 * t + 9e-6 * t * t

        # Last aperture at 92 us; the previous two are at 61 and 0 us.
        self.assertAlmostEqual(
            enc.quadratic(angle(92), angle(61), angle(0), 31, 61, 45), angle(137), places=12,
        )

    def test_noise_weights_and_spatial_error_use_distinct_oracles(self):
        for evaluator, expected in (
            (lambda a, b, c: enc.line(a, b, 30, 45), (2.5, -1.5, 0)),
            (lambda a, b, c: enc.quadratic(a, b, c, 30, 30, 45), (4.375, -5.25, 1.875)),
        ):
            basis = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
            weights = tuple(evaluator(*x) for x in basis)
            self.assertEqual(weights, expected)
            white_gain = math.hypot(*weights)
            self.assertAlmostEqual(white_gain, 2.915476 if expected[-1] == 0 else 7.086519,
                                   places=5)
            # A coherent component cannot be checked using root-sum-square weights.
            w = 2 * math.pi * 16800 * 30e-6

            real = evaluator(*(0.05 * math.cos(-j * w) for j in range(3)))
            imag = evaluator(*(0.05 * math.cos(math.pi / 2 - j * w) for j in range(3)))
            ripple_peak = math.hypot(real, imag)
            self.assertAlmostEqual(ripple_peak, 0.19994 if expected[-1] == 0 else 0.57475,
                                   delta=0.0003)

    def test_cv_zero_density_matches_independent_linear_fit(self):
        t = (0, 30, 63, 114, 140)
        z = (2, 3.75, 5.66, 9.03, 10.22)
        cv = enc.CV.start(z[1], z[0], t[1] - t[0])
        for j in range(2, len(t)):
            cv.update(z[j], t[j] - t[j - 1], density=0.0)
        mean_t, mean_z = sum(t) / len(t), sum(z) / len(z)
        slope = sum((ti - mean_t) * (zi - mean_z) for ti, zi in zip(t, z, strict=True)) / sum(
            (ti - mean_t)**2 for ti in t
        )
        self.assertAlmostEqual(cv.velocity, slope, places=12)
        self.assertAlmostEqual(cv.deg, mean_z + (t[-1] - mean_t) * slope, places=12)

    def test_frame_arrival_cutoff_and_two_independent_time_targets(self):
        case = enc.HOLDOUT[0]
        # The fourth frame arrives between a Park deadline and voltage computation.
        timings = ((0, 4800), (6000, 10800), (12000, 16800), (18000, 22200))
        src = [enc.Frame(i, t, a, case.theta(t) % 360.0) for i, (t, a) in enumerate(timings)]
        changed = src[:3] + [replace(src[3], measured_deg=(src[3].measured_deg + 0.5) % 360)]
        base, changed_trace = enc.replay(case, 1e-8, src)[0], enc.replay(case, 1e-8, changed)[0]
        self.assertEqual(
            [r for r in base if r["deadline_tick"] < 22200],
            [r for r in changed_trace if r["deadline_tick"] < 22200],
        )
        park, voltage = [r for r in base if r["adc_tick"] == 22000]
        self.assertEqual((park["source_seq"], voltage["source_seq"]), (2, 3))
        self.assertEqual((park["target_tick"], voltage["target_tick"]), (22000, 23500))
        self.assertAlmostEqual(park["line_residual_deg"], 0, places=10)
        self.assertAlmostEqual(voltage["cv_residual_deg"], 0, places=10)

    def test_faults_remain_visible_and_do_not_advance_estimator(self):
        case = enc.HOLDOUT[-1]
        rows, ledger = enc.replay(case, 1e-8)
        self.assertTrue(all(r["frame_arrived"] is None or r["frame_arrived"] <= r["deadline_tick"]
                            for r in rows))
        self.assertTrue(any(r["status"] == "stale" and r["cv_residual_deg"] is None for r in rows))
        actions = {(f["seq"], f["disposition"]) for f in ledger}
        self.assertTrue({(18, "accepted"), (28, "duplicate"), (55, "ordered_reject"),
                         (85, "reset"), (104, "crc")}.issubset(actions))
        self.assertTrue({42, 55, 80, 81, 82, 83, 84, 104}.isdisjoint(
            r["source_seq"] for r in rows
        ))
        self.assertTrue(any(r["status"] == "bootstrap" and r["source_seq"] == 85 for r in rows))
        self.assertTrue(any(r["status"] == "ok" and r["source_seq"] == 87 for r in rows))
        locked = [r for r in rows if r["deferred"]]
        self.assertTrue(locked)
        self.assertTrue(any(f["disposition"] == "not_seen" for f in ledger))
        self.assertTrue(all(r["target_tick"] - r["adc_tick"] == 2500 for r in locked))

    def test_freeze_training_and_holdout_separation(self):
        q, scores = enc.choose_density()
        self.assertEqual(tuple(scores), enc.DENSITIES)
        self.assertEqual(q, 1e-8)
        self.assertTrue({c.seed for c in enc.TRAIN}.isdisjoint(c.seed for c in enc.HOLDOUT))
        self.assertTrue({c.name for c in enc.TRAIN}.isdisjoint(c.name for c in enc.HOLDOUT))
        for c in enc.HOLDOUT:
            traces, _ = enc.replay(c, q)
            summary = enc.metrics(traces)
            for epoch in enc.EPOCHS:
                availability = summary[epoch]["availability"]
                self.assertEqual(sum(availability.values()), 920)
                for method in enc.METHODS:
                    m = summary[epoch][method]
                    self.assertTrue(0 <= m["p95_deg"] <= m["max_deg"])
