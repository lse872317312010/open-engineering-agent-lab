"""Scoped A/B R4 checks. No SciPy, browser, hardware or earlier evidence required."""

import cmath
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import ab3_hu as h
from benchmarks import ab4_dong as d
from benchmarks import ab4_fang as fang
from benchmarks import ab4_hu as hu
from benchmarks import ab4_jiang as jiang
from benchmarks import ab4_native as native
from benchmarks import ab4_verify as audit
from benchmarks import ab4_wang as wang
from benchmarks import ab_hd, ab_native, ab_verify
from benchmarks.paper_replay_evidence import digest


class HuTests(unittest.TestCase):
    def test_identification(self):
        psi = hu.flux(70.6)
        self.assertAlmostEqual(psi, 0.08853484, 8)
        self.assertAlmostEqual(abs(h.equilibrium(h.Setup(12, 1, flux=psi))), 70.6)
        with self.assertRaises(ValueError):
            hu.flux(-1)

    def test_inset_slots(self):
        s = h.Setup(12, 1, flux=hu.flux(70.6))
        _, samples, words = h.simulate(s, 4)
        audit.slots(s, samples, words)
        with self.assertRaisesRegex(ValueError, "slot count"):
            audit.slots(s, samples, words[:-1])
        for key in ("projection_half", "epoch", "issued_k", "word", "alpha_v"):
            bad = words.copy()
            bad[41] = bad[41] | {key: bad[41][key] + 1}
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.slots(s, samples, bad)

    def test_phase_ambiguity(self):
        # A uniform advance and an equal initial offset coincide at constant speed.
        w = math.tau * h.FE
        for t in (0.0, 0.001, 0.009):
            left = cmath.exp(1j * (0.3 + w * (t + 50e-6)))
            right = cmath.exp(1j * (0.3 + w * 50e-6 + w * t))
            self.assertLess(abs(left - right), 2e-15)

    def test_windows(self):
        rows = [
            dict(k=k, id=0.0, iq=1.6 if k <= 40 else 6.6, ref_d=0.0, ref_q=6.6) for k in range(61)
        ]
        self.assertEqual(hu.fit_window(rows, 1), (0, 0))
        self.assertAlmostEqual(hu.fit_window(rows, 0)[1], 5.0)
        with self.assertRaises(ValueError):
            hu.fit_window(rows[:-1], 1)
        rows[52]["k"] = 51
        with self.assertRaises(ValueError):
            hu.fit_window(rows, 1)

    def test_no_common_scale(self):
        intervals = [
            dict(q_scale_low=a, q_scale_high=b) for a, b in ((2.0, 3.0), (2.5, 3.0), (3.0, 4.0))
        ]
        self.assertTrue(hu.scale_possible(intervals))
        intervals[2]["q_scale_low"] = 3.001
        self.assertFalse(hu.scale_possible(intervals))

    def test_flux_translation(self):
        currents = []
        for ratio in hu.RATIOS:
            trial = h.Setup(14, 1, ratio=ratio, flux=hu.flux(70.6), variant="printed_ar")
            _, rows, _ = h.simulate(trial, 16)
            currents.append(rows)
        bounds = hu.window_exclusion(currents)
        self.assertGreater(bounds["q07_margin"], 0.022)
        for mag in (65.6, 75.6):
            trial = h.Setup(14, 1, ratio=0.7, flux=hu.flux(mag), variant="printed_ar")
            m, rows, _ = h.simulate(trial, 16)
            self.assertEqual(m["clips"], 0)
            self.assertLessEqual(m["peak_v"], bounds["flux_interval_peak_v"] + 1e-6)
            for a, b in zip(rows, currents[-1], strict=True):
                self.assertAlmostEqual(a["iq"], b["iq"], 7)
                self.assertAlmostEqual(a["id"], b["id"], 7)
        currents[0][0]["raw1_q"] = h.LIMIT + 1
        with self.assertRaisesRegex(ValueError, "activate clipping"):
            hu.window_exclusion(currents)
        currents[0][0]["clip"] = 1
        with self.assertRaisesRegex(ValueError, "unclipped"):
            hu.window_exclusion(currents)

    def test_signed_frequency(self):
        s = h.Setup(15, 2, flux=hu.flux(70.6), variant="eta_zero")
        _, samples, _ = h.simulate(s, 4)
        result = hu.spectrum(s, samples)
        self.assertLess(max(v["finite_dft_gap_a_v"] for v in result), 1e-7)
        samples[33]["clip"] = 1
        with self.assertRaises(ValueError):
            hu.spectrum(s, samples)


class DongTests(unittest.TestCase):
    def test_physical_words(self):
        self.assertEqual(d.word(2, 1, 0), d.word(1, 6, 50))
        self.assertNotEqual(d.word(2, 1, 1), d.word(1, 6, 50))

    def test_missed_action(self):
        case = d.Case(5, True, True)
        i = complex(-0.8167542842325274, 16.310404540125855)
        r = d.target(57, case)
        candidates, _ = d.shortlist(case, "direction", 1, i, r)
        self.assertEqual(d.primary(case, candidates, i, r)[1], 1)
        self.assertEqual(d.primary(case, d.FULL, i, r)[1], 4)
        safe, reason = d.shortlist(case, "certified", 1, i, r)
        self.assertEqual((safe, reason), (d.FULL, "rotation"))
        self.assertEqual(audit.grid(case, i, r, 4), (5, 48))
        self.assertEqual(d.choose(case, 1, i, r, "direction")[:2], (2, 42))

    def test_rotation_margin(self):
        for degrees in (-45, -15, 0, 3, 7, 15, 30, 60):
            case = d.Case(degrees, False)
            for prev in d.FULL:
                for ref in (1.2j, -1 - 0.02j, 1 + 2j, -3 + 1j, 2.5 - 2j):
                    i = 0.5 - 0.3j
                    active, _ = d.shortlist(case, "certified", prev, i, ref)
                    self.assertEqual(
                        audit.primary(case, active, i, ref), audit.primary(case, d.FULL, i, ref)
                    )

    def test_equal_q_timer(self):
        case = d.Case(0, False)
        q = ab_hd.exact(0j, ab_hd.A, ab_hd.T).imag
        for delta in (0.0, 1e-12, -1e-12):
            ref = 1j * (q + delta)
            second, us, *_ = d.choose(case, 2, 0j, ref, "full")
            self.assertEqual((second, us), (3, 25))
            self.assertEqual(audit.grid(case, 0j, ref, 2), (second, us))

    def test_coefficient_tables(self):
        for case in (d.Case(0, False), d.Case(5, False, True)):
            motor = case.motor
            r, lq = motor.stator_resistance_ohm, motor.q_inductance_h
            first, rest = d.coefficients(motor)
            for tick in range(d.TIMER + 1):
                x = -r * (tick * 1e-6) / lq
                for grid, index in [(first, tick), (rest, d.TIMER - tick)]:
                    self.assertEqual(grid[0][index], math.exp(x))
                    self.assertEqual(grid[1][index], -math.expm1(x) / r)

    def test_current_envelope(self):
        case = d.Case(-15, True, True)
        m = case.motor
        for i in (0j, 16j, 12 + 12j):
            for primary in d.FULL:
                second, us, bound, count = d.choose(case, primary, i, -14j, "box")
                self.assertGreater(count, 0)
                self.assertLessEqual(bound, case.cap + d.TOL)
                for r in (0.8, 0.93, 1.2):
                    for inductance in (0.8, 1.1, 1.2):
                        motor = d.scaled(m, r, inductance)
                        mid = ab_hd.exact(i, case.vectors[primary], us * 1e-6, motor)
                        end = ab_hd.exact(mid, case.vectors[second], (50 - us) * 1e-6, motor)
                        self.assertLessEqual(max(abs(mid), abs(end)), bound + 1e-9)
        self.assertEqual(d.choose(case, 1, 19j, 5j, "cap"), (0, 0, 19.0, 0))


class Controls(unittest.TestCase):
    def test_wang_cutoff(self):
        bandwidth, q = wang.matched()
        z = cmath.exp(1j * math.tau * wang.w.H * bandwidth)
        p = wang.w.P
        self.assertAlmostEqual(abs(q / (z * z - z + q)), 2**-0.5)
        self.assertAlmostEqual(abs((1 - p) / (1 - p / z)) ** 3, 2**-0.5)
        self.assertAlmostEqual(bandwidth, 500.0, 1)
        with self.assertRaises(ValueError):
            wang.trial(200, 1, 48, "fig8")

    def test_wang_memory_and_epoch(self):
        m, rows = wang.trial(50, 2, 75, "fig8")
        self.assertGreater(m["clips"], 0)
        self.assertLess(m["max_realization_gap_v"], 1e-8)
        audit.check_case("Wang", "f50_v75_d2_fig8", m, rows)
        rows[20]["applied_issue"] = 20
        with self.assertRaisesRegex(ValueError, "epoch"):
            audit.delayed(rows, "applied_issue")

    def test_jiang_inverse(self):
        model, ir = jiang.controller("a")
        reference = 13.3j
        v, i = jiang.inverse(model, ir, "corrected", 2 + 3j, 140j, reference)
        wrong, _ = jiang.inverse(model, ir, "printed", 2 + 3j, 140j, reference)
        self.assertAlmostEqual(wrong - v, 1j * 0.8 * jiang.j.R * (i.real - i.imag))
        emf = model.flux_linkage_wb * (jiang.TURN - 1) / jiang.j.H
        forcing = v - emf - model.stator_resistance_ohm * i
        pred = i + jiang.j.H * complex(
            forcing.real / model.d_inductance_h, forcing.imag / model.q_inductance_h
        )
        self.assertAlmostEqual(pred / jiang.TURN, reference)

    def test_jiang_fixed_point_without_scipy(self):
        j = jiang.j
        c = j.Case(j.R, j.LD, jiang.OMEGA / math.tau, j.H, 1, 1)

        def advance(x):
            return j.advance_electrical(c, j.MOTOR, x[:2], 0.0, *x[2:], 32)

        bias = advance(np.zeros(4))
        flow = np.array([*(advance(x) - bias for x in np.eye(4)), bias]).T
        for panel in jiang.PANELS:
            motor, ir = jiang.controller(panel)
            ref = 1j * jiang.PANELS[panel][2]
            for mode in ("corrected", "printed"):
                i, v = jiang.fixed_point(motor, flow, mode, ref)
                raw, _ = jiang.inverse(motor, ir, mode, i, v, ref)
                self.assertLess(abs(v - raw), 1e-8)
                self.assertLess(abs(v), jiang.LIMIT)

    def test_fang_gains(self):
        for label in fang.GAINS:
            model = fang.build(label, 2.5)
            x = dict(i_d=0.0, i_q=0.0, r_d=0.0, r_q=0.2, v_d=0.0, v_q=0.0)
            self.assertAlmostEqual(model.step(x, model.initial_state)["outputs"]["u_q"], 45.0)

    def test_lan_and_huo(self):
        r = native.review("Lan")
        self.assertEqual([k for k, v in r.items() if not v["excluded"]], ["m2_100us"])
        self.assertAlmostEqual(native.review("Huo")["SSM"]["eq5_hz"], 776.73003, 4)


class Archive(unittest.TestCase):
    def test_sources_and_doi(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            (root / "sources.json").write_text("{}", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "source"):
                native.verify(root)
        idx = [dict(name=n, doi=doi, ledger="0" * 64) for n, doi in ab_native.IDENTITIES]
        idx[2]["doi"] = "10.0/wrong"
        with self.assertRaises(ValueError):
            ab_verify.check_index(idx)

    def test_csv_rehashed(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            for text in ("1,2\n3,4,5", "1,NaN", "1,2\n", "1,2\n3,4"):
                p = root / "test.csv"
                p.write_text("a,b\n" + text + "\n", encoding="utf8")
                meta = dict(columns=["a", "b"], rows=1, sha256=digest(p))
                with self.subTest(text=text), self.assertRaises(ValueError):
                    audit.read(root, "test.csv", meta)
            with self.assertRaisesRegex(ValueError, "unsafe"):
                audit.read(root, "../test.csv", meta)
        with self.assertRaisesRegex(ValueError, "layout"):
            audit.check_layout({})
