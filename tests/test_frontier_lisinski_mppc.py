"""Source-pinned Lisiński gradient, causality and current-selection regressions."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_lisinski_mppc as m


class LisinskiTests(unittest.TestCase):
    def test_wrong_source_before_model(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "wrong.pdf"
            path.write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "wrong Lisiński"):
                m.run(path)

    def test_epoch_and_normalization(self):
        a = m.source_gradient_audit()
        self.assertEqual(a["cases"], 27)
        e = a["max_errors"]
        for key in (
            "compiler",
            "causal_euler_jac",
            "sequential_jac",
            "normalized_jac",
            "hybrid_causal_jac",
            "hybrid_sequential_jac",
            "native_halving",
        ):
            self.assertLess(e[key], 1e-10)
        self.assertLess(e["sequential_cost_gradient"], 1e-5)
        self.assertGreater(e["causal_vs_printed_cost_gradient"], 200)
        self.assertGreater(e["native_vs_printed_cost_gradient"], 200)
        self.assertGreater(e["normalized_literal_jac"], 0.77)
        self.assertTrue(0.500 < a["native_ratio_min"][0] < a["native_ratio_max"][0] < 0.501)
        self.assertTrue(0.166 < a["native_ratio_min"][1] < a["native_ratio_max"][1] < 0.168)
        self.assertTrue(
            all(
                abs(item["full_eigenvalues"][1] - item["printed_Lf"]) < 1e-12
                for item in a["lipschitz"]
            )
        )

    def test_polynomial_and_voltage_limit(self):
        self.assertAlmostEqual(m.g(0.2), 0.380928)
        self.assertAlmostEqual(m.g(0.78), 97.4973727728)
        self.assertGreater(m.g(-0.78), 108)
        self.assertNotEqual(m.g(0.2), m.g(-0.2))
        opts = m.candidates(np.array((-0.78, 0.78)))
        self.assertEqual(len(opts), 4)
        self.assertTrue(all(np.linalg.norm(o) <= 100.000000001 for o in opts))
        with self.assertRaisesRegex(ValueError, "unconfirmed PVVS"):
            m.pvvs(0.0177, 1.0, "incorrect")


@unittest.skipUnless(os.getenv("OEAL_LISINSKI_PDF"), "actual exact source PDF required")
class LisinskiActualTests(unittest.TestCase):
    def test_actual_native(self):
        r = m.run(Path(os.environ["OEAL_LISINSKI_PDF"]).resolve())
        self.assertEqual(r["source_sha256"], m.PDF_SHA)
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        self.assertEqual(sum(x["ticks"] for x in r["pvvs"]), 7200)
        self.assertTrue(all(x["voltage_norm_max_V"] <= 100.000000001 for x in r["pvvs"]))
        a, b, c = r["pvvs"][:3]
        self.assertEqual(
            (a["voltage_limit_ticks"], b["voltage_limit_ticks"], c["voltage_limit_ticks"]),
            (3, 159, 3),
        )
        self.assertGreater(b["q_rmse_A"], a["q_rmse_A"])
        self.assertEqual(r["source_table5"]["iq_ripple"], [0.6489, 0.4387, 0.6853, 0.8403])
