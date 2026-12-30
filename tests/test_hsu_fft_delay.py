import unittest

import numpy as np

from benchmarks.reproduce_hsu_fft_delay import (
    L,
    Timing,
    bandwidths,
    estimate_delay,
    fixture,
    replay,
    tuned_gain,
)


class HsuDelayTests(unittest.TestCase):
    def setUp(self):
        self.fs = 20000
        self.n = 256
        self.f = 7 * np.arange(1, 5) * self.fs / self.n
        self.t = np.arange(self.n) / self.fs
        self.x = self.signal(0)

    def signal(self, dt):
        return np.sin(2 * np.pi * np.outer(self.t + dt, self.f)).sum(axis=1)

    def estimate(self, dt, bound=80e-6):
        return estimate_delay(self.x, self.signal(dt), self.fs, self.f, bound)

    def test_coherent_signed_delay_and_independent_dft(self):
        for dt in (50e-6, -50e-6):
            result = self.estimate(dt)
            np.testing.assert_allclose(result["delay_s"], dt, atol=1e-14, rtol=0)
            self.assertLess(result["direct_dft_max_error"], 1e-10)

    def test_noncoherent_weak_alias_and_limit(self):
        with self.assertRaisesRegex(ValueError, "noncoherent"):
            estimate_delay(self.x, self.signal(50e-6), self.fs, [500], 80e-6)
        with self.assertRaisesRegex(ValueError, "weak"):
            estimate_delay(np.zeros(self.n), self.x, self.fs, self.f, 80e-6)
        with self.assertRaisesRegex(ValueError, "alias"):
            self.estimate(600e-6, 600e-6)
        with self.assertRaisesRegex(ValueError, "outside"):
            self.estimate(100e-6)

    def test_timing_unit_and_update_domain(self):
        timing = Timing(10000, 20000)
        self.assertAlmostEqual(timing.feedback_delay_s, 4.8e-6)
        self.assertAlmostEqual(timing.assumed_delay_s, 79.8e-6)
        with self.assertRaisesRegex(ValueError, "check Hz"):
            Timing(10000, 20000, modulator_hz=20000)
        with self.assertRaisesRegex(ValueError, "2x"):
            Timing(10000, 10000)

    def test_gain_and_phase_margin_domain(self):
        timing = Timing(10000, 20000)
        kp = tuned_gain(timing, self.estimate(50e-6), max_spread_s=1e-6)
        self.assertAlmostEqual(kp, L / (2 * 29.8e-6))
        for bad in (-50e-6, 0.0, 79.8e-6):
            with self.assertRaisesRegex(ValueError, "compensation"):
                tuned_gain(timing, {"mean_delay_s": bad, "spread_s": 0}, max_spread_s=1e-6)
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            tuned_gain(timing, {"mean_delay_s": 50e-6, "spread_s": 2e-6}, max_spread_s=1e-6)

    def test_distinct_bandwidth_ports_and_unstable_pole(self):
        f = np.geomspace(10, 100000, 10000)
        h = 1 / (1 + 1j * f / 1000)
        result = bandwidths(f, h)
        self.assertIsNone(result["phase_minus90_hz"])
        self.assertAlmostEqual(result["magnitude_minus3db_hz"], 997.628, places=1)
        timing = Timing(10000, 20000)
        kp = L / (2 * (timing.assumed_delay_s - timing.period_s))
        *_, nominal = fixture(timing, "observer", kp, observer_hz=5000)
        *_, mismatch = fixture(timing, "observer", kp, observer_hz=5000, inductance_scale=0.5)
        self.assertLess(nominal, 1)
        self.assertGreater(mismatch, 1)
        withheld = replay(
            timing, "observer", kp, M=256, base_bin=7, observer_hz=5000, inductance_scale=0.5
        )
        self.assertEqual(withheld["status"], "withheld_unstable")
        self.assertEqual(withheld["native_ticks"], 0)
        with self.assertRaisesRegex(ValueError, "coherent FFT domain"):
            replay(timing, "observer", kp, M=16, base_bin=2, observer_hz=5000)


if __name__ == "__main__":
    unittest.main()
