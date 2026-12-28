"""Independent checks for the scoped He row kernel, gate and regression semantics."""

import cmath
import copy
import math
import unittest

import numpy as np

from benchmarks import he_ffrls as he
from oeal.algorithm_model import compile_model
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm


class HeFFRLS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = he.source()
        cls.spec = he.specification(cls.source)
        cls.model = compile_model(cls.spec, cls.source)

    def test_full_covariance_and_each_intermediate(self):
        rng = np.random.default_rng(418)
        for _ in range(24):
            flat = rng.normal(size=(3, 3))
            p = flat.T @ flat + np.eye(3)
            w = rng.normal(size=3)
            old = {f"w{i}": float(w[i]) for i in range(3)}
            old.update({f"p{i}{j}": float(p[i, j]) for i, j in he.PAIRS})
            rows = rng.normal(size=(4, 4))
            sample = he.as_sample(rows, True)
            out = self.model.step(sample, old)
            for slot, row in enumerate(rows):
                a, y = row[:3], row[3]
                d = p/he.LAMBDA
                q = d @ a
                err = y - a @ w
                den = 1 + a @ q
                # Solve normal equations independently of the rank-one recursion.
                precision = np.linalg.inv(d)
                p = np.linalg.inv(precision + np.outer(a, a))
                w = p @ (precision @ w + a*y)
                expect = dict(den=den, err=err)
                for i in he.AXES:
                    expect.update({f"q{i}": q[i], f"w{i}": w[i]})
                for i, j in he.PAIRS:
                    expect.update({f"d{i}{j}": d[i, j], f"p{i}{j}": p[i, j]})
                for key, value in expect.items():
                    self.assertAlmostEqual(out["signals"][f"r{slot}{key}"], value, places=10)
            self.assertEqual(len(out["signals"]), 4*len(expect))
            for key in out["state"]:
                self.assertAlmostEqual(out["state"][key], expect[key], places=10)
            for i in he.AXES:
                self.assertAlmostEqual(out["outputs"][f"x{i}"], w[i], places=10)
            frozen = self.model.step(he.as_sample(None), out["state"])
            self.assertEqual(frozen["state"], out["state"])

    def test_equality_and_gate_order(self):
        omega = 100.
        lim = math.sin(omega * he.T)
        self.assertFalse(he.gate([lim, .8, -.8-lim], 1., omega)[0])
        self.assertTrue(he.gate([lim, .8, -.8-lim], 1., omega, he.H)[0])
        with self.assertRaises(ValueError):
            he.gate([1, 1, -2], 2., -omega)
        with self.assertRaises(ValueError):
            he.compensation([0, 1, -1], 0)
        for phase in ((1, -1, -1), (-1, 1, 1)):
            for half in range(2):
                v = he.compensation(phase, half)
                self.assertAlmostEqual(sum(v), 0)
                self.assertAlmostEqual(v[1], v[2])
                expected = (he.VDC*(he.TOFF-he.TD-he.TON)/he.T - he.VCE - he.VD)
                self.assertAlmostEqual(v[0]-v[1], phase[0]*expected)

    def test_printed_sign_and_independent_cancellation(self):
        omega = he.P * 2000 * math.tau / 60
        r, inductance, flux = he.PRIOR
        s = -r/inductance

        def entries(f):
            decay = math.exp(s*he.H)
            c, b = math.cos(f*he.H), math.sin(f*he.H)
            denom = inductance*(s*s+f*f)
            return ((decay*(s*c+f*b)-s)/denom, (decay*(s*b-f*c)+f)/denom)

        f11, f12 = entries(omega)
        m11, m12 = entries(2*omega)
        i, u = 1+2j, 10-4j
        x = i * cmath.exp(-1j*omega*he.H)
        m = complex(m11*u.real + m12*u.imag, m11*u.imag - m12*u.real)
        f = flux*omega*complex(f12, f11)
        end = (1+s*he.H)*x + m + f
        row = he.printed_row(i, u, end, omega)
        self.assertLess(abs(row[3] - row[:3] @ he.initial()), 1e-13)
        wrong = he.printed_row(i, u, end - 2*f, omega)
        self.assertGreater(abs(wrong[3]-wrong[:3] @ he.initial()), 1)
        data, _, _ = he.acquire(2000, periods=12)
        s = -he.R/he.L
        p = complex(s, -omega)
        h = he.H
        true = np.array([math.expm1(s*h)/h, -math.expm1(s*h)/(h*he.R),
                         he.PSI*((cmath.exp(p*h)-1)/p).real/(he.L*h)])
        pair = next(v for v in data if all(x[-1] for x in v))
        block = he.observations(pair, omega, "independent", False)
        np.testing.assert_allclose(block[:, :3] @ true, block[:, 3], atol=1e-9, rtol=0)

    def test_short_circuit_rank_and_zero_speed_flux(self):
        # Even at speed, u=0 makes 1/L's column identically zero in (6).
        omega = 220.
        i = -1j*omega*he.PSI/complex(he.R, omega*he.L)
        row = he.printed_row(i, 0j, i, omega)
        design = np.array([row.real, row.imag]*2)[:, :3]
        self.assertLess(np.linalg.matrix_rank(design), 3)
        self.assertTrue((design[:, 1] == 0).all())
        data, _, _ = he.acquire(0, periods=8)
        for pair in data:
            self.assertTrue((he.observations(pair, 0., "independent", False)[:, 2] == 0).all())

    def test_tamper_and_nonadmission(self):
        bad = copy.deepcopy(self.spec)
        bad["equations"][0]["unit"] = "V"
        with self.assertRaises(ValueError):
            compile_model(bad, self.source)
        bad = copy.deepcopy(self.spec)
        bad["equations"][0]["anchor"]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            compile_model(bad, self.source)
        with self.assertRaises(ValueError):
            confirm_generated(generate_algorithm(self.spec, self.source), self.source,
                              "he-ffrls-four-rows")

    def test_regulated_replay_and_ledger(self):
        import tempfile
        from pathlib import Path

        from benchmarks.paper_replay_evidence import archive_stream, publish
        from oeal.agent_tools import record_ledger_object
        from oeal.paper_source import read_json

        data, raw, summary = he.acquire(2000, True, periods=24, regulated=True)
        self.assertLess(summary["native_max_error_a"], he.NATIVE_TOL)
        self.assertGreater(summary["max_u_v"], 1.)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run = he.fit(root, "small", self.source, self.spec, data, 2000, "independent", True)
            self.assertTrue(0 < run["accepted"] < 24)
            self.assertLess(run["normalized_max_error"], he.FIT_TOL)
            self.assertEqual(run["receipt"]["ticks"], 24)
            with self.assertRaises(FileExistsError):
                he.fit(root, "small", self.source, self.spec, data, 2000, "independent", True)
            trace = archive_stream(root, "time", "time_s id_a", [[v[0], v[5]] for v in raw],
                                   "test sample at start of each half")
            status = publish(root, __file__, he.DOI, {"small": run}, {"time": trace},
                             summary, ["unreviewed"], {"test": True})
            self.assertEqual(status, 0)
            report = read_json(root/"evidence.json")
            digest = report.pop("ledger_object_sha256")
            self.assertEqual(digest, read_json(root/"view.json")["ledger_object_sha256"])
            self.assertEqual(report["scientific_acceptance"], "not_evaluated")
            self.assertEqual(report["closed_loop_admission"], "blocked")
            self.assertEqual(record_ledger_object(root/"ledger", report, verify_existing=True),
                             digest)
            report["closed_loop_admission"] = "authorized"
            with self.assertRaises(ValueError):
                record_ledger_object(root/"ledger", report, verify_existing=True)
