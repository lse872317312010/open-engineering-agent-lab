"""Small matched-condition properties. Full finite CLI trials are separately archived."""

import math
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd3_he as h
from benchmarks import cd3_wang as w
from benchmarks.paper_replay_evidence import reviewed

SCIPY = find_spec("scipy") is not None
if SCIPY:
    from benchmarks import cd3_choi as c
    from benchmarks import cd3_gier as g
    from benchmarks import cd3_zhu as z
    from benchmarks import cd3_zwerger as m


class Matched(unittest.TestCase):
    def test_clock_noise_and_pulse(self):
        for b in (w.B, h.B):
            r, q, n, cap, pulse = a.challenge(b, "stress")
            clean = a.challenge(b, "clean")
            self.assertEqual(len(n), a.N + 1)
            self.assertLessEqual(np.max(abs(n)), b.ref_a * 0.002)
            self.assertTrue(np.all(clean[2] == 0))
            np.testing.assert_array_equal(a.challenge(b, "noise")[2], n)
            np.testing.assert_array_equal(r, clean[0])
            np.testing.assert_array_equal(q, clean[1])
            self.assertEqual(np.count_nonzero(cap < clean[3]), 16)
            self.assertEqual(np.count_nonzero(np.linalg.norm(pulse, axis=1)), 16)
            self.assertEqual(sum(np.linalg.norm(r, axis=1) > b.ref_a), 64)
            self.assertLessEqual(max(np.linalg.norm(q, axis=1)), b.ref_a + 1e-12)
            np.testing.assert_array_equal(cap[::2], cap[1::2])
            np.testing.assert_array_equal(pulse[::2], pulse[1::2])
        for delta in (dict(period_s=math.nan), dict(ref_a=20), dict(axis_d=1.1)):
            with self.assertRaises(ValueError):
                replace(h.B, **delta)
        with self.assertRaises(ValueError):
            a.challenge(h.B, "training")

    def test_censor_and_refuse_overwrite(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            zeros = np.zeros(2)
            row = a.trial(
                0,
                h.B,
                a.challenge(h.B, "stress"),
                h.M.MOTOR,
                10.0,
                zeros,
                zeros,
                zeros,
                zeros,
                zeros,
                [0, 8],
                [0, 8],
                True,
            )
            res = a.score(root, {}, "trip", h.B, "stress", [row], "norm_stop")
            self.assertNotIn("rms_a", res)
            with self.assertRaises(FileExistsError):
                a.score(root, {}, "trip", h.B, "stress", [row], "norm_stop")
            with self.assertRaises(ValueError):
                a.score(root, {}, "bad", h.B, "stress", [row], "complete")
            row[17] = 1000.0
            with self.assertRaises(ValueError):
                a.score(root, {}, "bad", h.B, "stress", [row], "norm_stop")

    def test_adc_continuity_and_guard(self):
        pairs, cmd, rows, edges, meta = h.capture(True, 48)
        self.assertLess(meta["max_flow_error_a"], 1e-8)
        self.assertGreater(meta["guard"]["pairs"], 0)
        self.assertEqual(meta["guard"]["signed_endpoint_violations"], 0)
        x = np.array(rows)
        np.testing.assert_array_equal(x[:-1, 13:15], x[1:, 9:11])
        np.testing.assert_allclose(x[:, 1] - x[:, 0], h.h.H + h.h.ADC, atol=1e-16)
        np.testing.assert_array_equal(x[2::2, 26:28], x[:-2:2, 28:30])
        np.testing.assert_allclose(np.linalg.norm(x[:, 24:26], axis=1), 1.0)
        np.testing.assert_allclose(
            x[:, 20:22] - x[:, 22:24],
            [
                [p[1].real - q[1].real, p[1].imag - q[1].imag]
                for k in range(48)
                for p, q in zip(pairs[k], cmd[k], strict=True)
            ],
        )
        self.assertAlmostEqual(sum(e[1] for e in edges), 48 * h.h.T)
        with self.assertRaises(ValueError):
            h.capture(True, 0)

    def test_negative_flux_is_never_abs(self):
        for r, flux in ((0.64, -0.142), (0.44, 0.142), (0.5, 0.142)):
            with self.assertRaises(ValueError):
                h.parameters(dict(status="blind_batch", R_ohm=r, L_H=0.0055, psi_Wb=flux))

    def test_leg_guard_changes_and_width(self):
        t = w.v.T
        off = (0, 0, 0)
        left = [(t / 4, off), (t / 4, (0, 1, 0)), (t / 4, off), (t / 4, (1, 0, 0))]
        right = [(t / 4, (1, 0, 0)), (t / 4, off), (t / 4, (0, 0, 1)), (t / 4, off)]
        self.assertTrue(w.plan([left, right]))
        self.assertFalse(w.plan([left, list(reversed(left))]))
        self.assertFalse(w.plan([left, right[:2] + [(0.5e-6, (0, 0, 1)), (t / 2 - 0.5e-6, off)]]))
        with self.assertRaises(ValueError):
            w.plan([left])
        with self.assertRaises(ValueError):
            w.plan([left, [(t, (1, 2, 3))]])

    def test_conventional_headroom_over_angle(self):
        from oeal.foc import average_svpwm

        radius = w.B.bus_v / math.sqrt(3) * (1 - (w.WIDTH + 1e-10) / w.v.T)
        for theta in np.linspace(0, math.tau, 721):
            _, _, duties = average_svpwm(
                radius * math.cos(theta), radius * math.sin(theta), w.B.bus_v
            )
            self.assertGreater(min(min(duties), 1 - max(duties)) * w.v.T, 0.5 * w.WIDTH)


@unittest.skipUnless(SCIPY, "SciPy independent flow")
class Independent(unittest.TestCase):
    def test_zhu_voltage_box_sharpness_and_rank(self):
        for label, status in (
            ("near", "reject_resolution"),
            ("spread", "conditional"),
            ("singular", "reject_rank"),
            ("terminal", "conditional"),
            ("alias", "reject_wrong_port"),
        ):
            x, y, _ = z.design(label)
            res = z.reliability(x, label != "alias")
            self.assertEqual(res["status"], status)
            if res["r_bound_ohm"] is not None:
                shift = np.linalg.lstsq(x, res["maximizer_v"], rcond=None)[0]
                self.assertAlmostEqual(z.z.SCALE[0] * shift[0], res["r_bound_ohm"])
            if label == "near":
                qr = z.z.qr_fit(x, y)
                self.assertAlmostEqual(qr["estimate"][0], 0.12)
                self.assertLess(qr["training_max_v"], 1e-9)
                self.assertGreater(
                    max(r[-2] for r in z.validate(qr["estimate"], qr["estimate"], True)), 0.3
                )
        self.assertFalse(set(z.TEST) & set(z.z.DIRECTIONS))

    def test_gier_static_odd_vs_even_cli(self):
        src = reviewed(g.gi.SOURCE, g.gi.DOI, g.SHA)
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            root = Path(folder)
            even = g.static_cases(root, src, "even")
            odd = g.static_cases(root, src, "odd")
            self.assertLess(even["paired_max_nm"], 1e-10)
            self.assertGreater(odd["paired_max_nm"], 1.0)
            self.assertFalse(set(g.TRAIN) & set(g.TEST))
            np.testing.assert_allclose(even["fit"], g.PARAMS, atol=1e-14)
            with self.assertRaises(FileExistsError):
                g.static_cases(root, src, "even")

    def test_choi_sign_is_censored_at_trip(self):
        src = reviewed(c.c.TEXT, c.c.DOI, c.c.SHA)
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            out, record = c.drive(Path(folder), "small", src, {}, "printed", 1450, "noise")
            self.assertEqual(out["status"], "norm_stop")
            self.assertNotIn("rms_a", out)
            self.assertLess(max(record["max_error_u_z_W"]), 1e-7)
            self.assertLess(out["ticks"], a.N)

    def test_marker_fit_has_no_held_data(self):
        from unittest.mock import patch

        for f in (4, 5, 7):
            x, y, _ = m.markers(f)
            full, info = m.calibrate(f, False)
            restricted, _ = m.calibrate(f, True)
            self.assertEqual(restricted[2], 0.0)
            self.assertLess(info["qr_vs_svd_h"], 1e-12)
            np.testing.assert_array_equal(info["x_a"], x[list(m.TEST)])
            original = m.m.PLOTS[f]
            values = original[4].copy()
            values[m.TEST[0]] += 4
            with patch.dict(m.m.PLOTS, {f: (*original[:4], values, original[-1])}):
                same, mutated = m.calibrate(f, False)
                np.testing.assert_array_equal(full, same)
                self.assertNotEqual(mutated["marker_h"][0], y[m.TEST[0]])
        with self.assertRaises(ValueError):
            m.inductance(-1e-7)
        with self.assertRaises(ValueError):
            m.calibrate(7, False, (1, 1))

    def test_joint_activation_does_not_hide_bad_estimates(self):
        src = reviewed(m.m.TEXT, m.m.DOI, m.m.SHA)
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            early, r = m.drive(Path(folder), "small", {}, src, "joint_source", 575.0, "noise")
            self.assertIn("estimate_stop", early["violations"])
            self.assertLess(early["ticks"], 60)
            self.assertEqual(len(r), 2)
            self.assertNotIn("rms_used_h", early)
