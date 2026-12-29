"""Independent checks of the conditional extension. Run with Python unittest."""

import json
import unittest

import numpy as np
from benchmarks.track_e import kahsay as k
from scipy.linalg import expm

from consistency import MODES, assess
from native import integrate
from readback import AXES, calibration
from transfer import COMPARATORS, direct_gains, oracle, separated


class FollowUp(unittest.TestCase):
    def test_bare_limit_unchanged(self):
        t2 = k.T2_CASES[0]
        for mode in ("state", "p90"):
            np.testing.assert_array_equal(integrate(t2, k.F7, mode, 0.),
                                          k._native(t2, k.F7, mode == "p90"))

    def test_comparator_channel_and_inertia(self):
        for zeta, w in COMPARATORS:
            starts = []
            for t2 in k.T2_CASES:
                gains = direct_gains(t2, zeta, w)
                kp, ki, k1, k4 = gains
                if zeta == 1:
                    np.testing.assert_allclose(gains, k.pole_gains(t2), atol=1e-12)
                lead = k.T1*t2*k.TC
                full = [lead, (kp*k.TC+k4)*t2, k.T1+(1+k1+k.TC*ki)*t2, kp, ki]
                f = [1, 2*zeta*w, w*w]
                np.testing.assert_allclose(full, lead*np.convolve(f, f), atol=1e-11)
                starts.append(oracle(t2, gains, None, .2)[:k.EVENT])
            self.assertLess(np.max(np.ptp(starts, axis=0)[:, 1]), 1e-10)
            self.assertGreater(np.max(np.ptp(starts, axis=0)[:, 0]), .01)
        self.assertAlmostEqual(round(direct_gains(.285, .7, 30)[1], 2), k.F7[1])

    def test_sign_observer_and_halving(self):
        t2 = k.T2_CASES[0]
        reference, load, _ = separated(t2, k.F7, 90., .2)
        raw = integrate(t2, k.F7, "p90", .2)
        y = raw[:, 5:9]
        fine = integrate(t2, k.F7, "p90", .2, subdivisions=2)[:, 5:9]
        err = np.max(abs(y-reference-load))
        self.assertLess(err, 1e-6)
        self.assertLess(np.max(abs(fine-reference-load))/err, .1)
        self.assertGreater(np.max(abs(y-reference+load)), 1.)
        self.assertGreater(np.max(abs(y-oracle(t2, k.F7, 90., .2, rate_as_derivative=True))), .002)
        self.assertGreater(np.max(abs(y-oracle(t2, k.F7, 90., .2, printed=True))), .005)
        self.assertTrue((raw[:k.EVENT, 2] == 0).all() and (raw[k.EVENT:, 2] == .65).all())

    def test_calibration_excludes_other_panels(self):
        fig = np.zeros((1000, 864, 3), dtype=np.uint8)
        self.assertNotIn("9b", AXES)
        with self.assertRaises(ValueError):
            calibration(fig)
        # Synthetic test of selectors. Outside the calibration panel, arbitrary
        # changes must not affect its reads or estimated delay.
        fig[80, 546:695, 0] = 255
        before = calibration(fig)
        self.assertEqual(before, json.loads(json.dumps(before)))
        fig[280:] = 255
        fig[:, :545] = 255
        fig[:, 695:] = 255
        self.assertEqual(before, calibration(fig))

    def test_common_command_bound(self):
        result, arrays = assess()
        self.assertEqual(len(arrays), 108)
        for n, lower in ((2, .0013), (3, .0014)):
            row = result["cases"][f"{n}x_f5_f7"]
            self.assertEqual(len(row["pairs"]), len(MODES)**2)
            self.assertAlmostEqual(row["minimum_pu"][0], lower)
            self.assertLess(row["max_any_pair_pu"][0], .001)
        # f7 and f9 provide a contrast where the test does not exclude the pair.
        self.assertEqual(result["cases"]["2x_f7_f9"]["pairs"]["p90_p90"]["missing_pu"],
                         [0.]*4)
        # Use the stable transfer realization directly, with a half-tick step.
        # This checks the off-grid allowance and the instantaneous me jump.
        def shifted(gains):
            _, load, (a, b, c, d) = separated(.57, gains, 90., 0.)
            transition = expm(k.DT*k.W*a)
            steady = np.linalg.solve(-a, b)
            x = expm(.5*k.DT*k.W*a) @ steady
            for i in range(1, k.LAST+1):
                load[i] += k.REF*(c @ (steady-x) + d)[:, 0]
                x = transition @ x
            return load
        diff = np.mean(abs(shifted(k.F5)-shifted(k.F7)), axis=0)
        upper = result["cases"]["2x_f5_f7"]["pairs"]["p90_p90"]["upper_pu"]
        self.assertTrue(np.all(diff <= upper))


if __name__ == "__main__":
    unittest.main()
