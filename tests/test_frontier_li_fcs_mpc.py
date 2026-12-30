"""Li source-scoped electrical replay tests; no original hardware claims."""

import csv
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_li_fcs_mpc as li


class LiFcsReplayTests(unittest.TestCase):
    def test_local_certificate_and_residual_negative(self):
        result = li.certificate()["channels"]
        for name, lower, rho in [
            ("electrical", 925.0619993027, 0.993053316374),
            ("speed", 992.1009666110, 0.997999565750),
        ]:
            row = result[name]
            self.assertAlmostEqual(row["continuous_coefficient_lower"], lower, places=8)
            self.assertAlmostEqual(row["induced_norm_max"], rho, places=10)
            self.assertLess(row["induced_norm_max"], 1)
            self.assertTrue(row["isolated_component_exceeds_budget"])
            self.assertGreater(
                row["isolated_switch_or_load_increment"],
                row["isolated_increment_budget_at_zero_plant_residual"],
            )
            self.assertLessEqual(row["printed_sector"][0], row["sector_analytic_lower"])
            self.assertGreaterEqual(row["printed_sector"][1], row["sector_analytic_upper"])

    def test_reaching_law_sign_and_vector_ports(self):
        for gain in (li.acg, li.awg):
            self.assertEqual(li.injection(0.0, gain, True), 0.0)
            self.assertLess(li.injection(0.2, gain, True), 0.0)
            self.assertGreater(li.injection(-0.2, gain, True), 0.0)
        np.testing.assert_allclose(li.vectors, li.ref_vectors, rtol=0, atol=1e-10)
        np.testing.assert_allclose(li.vectors[[0, 7]], 0.0, rtol=0, atol=1e-10)

    def test_full_fixture_native_reference_and_negative_cases(self):
        output = li.run()
        result = json.loads(output["result.json"])
        receipt = json.loads(output["receipt.json"])
        self.assertEqual(result["trace_rows"], 32400)
        self.assertEqual(len(result["cases"]), 36)
        self.assertEqual(result["mismatch_improves"], 2)
        self.assertEqual(result["mismatch_worsens"], 6)
        self.assertTrue(
            result["local_certificate"]["channels"]["speed"]["isolated_component_exceeds_budget"]
        )
        self.assertLess(result["max_stationary_exact"], 1e-8)
        self.assertLess(result["max_eq10"], 1e-7)
        self.assertLess(result["max_candidate_cost_ref_error"], 1e-9)
        self.assertIsNone(result["source_pdf_sha256"])
        self.assertFalse(result["hardware_verified"])
        self.assertFalse(result["original_experiment_reproduced"])
        self.assertEqual(result["scientific_acceptance"], "not_evaluated")
        self.assertEqual(result["trace_sha256"], li.digest(output["trace.csv"]))
        self.assertEqual(receipt["artifacts"]["trace.csv"]["sha256"], result["trace_sha256"])
        self.assertEqual(
            receipt["artifacts"]["result.json"]["sha256"], li.digest(output["result.json"])
        )
        previous = {}
        reader = csv.DictReader(io.StringIO(output["trace.csv"].decode()))
        for row in reader:
            key = (row["case"], row["mode"])
            k = int(row["k"])
            if k == 0:
                self.assertEqual(int(row["applied_idx"]), 0)
            else:
                self.assertEqual(int(row["applied_idx"]), previous[key])
            previous[key] = int(row["selected_idx"])
            self.assertTrue(math.isfinite(float(row["local_exact_error"])))
        self.assertEqual(len(previous), 36)
        by_case = {(c["case"], c["mode"]): c for c in result["cases"]}
        self.assertGreater(by_case["combinedlow", "matched_fixed"]["peak"], 60)

    def test_output_guards_and_tamper(self):
        fixture = {"result.json": b"{}", "trace.csv": b"header\n", "receipt.json": b"{}"}
        with tempfile.TemporaryDirectory() as root, patch.object(li, "run", return_value=fixture):
            out = Path(root) / "fresh"
            li.replay(out)
            li.replay(out, verify_only=True)
            with self.assertRaises(ValueError):
                li.replay(out)
            (out / "trace.csv").write_bytes(b"tamper")
            with self.assertRaisesRegex(ValueError, "output differs"):
                li.replay(out, verify_only=True)
            (out / "trace.csv").write_bytes(fixture["trace.csv"])
            (out / "extra").write_text("unexpected")
            with self.assertRaisesRegex(ValueError, "inventory"):
                li.replay(out, verify_only=True)


if __name__ == "__main__":
    unittest.main()
