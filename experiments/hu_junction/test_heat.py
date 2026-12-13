"""Pre-registered analytic and fault cases for the detached junction audit."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from heat import (
    DT,
    Foster,
    extract,
    fit,
    from_image,
    load_points,
    pulse_targets,
    read_source,
    sample_curve,
    validate_samples,
)
from history import check_records, check_watts, verify_column
from spice import check_run, executable, values_at


class Analytic(unittest.TestCase):
    def setUp(self):
        self.net = Foster([2e-4], [1.0])

    def test_scale_and_timing(self):
        self.assertEqual(self.net.z(0.0), 0)
        self.assertAlmostEqual(self.net.z(2e-4), 1 - np.exp(-1), places=14)
        self.assertAlmostEqual(self.net.z(2e-4, 0.5), 1 / (1 + np.exp(-1)), places=14)
        self.assertAlmostEqual(self.net.z(1e-5, 1), 1)
        self.assertAlmostEqual(self.net.z(1e-5, 1e-8), self.net.z(1e-5))
        np.testing.assert_array_equal(self.net.filter([0, 0]), [0, 0])
        inp = [0, 2, 2, 2, 2, 0, 0, 0, 0]
        peak = 14.8 * (1 - np.exp(-1))
        y = self.net.filter(inp)
        self.assertEqual(y[0], 0)
        self.assertAlmostEqual(y[1], 14.8 * (1 - np.exp(-0.25)))
        self.assertAlmostEqual(y[4], peak)
        self.assertAlmostEqual(y[8], peak * np.exp(-1))
        np.testing.assert_allclose(y, self.net.convolve(inp), atol=1e-13)
        self.assertAlmostEqual(self.net.filter([1] * 1024)[-1], 7.4)
        self.assertEqual(DT, 50e-6)

    def test_repetitive_and_allocation(self):
        net = Foster([5e-5, 2e-3], [0.75, 0.25])
        y = net.filter([1, 0, 0, 0] * 1000)
        self.assertAlmostEqual(y[-4], net.z(DT, 0.25) * 7.4)
        self.assertGreater(y[-4], net.z(DT, 0) * 7.4)
        power = np.linspace(0, 0.8, 321)
        total = net.filter(power)
        six = np.stack([net.filter(power * (np.arange(321) % 6 == k)) for k in range(6)])
        np.testing.assert_allclose(six.sum(axis=0), total, atol=1e-13)
        self.assertTrue(np.all(six.max(axis=0) >= total / 6 - 1e-13))
        self.assertTrue(np.all(six.max(axis=0) <= total + 1e-13))
        np.testing.assert_allclose(net.filter(power / 6), total / 6, atol=1e-13)
        self.assertGreater(float(np.ptp(six[:, 250])), 0.25)

    def test_units_sign_and_shape(self):
        for tau, w in [
            ([], []),
            ([0], [1]),
            ([0.01], [-1]),
            ([1], [0.9]),
            ([np.nan], [1]),
            ([1, 2], [1]),
            ([1], [np.inf]),
        ]:
            with self.assertRaises(ValueError):
                Foster(tau, w)
        for t, duty in [
            (0.01, 30),
            (-1e-5, 0),
            (20, 0),
            (1e-5, -0.5),
            (1e-5, np.nan),
            (np.inf, 0),
            (1e-7, 0),
        ]:
            with self.assertRaises(ValueError):
                self.net.z(t, duty)
        for p in [[], [[1]], [np.nan], [-1], [np.inf]]:
            for solver in [self.net.filter, self.net.convolve]:
                with self.assertRaises(ValueError):
                    solver(p)


class Reading(unittest.TestCase):
    def test_legend_and_occlusion(self):
        a = np.zeros((881, 1812, 3), dtype=np.uint8) + 255
        a[271:276, 128:138] = (181, 181, 181)
        self.assertIsNone(sample_curve(a, 133, 10)["y_px"])
        a[385:389, 131:136] = (181, 182, 181)
        self.assertEqual(sample_curve(a, 133, 10)["y_px"], 386.5)
        a[411, 131:136] = (181, 182, 181)
        self.assertEqual(sample_curve(a, 133, 10)["reason"], "wide")
        a[493:498, 131:133] = (97, 29, 88)
        self.assertIsNone(sample_curve(a, 133, 0)["y_px"])
        with self.assertRaises(ValueError):
            from_image(a)
        with self.assertRaises(ValueError):
            extract(b"wrong source")

    def test_no_leakage(self):
        samples = pulse_targets()
        self.assertEqual(
            [sum(s["set"] == k for s in samples) for k in ("fit", "single", "periodic")],
            [26, 25, 48],
        )
        for s in samples:
            s.update(z=1 - np.exp(-s["t_s"] / 1e-3), reason="ok")
        net = fit(samples)
        self.assertAlmostEqual(net.z(1e-3), 1 - np.exp(-1), places=6)
        for s in samples:
            if s["set"] != "fit":
                s["z"] *= 0.47
        np.testing.assert_array_equal(net.w, fit(samples).w)
        samples[1]["set"] = "fit"
        with self.assertRaises(ValueError):
            fit(samples)
        for bad in [samples, samples[1:], samples[::-1], samples + samples[:1]]:
            with self.assertRaises(ValueError):
                validate_samples(bad)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty"
            path.write_bytes(b"[]")
            with self.assertRaises(ValueError):
                read_source(path)
            with self.assertRaises(ValueError):
                load_points(path)


class Guards(unittest.TestCase):
    def test_trace(self):
        x = np.arange(40860, dtype="<i4")
        import hashlib

        signature = [x.dtype.str, x.size, hashlib.sha256(x.tobytes()).hexdigest()]
        verify_column(x, signature)
        for y in (np.roll(x, 1), x[:-1], x.astype(float)):
            with self.assertRaises(ValueError):
                verify_column(y, signature)
        for y in ([0], np.zeros((40860, 2)), x * -1.0, x * np.nan):
            with self.assertRaises(ValueError):
                check_watts(y)
        for n in [0, 31, 32, 33]:
            with self.assertRaises(ValueError):
                check_records([{"key": "same"}] * n)

    def test_no_implicit_backend(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "fake"
            with self.assertRaises(ValueError):
                executable(path)
            path.write_text("not ngspice")
            with self.assertRaises(ValueError):
                executable(path)
            with self.assertRaises(ValueError):
                check_run(0, "simulation interrupted", path)
            with self.assertRaises(ValueError):
                check_run(1, "", path)

    def test_no_spice_endpoint_fill(self):
        t = np.array([1e-12, 5e-5, 10e-5])
        y = t / 1e-5
        np.testing.assert_allclose(values_at(t, y, 2), [5, 10])
        for x in [t[::-1], t[:-1], t[1:] + 1e-9, t * np.nan, np.zeros(3)]:
            with self.assertRaises(ValueError):
                values_at(x, y[: len(x)], 2)


if __name__ == "__main__":
    unittest.main()
