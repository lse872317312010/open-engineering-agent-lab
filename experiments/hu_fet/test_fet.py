"""Pre-registered analytic limits and vetoes for a standalone device, not a bridge."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from acquisition import dialect, library_bytes, probe_check
from fixture import cases, netlist
from measure import analyze_cycle, crossings, energy, kcl, validate_grid


class Inputs(unittest.TestCase):
    def test_pin(self):
        with self.assertRaises(ValueError):
            library_bytes(b"not a permitted library")
        with self.assertRaises(ValueError):
            dialect(b".model MadeUp nmos level=7", "bsim")
        with TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                library_bytes(Path(folder).as_posix().encode())

    def test_refuse_ignored_parameter_or_kernel_drift(self):
        for text in (
            "unrecognized parameter (x) - ignored",
            "Warning: BSIM3 version not matched",
            "Warning: model card unsupported",
            "trying to use default",
            "ERROR: unknown device",
            "Timestep too small",
            "failed",
            "BSIM4",
            "",
        ):
            self.assertFalse(probe_check(0, text, True)["accepted"])
        self.assertFalse(probe_check(1, "bsim3v32 version 3.2", True)["accepted"])
        self.assertFalse(probe_check(0, "bsim3v32 version 3.2", False)["accepted"])

    def test_full_factorial(self):
        cells = cases()
        self.assertEqual(len(cells), 48)
        self.assertEqual(len({c["key"] for c in cells}), 48)
        self.assertEqual(sum(c["anchor"] for c in cells), 1)
        for c in cells:
            self.assertAlmostEqual(c["load_ohm"] * c["target_a"], c["supply_v"])
            for ps in [50, 12.5]:
                s = netlist(c, ps).lower()
                self.assertEqual(s.count("xuut "), 1)
                self.assertEqual(s.count(".include"), 1)
                self.assertNotIn("solver", s)
            with self.assertRaises(ValueError):
                netlist(c, 1000)
            with self.assertRaises(ValueError):
                netlist(dict(c, gate_ohm=-2), 50)


class Numerics(unittest.TestCase):
    def test_signed_ns_to_nj(self):
        t = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        self.assertEqual(energy(t, t * 2 + 1, 0.25, 3.25), 13.5)
        self.assertEqual(energy(t, -np.ones_like(t), 0, 2), -2)
        for a, b in [(-1, 4), (1, 5), (3, 2), (1, 1)]:
            with self.assertRaises(ValueError):
                energy(t, t, a, b)

    def test_interpolation_and_recrossing(self):
        t = np.arange(7, dtype=float)
        v = np.array([0.0, 0.0, 1.0, 0.4, 0.9, 1.0, 0.0])
        np.testing.assert_allclose(crossings(t, v, 0.5, 1, 0, 6), [1.5, 3.2])
        np.testing.assert_allclose(crossings(t, v, 0.5, -1, 0, 6), [2 + 5 / 6, 5.5])
        self.assertEqual(crossings(t, v, 2, 1, 0, 6), [])
        self.assertEqual(crossings(t, v, 1, 1, 3, 5), [5.0])

    def test_grid(self):
        t = np.linspace(0, 400, 8001)
        validate_grid(t, 50)
        for x in (np.roll(t, 1), t[::-1], t + 1e-3, t[:-2], t[1:], t * 0.0, t[::2], t * np.nan):
            with self.assertRaises(ValueError):
                validate_grid(x, 50)

    def test_pin_signs(self):
        vd, vg = np.array([7.0, 3.0]), np.array([1.0, 2.0])
        command = np.array([0.0, 4.5])
        i = (10 - vd) / 5
        g = (command - vg) / 2
        c = dict(supply_v=10, load_ohm=5, gate_ohm=2)
        q = dict(drain_v=vd, gate_v=vg, command_v=command, drain_a=i, gate_a=g)
        self.assertLess(kcl(c, q), 1e-12)
        self.assertGreater(kcl(c, dict(q, gate_a=-g)), 0.1)
        self.assertGreater(kcl(c, dict(q, drain_a=-i)), 0.1)

    def test_synthetic_timings(self):
        c = dict(supply_v=10.0, load_ohm=5.0, gate_ohm=2.0, gate_v=4.5)
        t = np.linspace(0.0, 200.0, 4001)

        def pulse(start, slew, top):
            return np.interp(
                t, [start, start + slew, start + 100, start + 100 + slew], [0, top, top, 0]
            )

        vg = pulse(25, 2, 4.5)
        vd = 10 - pulse(30, 4, 9.8)
        command = pulse(25, 1, 4.5)
        q = dict(
            time_ns=t,
            drain_v=vd,
            gate_v=vg,
            command_v=command,
            gate_a=(command - vg) / 2,
            drain_a=(10 - vd) / 5,
        )
        scores = analyze_cycle(c, q, 0)
        self.assertAlmostEqual(scores["td_on_ns"], 5.2)
        self.assertAlmostEqual(scores["td_off_ns"], 5.2)
        self.assertAlmostEqual(scores["rise_ns"], 3.2)
        self.assertAlmostEqual(scores["fall_ns"], 3.2)
        self.assertAlmostEqual(scores["command_td_on_ns"], 5.3)
        self.assertAlmostEqual(scores["command_td_off_ns"], 5.3)
        self.assertLess(abs(scores["residual_nj"]), 1e-12)
        with self.assertRaises(ValueError):
            analyze_cycle(c, dict(q, drain_v=np.ones_like(vd)), 0)


if __name__ == "__main__":
    unittest.main()
