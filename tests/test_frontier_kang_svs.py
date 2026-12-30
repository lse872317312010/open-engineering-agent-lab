"""Scoped exact source and nonideal static constraint evidence."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_kang_svs as s


class KangSVSTests(unittest.TestCase):
    def test_source_endpoint_and_no_mtpv(self):
        for m, expected in zip(s.MODELS, s.ENDPOINT_TABLE, strict=True):
            e = s.endpoints(m)
            for actual, published in zip(e, expected, strict=True):
                self.assertAlmostEqual(actual, published, places=4)
        m = s.MODELS[2]
        e = s.endpoints(m)
        self.assertEqual(e[-1], 0)
        self.assertEqual(s.anchors(m, 0.0, e), (0.0, -m.im))

    def test_true_empty_torque_and_underestimated_voltage(self):
        m = s.MODELS[0]
        self.assertFalse(s.exact_intervals(m, 4.5, 500, m.vm))
        self.assertIsNone(
            s.project(m, *s.candidate(m, 4.5, 500, m.vm, False, s.endpoints(m))[:2], 4.5, 500, m.vm)
        )

    def test_wrong_source_bytes_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "source.pdf").write_bytes(b"%PDF-fake")
            with self.assertRaisesRegex(ValueError, "source hash"):
                s.source(root)

    @unittest.skipUnless(os.getenv("OEAL_KANG_SVS_SOURCE"), "exact local publisher assets required")
    def test_actual_source_run_and_exact_receipt(self):
        root = Path(os.environ["OEAL_KANG_SVS_SOURCE"])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            s.run(root, out)
            s.run(root, out, True)
            result = json.loads((out / "result.json").read_bytes())
            self.assertEqual(result["table_rounding_matches"], 32)
            self.assertEqual(result["table_cells"], 54)
            self.assertEqual(result["compiled_samples"], 1098)
            self.assertEqual(result["native_model_a_equilibrium_points"], 366)
            self.assertLess(result["compiled_max_error"], 1e-10)
            self.assertLess(result["native_model_a_equilibrium_max_derivative"], 1e-9)
            self.assertAlmostEqual(result["table_rms_case_mean"], 0.8040603685760038)
            self.assertEqual(result["raw_infeasible_projected"], 16)
            self.assertEqual(
                sum(
                    row.get("voltage_violation", False)
                    for row in result["lq_underestimated_static"]
                ),
                2,
            )
            self.assertEqual(
                sum(
                    row.get("status") == "estimated_projection_empty"
                    for row in result["lq_underestimated_static"]
                ),
                1,
            )
            self.assertFalse(result["scientific_acceptance"])
            self.assertFalse(result["hardware_verified"])
            self.assertFalse(result["author_dynamics_reproduced"])
            trace = out / "trace.csv"
            self.assertEqual(len(trace.read_text().splitlines()), 1099)
            trace.write_bytes(trace.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "replay differs"):
                s.run(root, out, True)
