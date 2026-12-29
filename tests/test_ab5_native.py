"""Focused regression checks for the matched A/B transfer. No SciPy required."""

import cmath
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import ab5_control as c
from benchmarks import ab5_lan as lan
from benchmarks import ab5_locked as locked
from benchmarks import ab5_native as native
from benchmarks import ab5_shaft as shaft
from benchmarks import ab5_verify as verify


class CommonConditions(unittest.TestCase):
    def test_matched_schedule_and_shift(self):
        for group in (c.SP, c.HALF, c.IP):
            s = c.Design(group[0])
            for mode in group:
                other = c.Design(mode)
                for field in ("period", "w", "motor", "limit", "slots", "max_ref"):
                    self.assertEqual(getattr(s, field), getattr(other, field))
                self.assertEqual(s.preload(), other.preload())
                for k in (34, 35, 65, 85, 119, 120, 135, 180, 185):
                    ref = shaft.schedule(s, "demand", k)
                    self.assertEqual(ref, shaft.schedule(other, "shift", k))
                    self.assertLessEqual(abs(ref[1]), s.max_ref + 1e-12)
            self.assertNotEqual(shaft.motor(s, "shift"), s.motor)
        with self.assertRaises(ValueError):
            c.Design("unknown")

    def test_flux_coordinate_roundtrip(self):
        for mode in ("dpcc", "printed"):
            s = c.Design(mode)
            x = shaft.PMSMState(0.7, -1.2, 13.0, -0.65)
            obs = shaft.Flux(s.motor, x)
            i, ab = obs.currents(obs.z)
            self.assertLess(abs(i - (0.7 - 1.2j)), 2e-13)
            self.assertLess(abs(ab - i * cmath.exp(-0.65j * s.motor.pole_pairs)), 1e-14)

    def test_command_algebra(self):
        for mode in c.SP + c.HALF + c.IP:
            s = c.Design(mode)
            issue = c.controller(s)
            held = s.preload()
            for k in range(10):
                i = complex(0.4 * k, -0.35 * k)
                words, gap = issue(i, (-1) ** k * 5j, held)
                self.assertEqual(len(words), s.slots)
                self.assertLess(gap, 1e-8, mode)
                held = c.clip(words[-1], s.limit) * cmath.exp(-1j * s.w * s.period)

    def test_fang_memory_and_radius(self):
        for mode in ("fang", "fang_post", "fang_applied"):
            s = c.Design(mode)
            issue = c.controller(s)
            raw = issue(0j, 5j, s.preload())[0][0]
            post = c.clip(raw, s.limit)
            actual = post * cmath.exp(-1j * c.W * c.T)
            issue(0.1j, 0j, actual)
            v = complex(issue.probe["prior_d_v"], issue.probe["prior_q_v"])
            self.assertEqual(v, dict(fang=raw, fang_post=post, fang_applied=actual)[mode])
        self.assertAlmostEqual(c.linear_fang("fang", c.M), 1.070059000147, 10)
        self.assertAlmostEqual(c.linear_fang("fang_scale", c.M), 0.941221607945, 10)
        self.assertGreater(c.linear_fang("fang_applied", c.M), 1.0)

    def test_yuan_backrotation(self):
        turn = cmath.exp(2j * c.W * c.T)
        plain, post = [c.controller(c.Design(m)) for m in ("yuan", "yuan_post")]
        raw = plain(0j, 5j, 0j)[0][0]
        self.assertEqual(raw, post(0j, 5j, 0j)[0][0])
        self.assertNotEqual(plain(0.2j, 5j, 0j)[0], post(0.2j, 5j, 0j)[0])
        p = post.probe
        restored = complex(
            p["stored_d_v"] + p["correction_d_v"],
            p["stored_q_v"] + p["correction_q_v"] + c.W * c.PSI,
        )
        self.assertLess(abs(turn * restored - c.clip(raw, c.Design("yuan").limit)), 1e-12)
        self.assertGreater(abs(turn * restored - raw), 1.0)

    def test_wang_coefficients(self):
        for hz in (50, 200):
            a = c.rst(c.wang.RS, c.wang.L, math.tau * hz)
            b = c.wang.coefficients(hz, 2)[3:]
            for x, y in zip(a, b, strict=True):
                np.testing.assert_allclose(x, y, atol=5e-12, rtol=0.0)

    def test_load_frame_jiang(self):
        i, ref, held = 0.8 - 1.3j, 2j, -20 + 147j
        s = c.Design("printed")
        u, v = [c.controller(c.Design(m))(i, ref, held)[0][0] for m in ("printed", "corrected")]
        _, pred = c.jiang.inverse(s.motor, c.bind("jiang"), "corrected", i, held, ref)
        gap = 1j * s.motor.stator_resistance_ohm * (pred.real - pred.imag)
        self.assertLess(abs((u - v) / c.jiang.TURN - gap), 1e-11)
        self.assertGreater(abs(u - v - gap), 0.01)

    def test_half_slots_and_wrong_epoch(self):
        with patch.object(shaft, "COUNT", 4):
            rows, words = shaft.run_one("hu", "soft", instrument=False)
            self.assertEqual(len(words), 2 * len(rows))
            with self.assertRaisesRegex(ValueError, "missing or extra"):
                verify.check_words("hu", "soft", rows, words[:-1])
            for r, s in zip(words, words[1:], strict=False):
                self.assertEqual(r["staged_alpha_v"], s["applied_alpha_v"])
                self.assertEqual(r["staged_beta_v"], s["applied_beta_v"])
            # A malformed timestamp must fail before checking reference tolerance.
            fake = {k: 0.0 for k in verify.INSTRUMENT}
            bad = [x | fake for x in words]
            bad[0]["scheduled"] = 0
            with self.assertRaisesRegex(ValueError, "scheduled"):
                verify.check_words("hu", "soft", rows, bad)

    def test_dual_is_not_repeated_voltage(self):
        turn = cmath.exp(1j * c.W * c.T / 2)
        for mode in c.HALF:
            s = c.Design(mode)
            (u, v), _ = c.controller(s)(0j, 4j, s.preload())
            self.assertEqual(abs(v - u * turn) > 1e-5, mode == "hu")

    def test_no_tail_for_trip(self):
        a, b = shaft.run_one("fang_applied", "soft", instrument=False)
        self.assertEqual(a[-1]["trip"], 1)
        self.assertGreater(a[-1]["peak_a"], shaft.TRIP)
        self.assertTrue(all(r["peak_a"] <= shaft.TRIP for r in a[:-1]))
        self.assertEqual(len(a), len(b))
        self.assertEqual(shaft.sensitivity(a, a)["status"], "incomplete")


class LockedTests(unittest.TestCase):
    def test_analog_bipolar_and_quantization(self):
        for index in (1, 2):
            for case in ("late", "early", "loss"):
                result, _ = lan.identify(index, case)
                self.assertLess(result["analog_error_h"], 1e-14)
                bound = result["adc_interval"]
                self.assertLess(bound["min_h"], result["true_h"])
                if bound["max_h"] is not None:
                    self.assertGreater(bound["max_h"], result["true_h"])
                self.assertEqual(result["peak_on_zero"], 6 if case == "early" else 0)
        self.assertIsNone(lan.identify(1, "late")[0]["adc_interval"]["max_h"])

    def test_pulse_negatives(self):
        for idx in (1, 2):
            result, _ = lan.identify(idx, "asym")
            self.assertIsNone(result["estimate_h"]["bipolar"])
        for delta in ((0.0, 0.0, 0.0), (1.0, 1.0, 0.0), (1.0, 1.0, -1.1)):
            with self.assertRaises(ValueError):
                lan.bipolar(delta, 0.2)
        with self.assertRaises(ValueError):
            lan.lan.q_guard(dict(u1=2.0, u2=3.0, i1=0.1, i2=0.1, h=lan.T))
        with self.assertRaises(ValueError):
            lan.sample(30 + 0j)

    def test_same_heldout_input(self):
        a, x = lan.transfer(1, 0.00013)
        b, y = lan.transfer(1, 0.00015)
        self.assertEqual(a["ki"], b["ki"])
        self.assertNotEqual(a["kp"], b["kp"])
        self.assertEqual([r["ref_q_a"] for r in x], [r["ref_q_a"] for r in y])
        self.assertEqual([r["staged_v"] for r in x[:-1]], [r["applied_v"] for r in x[1:]])
        self.assertLess(a["current_gap_a"], 1e-8)

    def test_midpoint_not_in_adc(self):
        nominal, rows, words = locked.half_loop("model", "pulse")
        shifted, _, _ = locked.half_loop("model", "shift")
        self.assertLess(nominal["midpoint_rms_a"], 1e-10)
        self.assertGreater(shifted["midpoint_rms_a"], 1e-4)
        self.assertEqual(len(words), 2 * len(rows))
        self.assertNotIn("instrument_a", rows[0])
        self.assertEqual([x["applied_v"] for x in words[1:]], [x["staged_v"] for x in words[:-1]])

    def test_huo_block_precedes_command(self):
        stats, rows, slots = locked.half_loop("axis", "reverse")
        self.assertEqual(stats["status"], "blocked_tangent")
        self.assertEqual(stats["block"]["k"], 48)
        self.assertEqual(len(rows), 48)
        self.assertEqual(len(slots), 96)
        self.assertGreater(abs(stats["block"]["normalized_error"]), math.pi / 2)
        self.assertTrue(math.isfinite(locked.estimate("literal", 1.2, -1.2, 0.0)))
        with self.assertRaises(ValueError):
            locked.estimate("literal", 0.0, math.pi / 2, 0.0)

    def test_equal_and_near_q(self):
        layout, _ = locked.field("aligned")
        target = locked.d.exact(0j, locked.d.A, locked.d.T).imag
        for diff in (-1e-9, 0.0, 1e-9):
            z = 1j * (target + diff)
            a = locked.choose("adjacent", layout, 0j, z)
            self.assertEqual(a, verify.scalar_rank("aligned", "adjacent", 0j, z))
            self.assertEqual(a[:3], (2, 3, 25))
        with self.assertRaises(ValueError):
            locked.pair(0j, (2, 3, 51), layout.vectors, layout.motor, locked.d.exact)

    def test_delayed_cap_is_not_robust(self):
        clean, _ = locked.timer_loop("constrained", "rotated")
        shifted, rows = locked.timer_loop("constrained", "shift")
        self.assertEqual(clean["current_excess"], 0)
        self.assertEqual(shifted["current_excess"], 28)
        self.assertEqual(rows[0]["applied_from"], -1)
        self.assertEqual([r["applied_us"] for r in rows[1:]], [r["staged_us"] for r in rows[:-1]])
        self.assertLess(shifted["current_gap_a"], 1e-8)

    def test_edge_skew_never_changes_constant_word(self):
        _, rows = locked.timer_loop("zero", "skew")
        edges = 0
        for old, actual in zip(rows[:-1], rows[1:], strict=True):
            us = old["staged_us"]
            edge = 0 < us < 50
            self.assertEqual(actual["applied_us"], us - int(edge))
            edges += edge
        self.assertGreater(edges, 0)


class ArchiveTests(unittest.TestCase):
    def test_sources_and_immutable_output(self):
        hashes = native.sources()
        self.assertEqual(len(hashes), 86)
        self.assertIn("benchmarks/lan_lq_pulse.py", hashes)
        fake = native.ab4_native.sources() | {"src/oeal/foc.py": "0" * 64}
        with (
            patch.object(native.ab4_native, "sources", return_value=fake),
            self.assertRaises(ValueError),
        ):
            native.sources()
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(FileExistsError):
            native.run(Path(folder))

    def test_changed_doi_or_id(self):
        items = [dict(name=n, doi=d, ledger="a" * 64) for n, d in native.ab_native.IDENTITIES]
        for bad in (
            items[::-1],
            [items[0] | dict(doi="wrong"), *items[1:]],
            [items[0] | dict(ledger="../escape"), *items[1:]],
        ):
            with self.assertRaises(ValueError):
                native.ab_verify.check_index(bad)

    def test_rehashed_malformed_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "raw.csv"
            p.write_text("k,v\n0,1\n2,3,4\n", encoding="utf8")
            meta = dict(rows=2, columns=["k", "v"], sha256=native.digest(p))
            for name in ("raw.csv", "../raw.csv"):
                with self.assertRaises(ValueError):
                    verify.audit.read(p.parent, name, meta)

    def test_changed_metric_or_integer(self):
        for wrong in (dict(k=True), dict(k=1.0), dict(k=2), dict(x=1)):
            with self.assertRaises(ValueError):
                verify.match(wrong, dict(k=1))


if __name__ == "__main__":
    unittest.main()
