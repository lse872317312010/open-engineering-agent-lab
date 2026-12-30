"""Guarded ideal PWM edge regressions; no drive/hardware acceptance."""

import contextlib
import hashlib
import io
import json
import unittest
from unittest.mock import patch

from benchmarks import leggate_pbdtc as model


class LeggatePbdtcTests(unittest.TestCase):
    def test_source_identity_and_separate_models(self):
        self.assertEqual(
            hashlib.sha256(model.SOURCE_TEXT.encode()).hexdigest(), model.SOURCE_SHA256
        )
        digests = set()
        for carrier in model.CARRIERS_HZ:
            for method in model.METHODS[1:]:
                compiled = model._model(carrier, method)
                digests.add(compiled.description["spec_sha256"])
        self.assertEqual(len(digests), 4)

    def test_tcr_physical_edges_with_correct_polarity(self):
        compiled = model._model(4000, "PBDTC_TCR")
        a, b = 70e-6, 180e-6
        for sa in (-1, 1):
            for sb in (-1, 1):
                ca, cb = model._compensate("PBDTC_TCR", compiled, a, b, sa, sb)
                self.assertTrue(model._legal(0, 125e-6, 250e-6, ca, cb))
                aa, bb = model._gate_oracle(ca, cb, sa, sb)
                self.assertAlmostEqual(aa, a, delta=1e-17)
                self.assertAlmostEqual(bb, b, delta=1e-17)

    def test_draft_cr_preserves_width_but_shifts_center(self):
        compiled = model._model(4000, "CR_author_draft")
        a, b = 70e-6, 180e-6
        for sign in (-1, 1):
            ca, cb = model._compensate("CR_author_draft", compiled, a, b, sign, sign)
            aa, bb = model._gate_oracle(ca, cb, sign, sign)
            self.assertAlmostEqual(bb - aa, b - a, delta=1e-17)
            self.assertAlmostEqual((aa + bb - a - b) / 2, model.TD / 2, delta=1e-17)

    def test_fail_closed_guard(self):
        self.assertEqual(model._sign(0.025, 0, 0), 0)
        self.assertFalse(model._stable(0.025, 0.025 + model.TD, 0, 0))
        self.assertFalse(model._legal(0, 0.000125, 0.00025, 0.000001, 0.0002))
        self.assertFalse(model._legal(0, 0.000125, 0.00025, 0.0001245, 0.0001255))
        self.assertFalse(model._legal(0, 0.000125, 0.00025, 0.000130, 0.0002))
        self.assertFalse(model._legal(0, 0.000125, 0.00025, 0.000040, 0.000249))
        for bad in (0, True, float("nan"), -2):
            with self.assertRaises(ValueError):
                model._compensate("none", None, 0.00004, 0.0002, bad, 1)
        with self.assertRaises(ValueError):
            model.run_case(5000, 0.2, 0.17, "PBDTC_TCR", "oracle")

    def test_reload_epoch_counterexample_and_oracle(self):
        oracle = model.run_case(4000, 0.2, 0.17, "PBDTC_TCR", "oracle")
        reload = model.run_case(4000, 0.2, 0.17, "PBDTC_TCR", "reload")
        self.assertEqual(oracle["admitted_pulses"], 1200)
        self.assertEqual(oracle["admitted_pulses"], oracle["exact_edges"])
        self.assertGreater(reload["sample_sign_mismatches"], 0)
        self.assertLess(reload["exact_edges"], reload["admitted_pulses"])
        self.assertAlmostEqual(reload["max_width_error_s"], model.TD, delta=1e-15)
        self.assertEqual(oracle["max_edge_oracle_difference_s"], 0)

    def test_rejected_rows_remain_in_ledger(self):
        import csv

        buf = io.StringIO()
        result = model.run_case(4000, 0.57, 0.17, "PBDTC_TCR", "oracle", writer=csv.writer(buf))
        rows = list(csv.reader(io.StringIO(buf.getvalue())))
        self.assertEqual(len(rows), 1200)
        self.assertEqual(sum(row[-1] == "admitted" for row in rows), result["admitted_pulses"])
        self.assertGreater(result["rejected_pulses"], 0)
        self.assertTrue(all(row[12] == "" for row in rows if row[-1] != "admitted"))

    def test_cli_receipt_tamper_and_stdin_verify(self):
        trace = "x\n"
        receipt = {"trace_sha256": hashlib.sha256(trace.encode()).hexdigest()}
        with patch.object(model, "replay", return_value=(receipt, trace)):
            with (
                patch("sys.stdin", io.StringIO(json.dumps(receipt))),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                self.assertEqual(model.main(["--verify", "-"]), 0)
            self.assertTrue(json.loads(output.getvalue())["verified"])
            with (
                patch("sys.stdin", io.StringIO('{"trace_sha256": "forged"}')),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as raised,
            ):
                model.main(["--verify", "-"])
            self.assertEqual(raised.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
