"""Exact source Table4 excitation and rank/clock negatives."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import he_table4_excitation as h

PDF = os.environ.get("OEAL_HE_TABLE4_EXCITATION_PDF")
PAGES = os.environ.get("OEAL_HE_TABLE4_EXCITATION_PAGES")


class HeExcitationGuards(unittest.TestCase):
    def test_analytic_and_independent_derivative(self):
        for w in (0.0, 200.0, 1256.0):
            for dt in (h.H, h.T):
                a = h.jacobian(0.5 + 3j, 10 + 30j, w, dt)
                b = h.central_jacobian(0.5 + 3j, 10 + 30j, w, dt)
                self.assertLess(np.max(abs(a - b)), 1e-8)
        self.assertEqual(h.rank_summary([])["rank"], 0)
        self.assertEqual(h.rank_summary([[1.0, 0, 0], [0, 1.0, 0], [1, 1, 0]])["rank"], 2)
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            h.case(2000, 0.5, h.NOMINAL)
        with self.assertRaisesRegex(ValueError, "positive"):
            h.coefficients(100.0, h.H, [0.0, 0.0055, 0.142])

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            p.write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "exact unlinked"):
                h.source(p, Path(tmp))


@unittest.skipUnless(PDF and PAGES, "operator-local exact He PDF and pinned source pages required")
class HeExcitationActual(unittest.TestCase):
    def test_source_native_and_rank(self):
        r = h.run(Path(PDF), Path(PAGES))
        self.assertEqual(r["source"]["source_intake"]["status"], "accepted")
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["source"]["source_dc_bus_known"])
        self.assertEqual(r["source"]["conditional_injection_hz"], 10)
        self.assertIn("conditional carryover", r["source"]["injection_hz_context"])
        self.assertEqual(r["native_half_holds"], 4800)
        self.assertEqual(len(r["rows"]), 6)
        injected = []
        for row in r["rows"]:
            self.assertLess(row["max_native_reference_error_a"], 1e-7)
            self.assertLess(row["max_relative_jacobian_fd_error_a"], 1e-8)
            self.assertEqual(row["pwm_intervals"], 400)
            e = row["excitation"]
            self.assertEqual(e["dual"]["rank"], 3)
            self.assertGreaterEqual(
                row["gate_accepted_periods"]["H"], row["gate_accepted_periods"]["T"]
            )
            if row["injection_a"]:
                self.assertEqual(e["full"]["rank"], 3)
                injected.append(row)
            else:
                self.assertEqual(e["full"]["rank"], 2)
                self.assertIsNone(e["full"]["relative_condition"])
                self.assertGreater(e["dual"]["relative_condition"], 2000)
        self.assertEqual([x["rpm"] for x in injected], [500, 1500, 3000])
        cond = [x["excitation"]["dual"]["relative_condition"] for x in injected]
        self.assertLess(cond[0], cond[1])
        self.assertLess(cond[1], cond[2])
        self.assertEqual([x["gate_accepted_periods"]["T"] for x in injected], [349, 241, 63])
        self.assertEqual([x["gate_accepted_periods"]["H"] for x in injected], [369, 302, 184])
        self.assertGreater(injected[-1]["table4_prediction_residual"]["dual"]["rms_a"], 0.17)
        self.assertLess(injected[0]["table4_prediction_residual"]["dual"]["rms_a"], 0.02)
