"""Local source and passivity checks for the fixed-speed LC port."""

import math
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from importlib.util import find_spec
from io import StringIO
from pathlib import Path

import numpy as np

from benchmarks import li_lc_adrc as m
from benchmarks import li_lc_native as native
from benchmarks.paper_replay_evidence import replay
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.models.lc_spmsm import LCPlant, LCState

P = LCPlant(MotorParameters(1.0, 0.0065, 0.0065, 0.086, 4, 0.005), 0.0022, 0.5, 11e-6)
T = 1e-4
SCIPY = find_spec("scipy") is not None


class Circuit(unittest.TestCase):
    def test_separate_ports_and_dc(self):
        z = LCState()
        np.testing.assert_allclose(P.rates(z, (0, 12))[:6], [0, 12 / 0.0022, 0, 0, 0, 0])
        x = LCState(PMSMState(1, -2), 1, -2, 1, -2)
        np.testing.assert_allclose(P.rates(x, (1.5, -3))[:6], 0, atol=1e-11)
        self.assertLess(abs(P.advance(x, (1.5, -3), T).balance_j), 1e-14)
        # Constant input from rest reaches the inductor first. The leading coefficient
        # of the motor current is b0*u/6, not u/Ls.
        v, dt = 3.0, 1e-8
        b = 1 / (0.0022 * 0.0065 * 11e-6)
        out = P.advance(z, (0, v), dt, substeps=3).end
        self.assertAlmostEqual(out.machine.iq_a / (v * b * dt**3 / 6), 1, places=5)
        self.assertGreater(out.iiq_a, out.machine.iq_a)

    def test_power_both_speed_signs(self):
        rng = np.random.default_rng(2894)
        storage = 1.5 * np.repeat([0.0022, 11e-6, 0.0065], 2)
        for speed in (-160, 0, 160):
            for _ in range(40):
                d, q, a, b, c, f, u, v = rng.uniform(-6, 6, 8)
                x = LCState(PMSMState(d, q, speed), a, b, c, f)
                dx = P.rates(x, (u, v))
                p = 1.5 * (
                    u * a + v * b - 0.5 * (a * a + b * b) - d * d - q * q - 4 * speed * 0.086 * q
                )
                self.assertLess(abs((storage * x.electrical()) @ dx[:6] - p), 1e-11)
                self.assertAlmostEqual(dx[6] - dx[7] - dx[8], p, places=11)
                machine = state_derivative(x.machine, PMSMInput(c, f), P.motor)
                np.testing.assert_allclose(dx[4:6], [machine.id_a, machine.iq_a], rtol=1e-15)
                if speed == 0:
                    step = P.advance(x, (0, 0), T)
                    self.assertLess(P.energy(step.end), P.energy(x))
                    self.assertLess(abs(step.balance_j), 2e-9)

    def test_equilibrium_and_coordinate_choice(self):
        for speed in (-130, 130):
            w = speed * 4
            flux = w * 0.086
            current = -w * 11e-6 * flux
            v = (0.5 * current, flux + w * 0.0022 * current)
            x = LCState(PMSMState(0, 0, speed, 2.0), current, 0, 0, flux)
            a = P.advance(x, v, T).end
            b = P.advance(x, v, T, stationary=True).end
            np.testing.assert_allclose(x.electrical(), a.electrical(), atol=1e-13)
            self.assertAlmostEqual(a.machine.mechanical_angle_rad, 2 + speed * T)
            self.assertGreater(np.linalg.norm(a.electrical() - b.electrical()), 0.05)

    @unittest.skipUnless(SCIPY, "optional independent stationary matrix reference")
    def test_stationary_reference_and_distinct_current_ports(self):
        from scipy.linalg import expm

        lf, rf, cf, ls, rs, psi = 0.0022, 0.5, 11e-6, 0.0065, 1.0, 0.086
        nodes, weights = np.polynomial.legendre.leggauss(20)
        for rpm in (-1500, -750, 0, 750, 1500):
            wm = rpm * 2 * math.pi / 60
            w = 4 * wm
            for iq in (-5, 0, 5):
                b = complex(0, iq)
                v = rs * b + 1j * w * ls * b + 1j * w * psi
                a = b + 1j * w * cf * v
                u = v + rf * a + 1j * w * lf * a
                for theta in (0.0, 0.73, 2.1):
                    state = LCState(PMSMState(0, iq, wm, theta / 4), a.real, a.imag, v.real, v.imag)
                    np.testing.assert_allclose(P.rates(state, (u.real, u.imag))[:6], 0, atol=1e-9)
                    issued = u + 10 - 4j
                    rot = np.exp(1j * theta)
                    u0 = issued * rot
                    # Independent stationary-axis reference: [inverter current, capacitor
                    # voltage, motor current, rotating back-EMF, constant affine input].
                    matrix = np.zeros((5, 5), complex)
                    matrix[:3, :3] = (
                        np.array([[-rf, -1, 0], [1, 0, -1], [0, 1, -rs]])
                        / np.array([lf, cf, ls])[:, None]
                    )
                    matrix[0, 4] = u0 / lf
                    matrix[2, 3] = -1 / ls
                    matrix[3, 3] = 1j * w
                    initial = np.array([a * rot, v * rot, b * rot, 1j * w * psi * rot, 1.0])
                    expected = (expm(matrix * T) @ initial)[:3] * np.exp(-1j * (theta + w * T))
                    result = P.advance(
                        state, (issued.real, issued.imag), T, substeps=128, stationary=True
                    )
                    np.testing.assert_allclose(
                        result.end.electrical().view(complex), expected, atol=1e-8, rtol=0
                    )
                    integrated = 0.0
                    for node, weight in zip(nodes, weights, strict=True):
                        ai, _, bi, ei, _ = expm(matrix * T * (node + 1) / 2) @ initial
                        integrated += (
                            weight
                            * 1.5
                            * (
                                np.real(u0 * np.conj(ai))
                                - rf * abs(ai) ** 2
                                - rs * abs(bi) ** 2
                                - np.real(ei * np.conj(bi))
                            )
                        )
                    self.assertLess(
                        abs(P.energy(result.end) - P.energy(state) - integrated * T / 2), 1e-9
                    )
                    if rpm == 1500 and iq == 0 and theta == 0:
                        self.assertAlmostEqual(state.iid_a, -0.3734658305372213, places=11)
                        self.assertEqual(state.machine.id_a, 0.0)
                        wrong = P.advance(
                            state, (issued.real, issued.imag), T, substeps=128, stationary=False
                        )
                        delta = abs(
                            wrong.end.electrical().view(complex)
                            - result.end.electrical().view(complex)
                        )
                        self.assertGreater(delta[0], 0.069)
                        self.assertLess(delta[2], 0.001)

    def test_refusal(self):
        for args in (
            dict(lf_h=0),
            dict(cf_f=-1),
            dict(rf_ohm=math.inf),
            dict(motor=replace(P.motor, q_inductance_h=0.006)),
        ):
            with self.assertRaises(ValueError):
                replace(P, **args)
        x = LCState()
        for u, dt, n in [
            ((0, 0), -T, 8),
            ((0, math.nan), T, 8),
            ((1,), T, 8),
            ((0, 0), T, True),
            ((0, 0), T, 0),
            ((0, 0), 0.01, 2),
        ]:
            with self.assertRaises(ValueError):
                P.advance(x, u, dt, substeps=n)
        with self.assertRaises(ValueError):
            LCState(PMSMState(iq_a=math.inf))


class Source(unittest.TestCase):
    def test_transfer_and_missing_resistance_product(self):
        a0, a1, a2, b = m.coefficients(P)
        full = m.coefficients(P, True)[1]
        self.assertAlmostEqual(full - a1, 0.5 / (0.0065 * 0.0022), places=7)
        for s in (0, 17j, 1j * 7430, 100 + 3900j):
            zs, zf = 1 + 0.0065 * s, 0.5 + 0.0022 * s
            impedance = zs + zf + zs * zf * 11e-6 * s
            self.assertLess(abs(impedance - (s**3 + a2 * s**2 + full * s + a0) / b), 1e-10)
            omitted = impedance - (s**3 + a2 * s**2 + a1 * s + a0) / b
            self.assertLess(abs(omitted - 11e-6 * 0.5 * s), 1e-10)
        self.assertGreater(abs((full - a1) * 7430 / b), 0.04)

    def test_observer_program_and_units(self):
        src = m.source()
        d = m.design("ec", m.TABLE2["ec"])
        s = m.controller_spec(src, "euler", d, [0.0, 0.0])
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            p = Path(tmp) / "generated"
            seq = [{key: float(key == "refq") for key in s["inputs"]}] * 5
            receipt, cols, rows = replay(p, m.PAPER_FILE, src, s, seq)
            self.assertEqual(receipt["scientific_acceptance"], "not_evaluated")
            q = cols.index("output.ucq")
            self.assertEqual(rows[0][q], 0)
            self.assertGreater(rows[1][q], 0)
            with self.assertRaises(FileExistsError):
                replay(p, m.PAPER_FILE, src, s, seq)
        s["inputs"]["upq"] = "A"
        with self.assertRaises(ValueError):
            compile_model(s, src)
        s = m.physical_spec(src)
        s["equations"][2]["anchor"]["end"] -= 1
        with self.assertRaises(ValueError):
            compile_model(s, src)

    def test_strict_five_percent_and_eq35(self):
        a = np.zeros((35, len(native.COLUMNS.split())))
        a[:, 27] = 5.0
        a[2, 27] = 5.25
        result = native.scores(a, "complete", 5.0)
        self.assertEqual(result["settling_s"], 4 * T)
        self.assertAlmostEqual(result["eq35_sqrt_as"], math.sqrt(3 * T * 0.25))
        a[-1, 27] = 4.75
        self.assertIsNone(native.scores(a, "complete", 5.0)["settling_s"])
        self.assertNotIn("settling_s", native.scores(a[:8], "stop_command", 5.0))

    def test_ports_on_rotating_machine(self):
        src = m.source()
        probe = compile_model(m.physical_spec(src), src)
        for rpm in (-750, 0, 1500):
            w, x, bias = native.initial(rpm)
            x = replace(x, machine=replace(x.machine, id_a=-1.0, iq_a=3.0))
            values = (*x.electrical(), *bias, w)
            rec = dict(
                zip("iid iiq ufd ufq id iq ud uq w".split(), map(float, values), strict=True)
            )
            out = probe.step(rec)["outputs"]
            keys = "diid diiq dufd dufq did diq".split()
            np.testing.assert_allclose([out[k] for k in keys], P.rates(x, bias)[:6], atol=1e-10)
            self.assertLess(out["printed"], out["full"])

    def test_invalid_controller(self):
        for hz in [(500, 0, 600), (500, 600, float("nan")), (500, 1000, 5000)]:
            with self.assertRaises(ValueError):
                m.design("ec", hz)
        with self.assertRaises(ValueError):
            m.design("ee", m.TABLE2["ec"])
        with self.assertRaises(ValueError):
            native.assumed(native.Trial(mismatch="bad"))


@unittest.skipUnless(SCIPY, "independent exact ZOH needs SciPy")
class Discrete(unittest.TestCase):
    def test_fourth_order_refinement(self):
        for speed in (-120.0, 0.0, 130.0):
            for fixed in (False, True):
                x = LCState(PMSMState(0.3, -0.4, speed), -1.0, 2.0, 10.0, -3.0)
                a = native.flow(4 * speed, fixed)
                z = a @ np.r_[x.electrical().view(complex), 45.0 - 28j, 1]
                errors = []
                for n in (4, 8, 16, 32):
                    y = P.advance(x, (45.0, -28.0), T, substeps=n, stationary=fixed)
                    residual = y.end.electrical() - z.view(float)
                    weights = np.repeat([0.0022, 11e-6, 0.0065], 2)
                    errors.append(math.sqrt(0.75 * np.dot(weights, residual**2)))
                self.assertTrue(
                    all(15.5 < x / y < 16.5 for x, y in zip(errors[:-1], errors[1:], strict=True))
                )
                self.assertLess(max(abs(residual[[0, 1, 4, 5]])), 1e-6)
                self.assertLess(max(abs(residual[2:4])), 1e-6)

    def test_eso_shift_and_one_beat_command(self):
        src = m.source()
        for method, hz in m.TABLE2.items():
            d = m.design(method, hz)
            h = d.gain if d.predictive else d.phi @ d.gain
            prior_matrix = d.phi - np.outer(h, np.eye(4)[0])
            np.testing.assert_allclose(np.poly(prior_matrix), np.poly([d.pole] * 4), atol=1e-12)
            control = compile_model(m.controller_spec(src, "tick", d, (0.0, 0.0)), src)
            rec = dict(outd=0.0, outq=0.0, upd=0.0, upq=0.0, refd=0.0, refq=5.0)
            out = control.step(rec)
            self.assertEqual(out["outputs"]["ucd"], 0.0)
            first = out["outputs"]["ucq"]
            self.assertAlmostEqual(first, 5 * d.kx[:3] @ d.feed if d.predictive else 0.0)
            out2 = control.step(rec | {"upq": first}, out["state"])
            for i, value in enumerate(d.gamma * first):
                self.assertAlmostEqual(out2["state"][f"xq{i}"], value, places=12)
            # Replacing the held voltage in Eq24 adds exactly the corresponding Gamma column.
            late = control.step(rec | {"upq": first + 3.0}, out["state"])
            diff = np.array([late["state"][f"xq{i}"] - out2["state"][f"xq{i}"] for i in range(4)])
            np.testing.assert_allclose(diff, 3 * d.gamma, rtol=0, atol=1e-12)
            self.assertGreater(np.linalg.norm(diff), 1e-3)

    def test_matched_fourth_state_and_input_step(self):
        # Eq5 fourth state is scaled y''' - b0*u, NOT the scaled lumped disturbance.
        d = m.design("zp", m.TABLE2["zp"], physical=True)
        a0, a1, a2, _ = m.coefficients(P, True)
        row = np.array([a0 * T**3, a1 * T * T, a2 * T, 1.0])
        np.testing.assert_allclose(row @ d.phi, row, atol=1e-13)
        self.assertLess(abs(row @ d.gamma), 1e-15)
        state = np.zeros(4)
        exact = np.zeros(3, complex)
        for v in (25.0, 0.0, -17.0, 35.0, 20.0):
            state = d.phi @ state + d.gamma * v
            exact = native.flow(0) @ np.r_[exact, v, 1]
            self.assertAlmostEqual(state[0], exact[-1].real, places=13)
            self.assertLess(abs(row @ state), 1e-14)
        self.assertGreater(abs(state[-1]), 1e-3)


if __name__ == "__main__":
    unittest.main()
