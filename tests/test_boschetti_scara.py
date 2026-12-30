"""Offline regressions for the bounded Boschetti–Sinico component, no SciPy or archive."""

import contextlib
import io
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from experiments.boschetti_scara import cases, model, reference
from experiments.boschetti_scara.__main__ import inventory, study
from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import read_json


class Friction(unittest.TestCase):
    def test_exact_and_adjacent_boundaries(self):
        for i in range(1, 5):
            p = model.P[f"T3.{i}"]
            d = p[-1]
            for s in (-1, 1):
                v = s * d
                inner = math.nextafter(v, 0.0)
                outside = math.nextafter(v, s * math.inf)
                for x in [inner, v, outside, 2 * v]:
                    self.assertAlmostEqual(
                        model.friction(i, x), reference.friction(p, x), places=12
                    )
                self.assertAlmostEqual(model.friction(i, outside), s * p[9], places=12)
                self.assertGreater(abs(model.friction(i, v) - s * p[9]), 0.001)
                self.assertAlmostEqual(model.friction(i, v), model.friction(i, inner), places=12)

    def test_exponent_and_odd_sign(self):
        for i in range(1, 5):
            p = model.P[f"T3.{i}"]
            t = model.friction(i, p[7])
            self.assertAlmostEqual(t, reference.friction(p, p[7]), places=12)
            self.assertEqual(t, -model.friction(i, -p[7]))
            wrong = reference.friction(p, p[7], wrong_exponent=True)
            self.assertEqual(abs(t - wrong) > 1e-4, i != 4)
            self.assertEqual(model.friction(i, -0.0), 0.0)
            self.assertAlmostEqual(model.friction(i, 1e-18), p[6] - p[0] / 2, places=12)

    def test_passivity_and_raw_table7_failure(self):
        for i in range(1, 5):
            p = model.P[f"T3.{i}"]
            reference.passive_bound(p)
            for v in (1e-5, -1e-5):
                self.assertGreater(v * model.friction(i, v), 0)
                self.assertEqual(v * model.optimized_probe(i, v) < 0, i != 3)
            self.assertEqual(len(model.P[f"T7.{i}"]), 9)
            self.assertEqual(cases.angular(i)[0]["t7_root_rad_s"] is None, i == 3)
        with self.assertRaises(ValueError):
            reference.passive_bound((*p[:6], 0, *p[7:]))

    def test_domain(self):
        for bad in (True, False, "1", math.nan, math.inf, -math.inf, None, 1j, 10**1000, 1e308):
            with self.assertRaises(ValueError):
                model.friction(1, bad)
            with self.assertRaises(ValueError):
                model.optimized_probe(4, bad)
        for i in (0, 5, True, 3.0, -1):
            with self.assertRaises(ValueError):
                model.friction(i, 0.0)
        with self.assertRaisesRegex(ValueError, "temperature"):
            model.friction(1, 0.2, temperature_c=25.0)
        for mass in (True, -1.0, 1.08, 1.0, math.inf, math.nan):
            with self.assertRaises(ValueError):
                model.holding(mass)


class Coupling(unittest.TestCase):
    def test_ratio_and_dual_work(self):
        for name, target in [("printed", -5.340707511102647), ("reciprocal", -12.016591899980957)]:
            m = model.Transmission(name)
            r = m.evaluate(0.0, 1.0, target, 0.0)
            self.assertAlmostEqual(r["motor3_nm"], -0.0255)
            self.assertAlmostEqual(r["i3_a"] * 0.37, r["motor3_nm"])
            self.assertNotEqual(r["motor4_nm"], 0.0)
            self.assertAlmostEqual(r["load_w"], r["motor_w"])
            self.assertAlmostEqual(r["load_w"], r["down_m_s"] * target)
            self.assertAlmostEqual(r["down_m_s"], r["spin_rad_s"] * 0.020 / math.tau)

    def test_counter_rotation_and_observable_reaction(self):
        m = model.Transmission("reciprocal")
        r = m.evaluate(-0.375, 12.5, -12.0166, 0.0)
        self.assertEqual((r["down_m_s"], r["spin_rad_s"]), (0.0, 0.25))
        self.assertAlmostEqual(r["motor_w"], 0.0)
        p = cases.coupled()[1]
        self.assertEqual(p[4][3], 0.0)
        self.assertAlmostEqual(p[4][8], -0.0890602083333333)
        self.assertAlmostEqual(p[1][4], 0.0027628444444444)
        self.assertEqual(p[1][9], 0.0)
        self.assertEqual(p[1][6], p[1][11])
        self.assertAlmostEqual(cases.cancellation()[1][-1][-2], 0.0092, places=12)

    def test_physically_wrong_same_units(self):
        spec = model.specification("reciprocal")
        for row in spec["equations"]:
            if row["name"] == "t4":
                row["expr"] = "b4*spin"
        x = model.sample(0, 1, -12.0, 0.0)
        out = compile_model(spec, model.source()).step(x)["outputs"]
        with self.assertRaisesRegex(ValueError, "t4"):
            reference.ports("reciprocal", model.P, x, out)
        spec["inputs"]["lead"] = "1/s"
        with self.assertRaises(ValueError):
            compile_model(spec, model.source())

    def test_invalid_inputs_and_direction(self):
        with self.assertRaises(ValueError):
            model.Transmission("automatic")
        with self.assertRaises(ValueError):
            model.coupled_friction(1.0, 2.0, coordinate="joint")
        for i in range(4):
            data = [1.0] * 4
            data[i] = math.nan
            with self.assertRaises(ValueError):
                model.sample(*data)
        with self.assertRaises(ValueError):
            model.Transmission("printed").evaluate(1.0, 1e308, 1.0, 1.0)

    def test_efficiency_and_counterexamples(self):
        p, _ = cases.payload()
        self.assertAlmostEqual(p["mean_eta"], 0.823365738404018)
        self.assertLess(p["steps4_nm"][1], 0.0)
        self.assertGreater(p["signed_printed_steps4_nm"][1], 0.0)
        self.assertAlmostEqual(p["pure_spin_offset_misuse_w"][0], -0.3519113249)
        self.assertAlmostEqual(model.holding(3.32)[0], -0.10937809560554)
        rotor = reference.inertia("reciprocal", model.P)
        self.assertAlmostEqual(rotor["m33_kg"], 1.399016423854416)
        self.assertLess(rotor["m34_kg_m"], 0)
        w = cases.numeric_controls()["appendix"]["A6"]
        self.assertAlmostEqual(w["A16_nm"], 0.1559)
        self.assertAlmostEqual(w["A26_A32_nm"], -0.1243)
        self.assertAlmostEqual(w["A11_minus_A25_nm"], 0.1868735)
        self.assertAlmostEqual(w["A18_nm"], -w["A27_A29_nm"])
        self.assertAlmostEqual(w["A30_plus_same_gravity_n"], 2 * w["A30_at_rest_n"])


class Evidence(unittest.TestCase):
    def test_figures(self):
        checks, tr = cases.charts()
        self.assertEqual(sum(len(s[1]) for s in tr.values()), 78)
        self.assertEqual(checks["fig8_4"]["second_negative"], 8)
        for i in range(1, 5):
            r = checks[f"fig7_{i}"]
            self.assertLess(r["divided_mae_nm"], r["unscaled_mae_nm"])
            self.assertLess(r["divided_mae_nm"], r["motor_velocity_mae_nm"])

    def test_input_fingerprints(self):
        with tempfile.TemporaryDirectory() as temp:
            f = Path(temp) / "source.md"
            f.write_bytes(model.PAPER.read_bytes().replace(b"6310", b"6300"))
            with patch.object(model, "PAPER", f), self.assertRaises(ValueError):
                model.source()
            (f.parent / "figures.json").write_bytes(b"{}")
            with patch.object(model, "HERE", f.parent), self.assertRaises(ValueError):
                cases.charts()
        spec = model.specification("printed")
        spec["equations"][0]["anchor"]["start"] += 1
        with self.assertRaises(ValueError):
            compile_model(spec, model.source())

    def test_native_replay_and_tamper(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp) / "study"
            study(root)
            before = inventory(root)
            study(root, True)
            self.assertEqual(before, inventory(root))
            with self.assertRaises(FileExistsError):
                study(root)
            e = read_json(root / "evidence.json")
            sha = e.pop("ledger_object_sha256")
            self.assertEqual(document_hash(e), sha)
            self.assertEqual(e, read_json(root / "ledger" / (sha + ".json")))
            self.assertFalse(e["settings"]["hardware"])
            self.assertEqual(e["scientific_acceptance"], "not_evaluated")
            self.assertEqual(e["closed_loop_admission"], "blocked")
            self.assertEqual(len(e["streams"]), 17)
            self.assertEqual(set(e["runs"]), set(model.VARIANTS))
            self.assertEqual(
                e["runs"]["printed"]["receipt"]["input_sequence_sha256"],
                e["runs"]["reciprocal"]["receipt"]["input_sequence_sha256"],
            )
            self.assertIn(sha, (root / "index.html").read_text(encoding="utf-8"))
            data = root / "streams/curve1.csv"
            data.write_bytes(data.read_bytes() + b"0\n")
            with self.assertRaisesRegex(ValueError, "differs"):
                study(root, True)
            self.assertTrue(data.read_bytes().endswith(b"0\n"))
            (root / "added").symlink_to(data)
            with self.assertRaisesRegex(ValueError, "linked"):
                study(root, True)
