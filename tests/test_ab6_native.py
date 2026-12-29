"""Narrow, offline A/B mechanism regressions. No SciPy and no legacy rerun."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import ab6_dong as dg
from benchmarks import ab6_fang as f
from benchmarks import ab6_huo as h
from benchmarks import ab6_lan as l
from benchmarks import ab6_native as app
from benchmarks import ab6_proof as proof


class Fang(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.raw = f.run()

    def test_schur_and_lyapunov(self):
        p, m = f.certificate()
        proof.verify(m)
        for mode in f.MODES:
            a, turn, q = f.dynamics(mode)
            self.assertEqual(min(f.schur(turn, q)) > 0, mode == "fang_scale")
            self.assertEqual(max(abs(np.linalg.eigvals(a))) < 1, mode == "fang_scale")
        self.assertGreater(np.linalg.eigvalsh(p).min(), 0.99)

    def test_false_certificate(self):
        _, m = f.certificate()
        with self.assertRaises(ValueError):
            proof.verify(m | dict(high_factor=1.0))
        m["matrix_real"][2][2] = 1.0
        with self.assertRaises(ValueError):
            proof.verify(m)

    def test_same_before_first_clip(self):
        raw = self.raw["fang"]
        post = self.raw["fang_post"]
        k = self.m["cases"]["fang"]["first_clip"]
        self.assertEqual(k, 99)
        self.assertEqual(raw[: k + 1], post[: k + 1])
        self.assertNotEqual(raw[k + 1]["prior_q_v"], post[k + 1]["prior_q_v"])

    def test_clipping_is_not_a_current_limit(self):
        for mode in f.MODES[:3]:
            data = self.raw[mode]
            self.assertTrue(
                all(
                    math.hypot(r["held_alpha_v"], r["held_beta_v"]) <= f.LIMIT + 1e-12 for r in data
                )
            )
            self.assertGreater(math.hypot(data[-1]["oracle_d_a"], data[-1]["oracle_q_a"]), 15)
            self.assertGreater(data[-1]["current_a"], 15)
            self.assertLess(max(r["error_a"] for r in data), 1e-6)
        self.assertGreater(self.m["cases"]["fang_applied"]["equilibrium_a"], 0.09)

    def test_invariant_step(self):
        cert = self.m["certificate"]
        data = self.raw["step"]
        self.assertEqual(len(data), f.COUNT)
        self.assertLess(
            max(abs(complex(r["raw_d_v"], r["raw_q_v"])) for r in data),
            cert["step_voltage_bound_v"],
        )
        self.assertLess(abs(data[-1]["current_a"] - 0.96), 1e-6)
        self.assertLess(cert["step_inter_sample_bound_a"], 15)


class Huo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.raw = h.run()

    def test_principal_and_increment_are_separate(self):
        lo, hi = h.root()
        self.assertLess(hi - lo, 1e-13)
        for sign in (1, -1):
            self.assertEqual(h.gate(0j, sign * (lo - 1e-8))[0], 0)
            self.assertEqual(h.gate(0j, sign * (hi + 1e-8)), (2, None))
            self.assertEqual(h.gate(0j, sign * math.pi / 2), (1, None))
        self.assertEqual(h.gate(1.2j, 1.2, "literal"), (3, None))
        self.assertEqual(h.gate(1.2j, 1.2), (0, 1.2))

    def test_stop_preserves_pending(self):
        samples = self.raw["samples"]
        self.assertEqual(len(samples), self.m["stop"]["k"])
        self.assertEqual(self.m["stop"]["pending"], [samples[-1]["new_" + x] for x in "abc"])
        self.assertEqual(self.m["stop"]["reason"], "outside_principal")
        self.assertEqual(max(x["k"] for x in self.raw["segments"]), 15)
        for last, row in zip(samples[:-1], samples[1:], strict=True):
            self.assertEqual([last["new_" + x] for x in "abc"], [row["old_" + x] for x in "abc"])

    def test_register_boundaries(self):
        self.assertEqual([r["valid"] for r in self.raw["edges"]], [0, 1, 1, 0, 0, 1])
        self.assertEqual(self.raw["edges"][3]["end_bits"], 1)
        self.assertEqual(self.raw["edges"][4]["end_bits"], 1)
        self.assertEqual(
            (self.m["earliest"], self.m["latest"], self.m["next_earliest"]), (135, 364, 387)
        )
        self.assertLess(self.m["max_gap_a"], 1e-10)
        self.assertGreater(self.m["max_midpoint_error_a"], 0.25)

    def test_missed_register_rejected_before_integration(self):
        x = self.raw["samples"][0]
        before, after, following = [
            tuple(x[name + "_" + phase] for phase in "abc") for name in ("old", "down", "new")
        ]
        with (
            patch.object(h.d, "hold", side_effect=AssertionError),
            self.assertRaisesRegex(ValueError, "no first-hit"),
        ):
            h.period(0j, 0j, before, after, 250, following, 386, 0)

    def test_invalid_timer(self):
        c = h.compares(0.0)
        self.assertEqual(h.window(c, c), (1, 499))
        for bad in ((), (1, 2, 0), (1, 2, 250), (1, 2, 4.5)):
            with self.assertRaises(ValueError):
                h.window(c, bad)
        for second in (h.H, h.H - 1, h.PERIOD + 1):
            with self.assertRaises(ValueError):
                h.switches(c, c, h.H, c, second)


class Dong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.raw = dg.run()

    def test_pending_already_infeasible(self):
        _, x = dg.propagate(dg.INITIAL, dg.PENDING, dg.MOTOR)
        self.assertLess(abs(x), dg.CAP)
        with self.assertRaisesRegex(ValueError, "infeasible pending"):
            dg.decide(x, (1, 2, 34), 0j)
        self.assertLess(self.m["nominal_next_a"], dg.CAP)
        self.assertGreater(self.m["old_peak_a"], dg.CAP)

    def test_uncertain_not_called_infeasible(self):
        x = complex(dg.CAP, 0)
        self.assertEqual(dg.pending_gate(x, (0, 0, 0))[0], "unresolved")
        with self.assertRaisesRegex(ValueError, "unresolved"):
            dg.decide(x, (0, 0, 0), 0j)

    def test_complete_critical_grid(self):
        rows = self.raw["words"]
        self.assertEqual(len({(r["second"], r["us"]) for r in rows}), 153)
        self.assertEqual((self.m["online"], self.m["certified"], self.m["violated"]), (81, 85, 68))
        for row in rows:
            self.assertEqual(row["certified"] + row["violated"], 1)
            self.assertLessEqual(row["corner_a"], row["tight_a"] + dg.EPS)
        self.assertTrue(any(r["second"] == 0 and r["us"] == 0 and r["online"] for r in rows))

    def test_recursive_cap(self):
        path = self.raw["guard"]
        self.assertEqual(len(path), 25)
        self.assertTrue(all(r["peak_a"] < dg.CAP and r["admissible"] > 0 for r in path))
        for x, y in zip(path[:-1], path[1:], strict=True):
            self.assertLessEqual(y["pending_bound_a"], x["next_bound_a"] + dg.EPS)
            for k in ("1", "2", "us"):
                self.assertEqual(x["issued_" + k], y["applied_" + k])

    def test_invalid_word(self):
        for w in ((-1, 2, 1), (3, 7, 1), (4, 5, 51), (1, 0, 3.5)):
            with self.assertRaises(ValueError):
                dg.envelope(dg.point(0j), w)


class Lan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.raw = l.run()

    def test_identical_codes_distinct_motors(self):
        for key, stats in self.m.items():
            left, right = self.raw[key + "_left"], self.raw[key + "_right"]
            self.assertGreater(right[0]["lq_h"], left[0]["lq_h"])
            self.assertLess(stats["max_gap_a"], 1e-9)
            for trace in (left, right):
                self.assertEqual(
                    tuple((v["adc_a"], v["adc_b"]) for v in trace), l.PILOTS[int(key[1])][2]
                )
                self.assertTrue(all(abs(v["error_s"]) <= stats["jitter_s"] + 1e-14 for v in trace))

    def test_bipolar_quantization(self):
        for key in ("m1_clock", "m2_clock"):
            v = self.m[key]
            self.assertAlmostEqual(v["analog_bipolar_h"], v["truth_h"], places=14)
            self.assertGreater(v["code_pole"], v["true_pole"])
            self.assertGreater(v["relative_condition"], 13)
        self.assertEqual(self.m["m2_clock"]["observed_counts"], [69, 65, -7])

    def test_inner_and_outer(self):
        for key, m in self.m.items():
            rows = self.raw[key + "_boxes"]
            self.assertEqual(rows[0]["low_h"], m["q_low_h"])
            self.assertEqual(rows[-1]["high_h"], m["q_high_h"])
            for a, b in zip(rows[:-1], rows[1:], strict=True):
                self.assertEqual(a["high_h"], b["low_h"])
            self.assertLess(m["unresolved_h"], 3e-11)
            self.assertLess(m["inner_low_h"], m["truth_h"])
            self.assertLess(m["truth_h"], m["inner_high_h"])

    def test_clock_uncertainty(self):
        for i in (1, 2):
            a, b = (self.m[f"m{i}_" + key] for key in ("clock", "jitter"))
            self.assertLess(b["outer_low_h"], a["outer_low_h"])
            self.assertGreater(b["outer_high_h"], a["outer_high_h"])
        self.assertTrue(self.m["m2_jitter"]["old_excluded"])
        self.assertFalse(self.m["m1_jitter"]["old_excluded"])
        with self.assertRaises(ValueError):
            l.witness(2, 0.5e-6, self.m["m2_jitter"]["previous_bipolar_h"])

    def test_unbounded_or_invalid(self):
        self.assertIsNone(l.q_bounds(l.T, 0.2, ((100, 100),) * 6, 0.0)[1])
        with self.assertRaises(ValueError):
            l.q_bounds(l.T, 0.2, ((100, 100),) * 6, 1e-6)
        with self.assertRaises(ValueError):
            l.q_bounds(l.T, 0.2, ((0, 0),) * 6, 0.0)
        with self.assertRaises(ValueError):
            list(l.strips(0.2, 1 + 2j, 0, (2047, 0), 0.8, 0.9))


class Evidence(unittest.TestCase):
    def test_only_new_sources(self):
        self.assertEqual(len(app.sources()), 95)
        with patch.object(app.ab5_native, "sources", return_value={}):
            with self.assertRaises(ValueError):
                app.sources()

    def test_no_evidence_claim_from_missing_inputs(self):
        for name in ("Hu", "Wang", "Yuan", "Jiang"):
            self.assertEqual(app.evaluate(name), ({}, {}))
            self.assertNotIn("evidence_level", app.header(name, "doi", {}))

    def test_si_resolution(self):
        for name in ("outer_low_h", "phase_s"):
            with self.assertRaisesRegex(ValueError, "resolution"):
                app.check_si({name: 0.0001 + 1e-11}, {name: 0.0001})

    def test_write_once(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            app.run(Path(tmp))


if __name__ == "__main__":
    unittest.main()
