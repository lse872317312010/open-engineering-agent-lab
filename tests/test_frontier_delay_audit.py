"""Adversarial tests of local equations. No full-paper or hardware acceptance."""

import cmath
import json
import math
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_delay_audit as a
from oeal.algorithm_model import compile_model
from oeal.paper_pipeline import run_generated


class DelayAudit(unittest.TestCase):
    def test_isolated_export_and_rejections(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "equations"
            a.export(dest)
            self.assertEqual(json.loads((dest / "rejected.json").read_bytes()), a.REJECT)
            self.assertEqual(len(list(dest.glob("*.model.json"))), 7)
            for path in dest.glob("*.model.json"):
                data = json.loads(path.read_bytes())
                self.assertEqual(data["scientific_acceptance"], "not_evaluated")
                self.assertEqual(data["description"]["source_kind"], "transcription")
            with self.assertRaises(FileExistsError):
                a.export(dest)

    def test_tampering_and_swapped_provenance(self):
        s = a.source("lo")
        with self.assertRaises(ValueError):
            a.specification("st-direct", s)
        spec = a.specification("lo-delay", s)
        spec["equations"][0]["anchor"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            compile_model(spec, s)
        document = a.generate_algorithm(a.specification("lo-delay", s), s)
        document["scientific_acceptance"] = "accepted"
        with self.assertRaisesRegex(ValueError, "differs"):
            run_generated(document, s, {"inputs": [{}]})
        with self.assertRaises(ValueError):
            a.specification("lo-delay", dict(s, citation="unbound"))

    def test_lo_gain_is_not_interchangeable(self):
        # Apply the two 2x2 maps to independent prior-error basis vectors.
        model = a.model("lo-delay")
        z = math.exp(-math.tau * 500 * a.H["lo"])
        u = 0.4 - 0.7j
        for rpm in (0, 800, 3000):
            w = 4 * rpm * math.tau / 60
            pole = 1 - (1.02 / 0.00059 + 1j * w) * 1e-4
            b = 1e-4 / 0.00059
            for same_gain in (True, False):
                g = (pole - z) / (1 if same_gain else pole)
                for e in (1, 1j):
                    v = dict(
                        yd=e.real,
                        yq=e.imag,
                        rd=0.0,
                        rq=0.25,
                        ud=u.real,
                        uq=u.imag,
                        b=b,
                        add=pole.real,
                        adq=-pole.imag,
                        aqd=pole.imag,
                        aqq=pole.real,
                        gdd=g.real,
                        gdq=-g.imag,
                        gqd=g.imag,
                        gqq=g.real,
                        pole=0.0,
                    )
                    result = a.checked_step("lo-delay", model, v)
                    out = result["outputs"]
                    lead = complex(out["nd"], out["nq"])
                    err = pole * e + b * u - lead
                    self.assertAlmostEqual(abs(err - pole * (1 - g) * e), 0)
                    if same_gain:
                        self.assertGreater(abs(err - z * e), 0.01)
                    else:
                        self.assertLess(abs(err - z * e), 1e-12)
                    cmd = complex(out["vd"], out["vq"])
                    self.assertLess(abs(pole * lead + b * cmd - 0.25j), 1e-12)
                    self.assertEqual(result["state"]["pq"], lead.imag)
        with self.assertRaises(ValueError):
            a.checked_step("lo-delay", model, dict(v, b=-1))

    def test_st_error_oracle_does_not_preserve_nonzero_estimate(self):
        # e=F_err=0 initially, F=20 A/s constant. Eq 14 sets F_pre+ to zero.
        base = dict(alpha=1 / 0.009, u=0.0, twist=0, slope=0)
        oracle = a.model("st-oracle")
        io = oracle.step(dict(base, err0=0, err1=20))["outputs"]
        self.assertEqual(io["fo"], 0)
        self.assertEqual(io["io"], 0.002)
        other = oracle.step(dict(base, err0=0, err1=-20))["outputs"]
        self.assertNotEqual(other["io"], io["io"])
        old = dict(ip=0.0, fp=20.0)
        rec = a.model("st-euler").step(dict(base, r=0.3), old)
        self.assertEqual(rec["state"]["fp"], 20)
        self.assertEqual(old, dict(ip=0.0, fp=20.0))
        self.assertEqual(rec["state"]["ip"], 0.002)
        updated = dict(base, r=0.3, slope=1000.0)
        diff = (
            a.model("st-semi").step(updated, old)["state"]["ip"]
            - a.model("st-euler").step(updated, old)["state"]["ip"]
        )
        self.assertAlmostEqual(diff, 1e-5)

    def test_st_sign_and_divisor_boundaries(self):
        m = a.model("st-direct")
        ctrl = a.model("st-euler")
        data = dict(u=0.0, twist=0, slope=0, r=0.1)
        for sign in (-1, 0, 1):
            res = a.checked_step("st-direct", m, dict(sg=sign, kalpha=30))
            self.assertEqual(res["outputs"]["direct"], sign * 30)
        for gain in (0, -30, -0.0, math.nan, math.inf, True):
            with self.assertRaisesRegex(ValueError, "positive"):
                a.checked_step("st-euler", ctrl, dict(data, alpha=gain))
        with self.assertRaisesRegex(ValueError, "singular"):
            ctrl.step(dict(data, alpha=0))
        self.assertLess(ctrl.step(dict(data, alpha=-30))["outputs"]["ve"], 0)
        with self.assertRaisesRegex(ValueError, "sign"):
            a.checked_step("st-direct", m, dict(sg=2, kalpha=30))
        with self.assertRaisesRegex(ValueError, "component"):
            a.checked_step("st-euler", m, dict(data, alpha=111))

    def test_po_stationary_projection_and_delay(self):
        # Independent rotor-frame convolution, including the previous-angle command.
        h = 5e-5
        model = a.model("po-delay")
        for key in ("po1", "po2"):
            p = a.MOTORS[key]
            rate = p.stator_resistance_ohm / p.d_inductance_h
            ampl = math.exp(-h * rate)
            b = (1 - ampl) / p.stator_resistance_ohm
            v = 1 + 2j
            i = 0.2 - 0.8j
            for w in (-800, 0, 800):
                r = cmath.exp(-1j * w * h)
                slope = rate + 1j * w
                emf = 1j * w * p.flux_linkage_wb
                conv = (1 - cmath.exp(-slope * h)) / (slope * p.d_inductance_h)
                exact = ampl * r * i + b * r**2 * v - conv * emf
                edq = emf * rate * (1 / r - ampl) / ((1 - ampl) * slope)
                sample = dict(
                    ar=(ampl * r).real,
                    ai=(ampl * r).imag,
                    rr=r.real,
                    ri=r.imag,
                    br=(b * r).real,
                    bi=(b * r).imag,
                    ed=edq.real,
                    eq=edq.imag,
                    vd=v.real,
                    vq=v.imag,
                )
                y = model.step(sample, dict(id0=i.real, iq0=i.imag))["outputs"]
                self.assertLess(abs(complex(y["nd"], y["nq"]) - exact), 1e-12)
                bound = a.native(key, w, i, v * r, hold="stationary", parts=32)
                self.assertLess(abs(exact - bound), 1e-8)
                dq = a.native(key, w, i, v * r, hold="dq", parts=32)
                if w:
                    self.assertGreater(abs(dq - bound), 0.01)
                    printed = edq * (r - ampl) / (1 / r - ampl)
                    self.assertGreater(abs(b * r * (edq - printed)), 0.01)
                else:
                    self.assertEqual(dq, bound)

    def test_pi_uses_old_error_and_feedback_only(self):
        pi = a.model("po-pi")
        state = pi.initial_state
        p = 0.3 + 0.07j
        z = 0.91 - 0.13j
        last = output = 0j
        for e in (1j, 1 - 1j, 0j, -1j):
            step = pi.step(
                dict(de=e.real, qe=e.imag, pr=p.real, pi=p.imag, zr=z.real, zi=z.imag), state
            )
            state = step["state"]
            output += p * (e - z * last)
            last = e
            self.assertLess(abs(output - complex(state["pd"], state["pq"])), 1e-13)

    def test_no_unknown_holds_or_invalid_count(self):
        for kind, n in (("other", 8), ("dq", False), ("stationary", 0), ("dq", 129)):
            with self.assertRaises(ValueError):
                a.native("lo", 100.0, 0j, 0j, hold=kind, parts=n)
