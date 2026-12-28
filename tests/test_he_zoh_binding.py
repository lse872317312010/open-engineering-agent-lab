"""Offline tests of the independent He component and unchanged admission gate."""

import copy
import math
import tempfile
import unittest
from pathlib import Path

from benchmarks.he_zoh_binding import CITATION, SOURCE, T, coefficients, probe, project, sample
from oeal.agent_tools import record_ledger_object
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source


class HeZohBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
        cls.model, cls.sequence, cls.record = probe(cls.source)

    def test_component(self):
        self.assertEqual(len(self.record["trace"]["samples"]), 81)
        self.assertEqual(self.record["status"], "component_checks_passed")
        self.assertLess(self.record["metrics"]["native_error_a"], 1e-9)
        self.assertLess(self.record["metrics"]["composition_error_a"], 1e-12)
        self.assertEqual(self.record["metrics"]["replay_error_a"], 0)

    def test_preserved_negatives(self):
        self.assertGreater(self.record["metrics"]["printed_composition_error_a"], 1e-3)
        self.assertGreater(self.record["metrics"]["printed_sign_error_a"], 1)
        self.assertLess(min(row[-1] for row in self.record["trace"]["samples"]), 0)

    def test_domain(self):
        for w, h in [(1e8, T), (float("nan"), T), (0, T * 2)]:
            with self.assertRaises(ValueError):
                coefficients(w, h)

    def test_standstill_has_no_emf_sign_gap(self):
        trace = self.record["trace"]
        row = dict(zip(trace["columns"], trace["samples"][40], strict=True))
        self.assertEqual(row["omega_rad_s"], 0)
        self.assertEqual(row["printed_sign_error_a"], 0)

    def test_printed_rows_against_real_matrices(self):
        # Eqs. 2, 4–7, independent of the complex integral implementation.
        trace = self.record["trace"]
        sigma, inductance, psi = -.64 / .0055, .0055, .142
        decay = math.exp(sigma * T)

        def entries(x):
            c, s = math.cos(x * T), math.sin(x * T)
            den = inductance * (sigma**2 + x**2)
            return ((decay * (sigma * c + x * s) - sigma) / den,
                    (decay * (sigma * s - x * c) + x) / den)

        for rpm in (-4000, -2000, 0, 2000, 4000):
            row = dict(zip(trace["columns"], trace["samples"][40 + rpm // 100], strict=True))
            w = 4 * rpm * math.tau / 60
            cs, sn = math.cos(w * T), math.sin(w * T)
            m11, m12 = entries(2 * w)
            f11, f12 = (psi * a for a in entries(w))
            di, qi = cs + 2 * sn, 2 * cs - sn
            d4 = decay * di + 10 * m11 - w * f12
            q4 = decay * qi - 10 * m12 - w * f11
            delta_d = 10 * (m11 - T / inductance) + w * f12
            delta_q = -10 * m12 + w * (f11 - psi * T / inductance)
            d67 = di + delta_d + T * (sigma * di + 10 / inductance)
            q67 = qi + delta_q + T * (sigma * qi + w * psi / inductance)
            for name, expected in (
                ("printed_eq4_d_a", d4), ("printed_eq4_q_a", q4),
                ("printed_eq67_d_a", d67), ("printed_eq67_q_a", q67),
                ("printed_regression_gap_a", math.hypot(d67 - d4, q67 - q4)),
                ("printed_sign_error_a", 2 * abs(w) * math.hypot(f11, f12)),
                ("printed_taylor_error_a", (decay - 1 - sigma * T) * math.sqrt(5)),
                ("signed_gate_a", math.sqrt(5) * sn),
            ):
                self.assertAlmostEqual(row[name], expected, places=11, msg=(rpm, name))
            if not rpm:
                self.assertEqual(row["printed_sign_error_a"], 0)
                self.assertGreater(row["printed_regression_gap_a"], 0)
                self.assertLess(row["printed_input_error_a"], 1e-14)
            elif rpm == 2000:
                self.assertAlmostEqual(row["printed_input_error_a"], .003299, places=6)

    def test_zero_speed(self):
        z = sample(1 + 2j, 10 + 0j, 0, T)
        self.assertAlmostEqual(z["Bi"], 0)
        self.assertEqual(z["Ci"], 0)
        self.assertAlmostEqual(z["Br"], (1 - math.exp(-.64 * T / .0055)) / .64)

    def test_existing_confirmation_rejects(self):
        self.assertEqual(self.record["closed_loop_admission"], "blocked")
        self.assertEqual(self.record["scientific_acceptance"], "not_evaluated")
        with self.assertRaises(ValueError):
            confirm_generated(self.model, self.source)
        with self.assertRaises(ValueError):
            confirm_generated(self.model, self.source, profile="he-zoh-corrected")

    def test_generated_tamper_rejects(self):
        model = copy.deepcopy(self.model)
        model["scientific_acceptance"] = "passed"
        with self.assertRaises(ValueError):
            run_generated(model, self.source, self.sequence)
        spec = copy.deepcopy(self.model["specification"])
        spec["equations"][0]["anchor"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            generate_algorithm(spec, self.source)

    def test_view_ledger_rejects_modified_result(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = Path(root)
            digest = record_ledger_object(ledger, self.record)
            view = project(ledger, self.record)
            self.assertEqual(digest, view["ledger_object_sha256"])
            bad = copy.deepcopy(self.record)
            bad["metrics"]["native_error_a"] = 1
            with self.assertRaises(ValueError):
                project(ledger, bad)


if __name__ == "__main__":
    unittest.main()
