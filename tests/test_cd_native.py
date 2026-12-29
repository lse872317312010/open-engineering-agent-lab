"""Fast property tests for local C/D fixtures. Full CLI sequences run separately."""

import math
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from benchmarks import cd_he as h
from benchmarks import cd_wang as w
from benchmarks import cd_xiang as x
from benchmarks.paper_replay_evidence import reviewed
from oeal.algorithm_model import compile_model

SCIPY = find_spec("scipy") is not None
if SCIPY:
    from benchmarks import cd_choi as c
    from benchmarks import cd_dq as dq
    from benchmarks import cd_gier as g
    from benchmarks import cd_sun as s
    from benchmarks import cd_zhu as z
    from benchmarks import cd_zwerger as m


def source(module):
    return reviewed(module.TEXT, getattr(module, "DOI", "10.3390/wevj14030064"), module.SHA)


class SampleEpoch(unittest.TestCase):
    def test_he_one_pair_cannot_identify_three_parameters_from_two_rows(self):
        pairs, _, _ = h.acquire(2000, 0.5, 16)
        pair = next(p for p in pairs if all(half[-1] for half in p))
        for mode in ("first_h", "single_T"):
            with self.subTest(mode=mode):
                result = h.excitation([pair], 2000, mode)
                self.assertEqual((result["rows"], result["rank"]), (2, 2))
                self.assertEqual(len(result["normalized_sv"]), 3)
                self.assertEqual(result["normalized_sv"][-1], 0.0)
                for name in ("min_normalized_gram", "min_scaled_info", "inverse_condition"):
                    self.assertEqual(result[name], 0.0)
        dual = h.excitation([pair], 2000, "dual")
        self.assertEqual((dual["rows"], dual["rank"]), (4, 3))
        self.assertGreater(dual["min_normalized_gram"], 0.0)
        with self.assertRaisesRegex(ValueError, "no accepted rows"):
            h.excitation([], 2000, "dual")

    def test_he_zero_input_standstill_is_uninformative(self):
        point = (0j, 0j, 0j, (0, 0, 0), 0, True)
        with np.errstate(all="raise"):
            for mode in ("dual", "single_T", "first_h", "frozen"):
                result = h.excitation([(point, point)], 0, mode)
                self.assertEqual(result["normalized_sv"], [0.0, 0.0, 0.0])
                self.assertEqual(result["rank"], 0)
                self.assertEqual(result["inverse_condition"], 0.0)

    def test_actual_bus_epoch_and_gate(self):
        pairs, raw, check = h.acquire(2000, 0.5, 60)
        r = np.array(raw)
        np.testing.assert_allclose(r[2::2, 19:21], r[:-2:2, 17:19], atol=1e-12)
        np.testing.assert_allclose(r[:, 3] - r[:, 0], h.H + h.ADC, atol=1e-15)
        self.assertGreater(np.max(abs(r[:, 19:21] - r[:, 22:24])), 0.1)
        self.assertLess(check["max_zoh_error_a"], 1e-7)
        self.assertAlmostEqual(h.batch(pairs, 2000)["R_ohm"], 0.64, places=6)
        self.assertEqual(h.excitation(pairs, 2000, "dual")["rank"], 3)
        self.assertEqual(h.excitation(pairs, 2000, "frozen")["rank"], 2)
        stale = h.variants(pairs, raw)["stale"]
        self.assertEqual(stale[1][0][0], pairs[0][1][0])
        self.assertEqual(stale[1][0][1], pairs[1][0][1])
        self.assertEqual(stale[1][0][3], pairs[0][1][3])
        with self.assertRaises(ValueError):
            h.batch(pairs, 0)
        with self.assertRaises(ValueError):
            h.variants(pairs, raw[1:])

    def test_dwell_integral_and_no_early_feed(self):
        from oeal.foc import average_svpwm

        a, b, duty = average_svpwm(10.0, 83.0, h.CTRL.vdc_v)
        first, second = (h.pwm_segments(duty, up) for up in (False, True))
        self.assertAlmostEqual(abs(h.effective(first, 0.0) - complex(a, b)), 0.0, places=10)
        self.assertGreater(abs(h.effective(first, -100) - h.effective(second, -100)), 1e-3)
        with self.assertRaises(ValueError):
            h.effective(first, 1.0)
        _, _, raw, edges, live, info = h.switched(12)
        self.assertEqual(info["feedback_updates"], 0)
        self.assertLess(info["oracle_max_a"], 1e-7)
        self.assertAlmostEqual(sum(r[1] for r in edges), 12 * h.T)
        for row, aux in zip(raw, live, strict=True):
            self.assertEqual(list(h.he.PRIOR), aux[2:5])
            self.assertAlmostEqual(row[1] - row[0], h.H + h.ADC)

    def test_programmed_dwell_guard(self):
        w = math.tau * h.he.P * 2000 / 60
        seg = h.pwm_segments((0.43, 0.63, 0.54), False)
        with self.assertRaises(ValueError):
            h.sign_margin([1, -1, 0], 0, w, seg[:-1])
        with self.assertRaises(ValueError):
            h.sign_margin([1, -1, math.inf], 0, w, seg)
        with self.assertRaises(ValueError):
            h.sign_margin([1, -1, 0], 0, 0, seg)
        self.assertLess(h.sign_margin([1, -1, 0], 0, w, seg), 0)
        _, _, raw, edges, live, info = h.switched(50, guarded=True)
        values = np.asarray(raw)
        self.assertEqual(len(edges), len(values) * 4)
        self.assertEqual(len(live), 100)
        use = values[:, 18].astype(bool)
        self.assertGreater(info["bounded_pairs"], 0)
        self.assertLess(info["bounded_pairs"], info["eq13_pairs"])
        self.assertEqual(info["broad_pairs"], 0)
        self.assertTrue(np.array_equal(use[::2], use[1::2]))
        self.assertEqual(int(use.sum()), info["bounded_pairs"] * 2)
        self.assertFalse(np.any(values[use, 19]))
        self.assertGreater(values[use, 24].min(), h.MARGIN_A)
        self.assertEqual(info["feedback_updates"], 0)
        # A denied start must suppress the entire pair, including forgetting.
        samples = [(4j, 80j, 4j, [2, -1, -1], 0, ok) for ok in (True, False)]
        denied = h.masked_schedule(samples, w)
        self.assertTrue(
            all(
                (p["valid"], p["renew"], p["r0lam"], p["r1lam"]) == (0, 0, 1.0, 1.0) for p in denied
            )
        )
        samples[1] = (*samples[1][:-1], True)
        allowed = h.masked_schedule(samples, w)
        self.assertEqual([p["valid"] for p in allowed], [1, 1])
        self.assertEqual([p["r0lam"] for p in allowed], [h.he.LAMBDA, 1.0])

    def test_vfs_crossing_and_average(self):
        src = source(w)
        model = compile_model(w.spec(src), src)
        result = {}
        for mode in ("standard", "complement", "guarded", "band_on"):
            result[mode] = w.simulate(model, 8000, mode, True, ticks=60)[-1]
        self.assertEqual(result["standard"]["per_leg"]["not_two_per_leg"], 0)
        self.assertGreater(result["guarded"]["per_leg"]["not_two_per_leg"], 0)
        self.assertEqual(result["guarded"]["edge_hist"], {"6": 30})
        self.assertIn("8", result["complement"]["edge_hist"])
        self.assertLess(result["complement"]["mean_error_v"], 1e-9)
        self.assertEqual(result["band_on"]["status"], "norm_stop")
        self.assertGreater(result["band_on"]["mean_error_v"], 10.0)
        with self.assertRaises(ValueError):
            w.simulate(model, 8000, "guarded", True, ticks=3)
        with self.assertRaises(ValueError):
            w.edge_diagnostics([[0.0, 1.0, 0, 1, 0, 1]], 2)

    def test_network_calibration_and_voltage(self):
        weights, rows, info = x.train()
        self.assertLess(info["holdout_max_v"], 0.05)
        src = source(x)
        net = compile_model(x.approximation(src, weights), src)
        for row in rows:
            actual = net.step(dict(current=float(row[2]), sign=-1))["outputs"]
            self.assertAlmostEqual(actual["out"], row[5], places=13)
            self.assertAlmostEqual(
                actual["deltat"], -x.T * (row[5] - x.predict(weights, 0.0)) / 360.0
            )
        a = np.array(rows[20:])[:, 2]
        truth = 0.44 * np.tanh(a / 0.1)
        self.assertLess(max(abs(x.recover(weights, a) - truth)), 0.03)
        np.testing.assert_allclose(x.recover(weights, -a), -x.recover(weights, a))
        with self.assertRaises(ValueError):
            x.adc(9 + 0j, True)
        with self.assertRaises(ValueError):
            x.identify(np.ones(100), np.zeros(100))

    def test_quantized_observer_two_holds(self):
        weights, _, _ = x.train()
        y, info = x.drive(
            weights, True, True, ticks=50, phase_law=True, delay=True, quantize=True, align=True
        )
        np.testing.assert_allclose(y[:, 26] - y[:, 0], 20e-6, atol=1e-15)
        np.testing.assert_allclose(y[:, 13:15], 0.2 * y[:, 29:31] + 0.8 * y[:, 31:33], atol=1e-10)
        self.assertLess(info["native_error_a"], 1e-6)
        self.assertFalse(info["encoder"])
        self.assertNotEqual(info["peak_phase_error_rad"], 0)


@unittest.skipUnless(SCIPY, "optional SciPy reference")
class NativePhysical(unittest.TestCase):
    def test_gier_corners_one_sided_and_paths(self):
        maps = g.grids("cubic")
        points, cells = g.queries()
        self.assertEqual(len(points), 3136 + 228 + 220)
        ref = g.interpolator(maps)
        with TemporaryDirectory() as tmp:
            metrics = g.differential(Path(tmp), "cubic", maps, ref)
        self.assertGreater(metrics["knot_side_jump_h"], 1e-7)
        self.assertLess(metrics["boundary"]["fd_max_h"], 1e-12)
        knots = points[-220:].reshape(110, 2, 2)
        np.testing.assert_allclose(knots[:, 0], knots[:, 1])
        _, result = g.chain(maps, ref, g.LOOP)
        self.assertLess(result["jacobian_error_wb"], 1e-12)
        self.assertGreater(result["L_error_wb"], 1e-7)
        self.assertLess(g.published()["rounding_interval_html_h"][1], 0.0)
        with self.assertRaises(ValueError):
            g.jac(maps, points, cells + 1)
        with self.assertRaises(ValueError):
            g.chain(maps, ref, [[0, 0], [281, 0]])

    def test_supplement_integrity_precedes_output(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "missing"
            fake = Path(tmp) / "fake"
            fake.write_bytes(b"neither archive")
            for args in ((fake, None), (None, fake)):
                with self.assertRaises(ValueError):
                    g.run(dest, *args)
                self.assertFalse(dest.exists())
            maps = g.grids("linear")
            fake_row = dict(id=-65.5, iq=106.1, dflux=0.1, qflux=0.2)
            seen = g.measured(Path(tmp), maps, [(4, 13, fake_row)])
            self.assertEqual(seen["count"], 1)
            self.assertEqual(seen["offgrid"], 1)

    def test_choi_sign_and_port(self):
        with self.assertRaises(ValueError):
            c.simulate(30, 1)
        self.assertGreater(c.initial_witness()["-1"]["err_slope_a_s"], 0.0)
        for sign in (-1, 0, 1):
            seq, trace, r = c.simulate(60, sign, ticks=35)
            src = source(c)
            model = compile_model(c.spec(src, sign, False), src)
            state = model.initial_state
            for point, row in zip(seq, trace, strict=True):
                response = model.step(point, state)
                state = response["state"]
                self.assertAlmostEqual(response["outputs"]["uq"], row[10], places=9)
            self.assertEqual(r["status"] == "norm_stop", sign < 0)
            self.assertLess(r["max_plant_error_a"], 1e-7)
        _, delayed, _ = c.simulate(60, 1, delay=1, ticks=20)
        np.testing.assert_allclose(delayed[1:, 14:16], delayed[:-1, 9:11])
        np.testing.assert_allclose(delayed[:, 11:13], delayed[:, 16:18])

    def test_zwerger_polynomial_order_and_filter_guard(self):
        for number in (4, 5):
            self.assertLess(m.curve(number)[1]["worst_excess_px"], 0)
            self.assertGreater(m.curve(number, True)[1]["worst_excess_px"], 10)
        src = source(m)
        test = m.simulate(src, "body", ticks=30)[-1]
        self.assertEqual(test["status"], "estimate_stop")
        for mode in ("body", "listing", "cross"):
            out = m.simulate(src, mode, speed=150.0, tuned=True, ticks=130, family="full")[-1]
            self.assertEqual(out["status"], "complete")
            self.assertLess(out["complex_step_J"], 1e-5)
            self.assertLess(out["independent_relative_P"], 1e-5)
        with self.assertRaises(ValueError):
            m.mtpa(10.0, 0.0003, 0.0002)

    def test_zhu_voltage_alias_and_two_rings(self):
        def fit(amps, port, n):
            a, y, _ = z.training(amps, port, n)
            return z.qr_fit(a, y)

        wrong = fit([5], True, 4)
        self.assertAlmostEqual(wrong["estimate"][0], 0.28)
        self.assertAlmostEqual(fit([5], False, 4)["estimate"][0], 0.2)
        self.assertIsNone(fit([5], True, 5)["estimate"])
        np.testing.assert_allclose(
            fit([2, 5], True, 5)["estimate"], [0.2, 0.0005, 0.0007, 0.014, 0.4]
        )
        hold = z.holdout(wrong["estimate"], "requested", 10)[1]
        self.assertAlmostEqual(hold["max_current_error_a"], 0.590421816, places=7)
        pi = z.monitor(wrong["estimate"], "requested", 10)[1]
        self.assertLess(pi["terminal_error_a"], 1e-6)
        self.assertAlmostEqual(pi["terminal_integral_v"][1], -0.4, places=6)

    def test_unattributed_voltage_port(self):
        trace, r = s.fixture(True, True)
        self.assertLess(r["max_alias_a"], 1e-6)
        self.assertGreater(r["peak_terminal_alias_gap_v"], 0.1)
        self.assertGreater(r["sixth_v"], 0.01)
        self.assertEqual(len(trace), 2000)
        with self.assertRaises(ValueError):
            dq.advance(s.MOTOR, math.pi, np.zeros(2), np.zeros(2), 0.0)
