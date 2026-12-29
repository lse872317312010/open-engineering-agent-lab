"""Small AB7 mechanism and archive checks. Full numerical replay is a separate command."""

import cmath
import math
import tempfile
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import ab7_bounds as b
from benchmarks import ab7_fang as f
from benchmarks import ab7_jiang as j
from benchmarks import ab7_native as n


class Fang(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.metrics, cls.raw = f.run()

    def test_one_calibration(self):
        m = self.metrics
        self.assertAlmostEqual(m["speed_rad_s"], 37.584080717488774)
        self.assertGreater(m["fit_interval_rad_s"][0], 30)
        self.assertLess(m["fit_interval_rad_s"][1], 45)
        self.assertEqual(
            {k for k, v in m["check"].items() if not v["within"]},
            {"f9_p1", "f10_post", "f10_post_pred"},
        )
        self.assertGreater(m["check"]["f10_post"]["delta_a"], 0.06)

    def test_issue_before_load(self):
        for key, v in self.metrics["cases"].items():
            data = self.raw[key]
            k = v["step_epoch"]
            self.assertAlmostEqual(data[k + 1]["q_a"], data[k]["q_a"])
            self.assertGreater(data[k + 2]["q_a"] - data[k + 1]["q_a"], 0.09)
            for a, w in zip(data[:-1], data[1:], strict=True):
                self.assertEqual(a["raw_q_v"], w["prior_q_v"])
                self.assertEqual(a["k"], w["load_from"])
                self.assertEqual(a["stage_alpha_v"], w["held_alpha_v"])
                self.assertEqual(a["stage_beta_v"], w["held_beta_v"])

    def test_fang_outside_unsaturated_domain(self):
        with patch.object(f, "BUS", 72), self.assertRaisesRegex(ValueError, "clip"):
            f.trial("f13c")

    def test_bernstein_is_exact(self):
        # Both halves, tested away from the interpolation nodes.
        def p(t):
            return 3 * t**16 - 2 * t**7 + 4 * t - 2

        left, right = b.split(b.bernstein([p(F(k, 16)) for k in range(17)]))
        t = F(4, 9)
        for shift, poly in enumerate((left, right)):
            total = sum(
                math.comb(16, k) * t**k * (1 - t) ** (16 - k) * v for k, v in enumerate(poly)
            )
            self.assertEqual(total, p((t + shift) / 2))
        with self.assertRaises(ValueError):
            b.exclude([[F(1)]], 20)

    def test_ideal_eq14_is_not_physical_hold(self):
        for name, (h, beta, published, limit, _) in b.TABLE.items():
            h, beta = complex(*h), complex(*beta)
            a = 1 - 1j * f.OMEGA * f.T
            p = np.array([a - h, h, -1, 1])
            bias = np.array([-1, 1, 0, 0]) * beta / 180 + [0, 0, 1, 0]
            ideal = np.array([[a, 0, 0, 2], p, bias, bias - a * p])
            v = a * (a - h)
            np.testing.assert_allclose(
                np.poly(ideal), [1, -1 - h, h + v + beta / 90, -v, 0], atol=1e-12
            )
            self.assertGreater(float(limit), float(published))
            self.assertGreater(max(abs(np.linalg.eigvals(ideal))), float(limit))
            if name != "p2":
                true, _ = f.linear(name, 2, 1, 1)
                self.assertGreater(abs(true[0, 0] - a), 0.01)
        self.assertEqual([v["cells"] for v in self.metrics["table2"].values()], [14, 16, 12])

    def test_envelope(self):
        c = self.metrics["certificate"]
        for field in ("block_norm", "tail_a"):
            self.assertGreaterEqual(float(n.ab7_report.upper(c[field])), c[field])
        self.assertLess(c["block_norm"], 0.79)
        self.assertLess(c["tail_a"], 0.022)
        self.assertLess(c["voltage_v"], 100 / math.sqrt(3))
        self.assertLess(c["later_scaled_word_a"], 0.08)
        self.assertGreater(self.metrics["f13c_reading"]["q_max_a"] - 0.2, 0.35)
        for w in [30.0, 37.5, 45.0]:
            for mu in [0.0, 0.5, 1.0]:
                t = 1e-4 * w
                a = cmath.exp(-4 / 225 - 1j * t)
                u = 225 * (-math.expm1(-4 / 225)) / 1.6 * cmath.exp(1j * (mu - 2) * t)
                i = p = z = y = 0j
                for row in self.raw["envelope"]:
                    self.assertLessEqual(abs(i - 0.2j), row["current_error_bound_a"] + 1e-12)
                    self.assertLessEqual(abs(y), row["word_bound_a"] + 1e-12)
                    cpl = 1 - 1j * t
                    p, z = cpl * i + y - z - 0.85 * (i - p), z - 0.00225 * (i - p)
                    i, y = a * i + u * y, 0.2j + z - cpl * p


class Jiang(unittest.TestCase):
    def test_valid_clocks(self):
        for fs in j.Q:
            self.assertAlmostEqual(math.tau * fs / j.W, fs / (370 * 22 / 60))
            self.assertEqual(j.binding(fs).description["period_s"], 1 / fs)

    def test_unreviewed(self):
        for args in ((500, "printed"), (2000, "other"), (2000, "printed", 13.01)):
            with self.assertRaises(ValueError):
                j.trial(*args)

    def test_closed_form_composes(self):
        a, u, d = j.flow(0.0005)
        A, U, D = j.flow(0.001)
        np.testing.assert_allclose(A, a @ a, atol=1e-13)
        np.testing.assert_allclose(U, a @ u + u @ j.rotate(-0.0005 * j.W), atol=1e-13)
        np.testing.assert_allclose(D, a @ d + d, atol=1e-13)

    def test_commands_on_matching_inputs(self):
        for fs in j.Q:
            for name in j.MODES:
                U, V, e, H = j.affine(1 / fs, name)
                x, u, r = 1 + 3j, -35 + 125j, 12j
                p, c, diff = j.issue(name, fs, x, u, r)
                pred = U @ [1, 3] + V @ [-35, 125] + e
                out = H @ pred + np.linalg.solve(V, [0, 12] - e)
                self.assertLess(abs(complex(*pred) - p), 1e-11)
                self.assertLess(abs(complex(*out) - c), 1e-10)
                self.assertGreater(abs(diff), 0.01)

    def test_inverse_signature(self):
        def variant(key):
            return j.issue(key, 2000, 2 + 3j, 50 + 150j, 10j)

        p, u, _ = variant("printed")
        other, v, diff = variant("corrected")
        self.assertEqual(p, other)
        self.assertAlmostEqual(u - v, 0.54j * (p.real - p.imag))
        self.assertAlmostEqual(p - variant("flux")[0], diff)

    def test_staged_clip_not_applied(self):
        m, rows = j.trial(1000, "standard")
        self.assertEqual((len(rows), m["clips"], m["applied_clips"]), (2, 1, 0))
        self.assertGreater(m["radius"], 1)
        self.assertGreater(m["peak_a"], 22.59)
        self.assertIsNone(m["window"])
        rows[-1]["applied_clip"] = 1
        with self.assertRaisesRegex(ValueError, "epoch"):
            j.summary(1000, rows)

    def test_current_boundary(self):
        bnd = j.bracket(2000, "standard")
        self.assertAlmostEqual(bnd["ceiling_q_a"], 12.8444076, places=7)
        m, rows = j.trial(2000, "standard", 12.85)
        self.assertEqual(bnd["endpoint"], len(rows))
        self.assertEqual(m["clips"], 0)
        self.assertIsNone(m["window"])
        self.assertGreater(m["peak_a"], 17)

    def test_bracket_robust_difference(self):
        pair = [j.bracket(2000, key) for key in ("corrected", "printed")]
        d = np.subtract(*(v["mean_square_coeff"] for v in pair))
        self.assertGreater(j.quadratic_range(d)[0], 0.066)
        self.assertLess(pair[1]["delta_q_v"][1], -5.66)
        self.assertEqual(j.quadratic_range([4, -4, 1]), [0, 1])

    def test_prediction_uses_preceding_row(self):
        _, rows = j.trial(1000, "printed")
        w = j.summary(1000, rows)["window"]
        self.assertAlmostEqual(w["signed_d_a"], -1.4431655, places=6)
        self.assertAlmostEqual(w["frozen_rms_a"], w["forecast_rms_a"])
        self.assertGreater(w["commutator_rms_a"], 1.41)
        with self.assertRaisesRegex(ValueError, "full second"):
            j.summary(1000, rows[:-1])
        rows[19]["pred_q_a"] += 0.1
        with self.assertRaisesRegex(ValueError, "alignment"):
            j.summary(1000, rows)


class Evidence(unittest.TestCase):
    def test_identities(self):
        self.assertEqual(
            n.PAPERS, (("Fang", "10.3390/en17112649"), ("Jiang", "10.3390/machines13110995"))
        )
        rows = [
            dict(name=name, doi=doi, ledger="0" * 64, traces=count)
            for (name, doi), count in zip(n.PAPERS, (12, 14), strict=True)
        ]
        n.check_index(rows)
        for first in (dict(doi="10.3390/abc"), dict(ledger="../bad"), dict(traces=True)):
            forged = deepcopy(rows)
            forged[0].update(first)
            with self.assertRaises(ValueError):
                n.check_index(forged)
        with self.assertRaises(ValueError):
            n.check_index(rows[::-1])

    def test_source_changes(self):
        altered = n.ab6_native.sources() | {"benchmarks/ab4_jiang.py": "0" * 64}
        with (
            patch.object(n.ab6_native, "sources", return_value=altered),
            self.assertRaisesRegex(ValueError, "inventory"),
        ):
            n.sources()

    def test_rehashed_csv_not_trusted(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "trial.csv"
            raw = {"trial": [{"k": 0, "time_s": 0.0, "loaded_from": -1}]}
            files = {path.name: dict(rows=1, columns=list(raw["trial"][0]))}
            obj = dict(metrics={}, name="Jiang", files=files)
            for row in ("0,0,-1\n1", "0,0,-1,0", "0,0,0", "0,1e-12,-1", "0,nan,-1"):
                path.write_text("k,time_s,loaded_from\n" + row + "\n", encoding="utf8")
                files[path.name]["sha256"] = n.digest(path)
                with self.assertRaises(ValueError):
                    n.compare(folder, obj, {}, raw)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(n, "sources", return_value={}):
            with self.assertRaises(FileExistsError):
                n.run(Path(tmp))
