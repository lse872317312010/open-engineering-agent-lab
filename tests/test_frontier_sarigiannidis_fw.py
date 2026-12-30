"""Bounded source-scoped field-weakening fixture, no hardware acceptance."""

import contextlib
import csv
import hashlib
import io
import json
import math
import unittest
from unittest.mock import patch

from benchmarks import frontier_sarigiannidis_fw as fw
from oeal.models.pmsm import MotorParameters


class SarigiannidisFWTests(unittest.TestCase):
    def test_source_identity_and_resistance_variants(self):
        self.assertEqual(fw.source()["source_sha256"], fw.SOURCE_SHA256)
        self.assertEqual(hashlib.sha256(fw.SOURCE_TEXT.encode()).hexdigest(), fw.SOURCE_SHA256)
        self.assertEqual(len(fw._native_identity()), 5)
        self.assertAlmostEqual(fw.RESISTANCES[1] / fw.RESISTANCES[0], 1000)
        self.assertAlmostEqual(fw.KT_RMS, 1.5 * fw.P * fw.PSI * math.sqrt(2))

    def test_allocation_reference_feasibility_and_negative_cases(self):
        w = fw.SPEED_RPM * 2 * math.pi / 60 * fw.P
        v, i = 36 / math.sqrt(3), 40 * math.sqrt(2)
        for sign in (-1, 1):
            bare = fw.allocate("none", 0.04, sign * w, v, i)
            source = fw.allocate("eq29_radial", 0.04, sign * w, v, i)
            full = fw.allocate("full_R", 0.04, sign * w, v, i)
            self.assertGreater(fw._demand(bare, 0.04, sign * w), v)
            self.assertGreater(fw._demand(source, 0.04, sign * w), v)
            self.assertLess(fw._demand(full, 0.04, sign * w), v)
            self.assertLessEqual(math.hypot(*full), 0.985 * i + 1e-10)
            self.assertAlmostEqual(fw._demand(source, 0.04, sign * w), 21.0600538223605)
            self.assertAlmostEqual(fw._demand(full, 0.04, sign * w), 20.47284054546413)
            self.assertLessEqual(full[0], 0)
            self.assertGreater(sign * full[1], 0)

    def test_reject_unsupported_scope(self):
        for value in (0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                fw.allocate("eq29_radial", 0.04, value, 20, 60)
        with self.assertRaises(ValueError):
            fw.allocate("full_R", 0.04, 1570, 1, 0.01)
        with self.assertRaises(ValueError):
            fw.run_case(24, 20, 0.04, 1, "eq29_radial")
        with self.assertRaises(ValueError):
            fw.run_case(36, 20, 0.04, 0, "eq29_radial")
        with self.assertRaises(ValueError):
            fw.allocate("source_feedback", 0.04, 1570, 20, 60)

    def test_independent_exact_reference_both_directions(self):
        for resistance in fw.RESISTANCES:
            motor = MotorParameters(resistance, fw.L, fw.L, fw.PSI, fw.P, 1.0)
            for omega in (-1570.0, 1570.0):
                x = (-10.0, 20.0)
                native = fw.native_at(x, 11.0, -17.0, 0.43, omega, fw.TS, motor)
                exact = fw.exact_stationary(x, 11.0, -17.0, 0.43, omega, resistance, fw.TS)
                self.assertLess(math.hypot(native[0] - exact[0], native[1] - exact[1]), 2e-8)

    def test_native_negative_reference_and_trace_epochs(self):
        stream = io.StringIO()
        result = fw.run_case(36.0, 40.0, 0.04, 1, "eq29_radial", writer=csv.writer(stream))
        full = fw.run_case(36.0, 40.0, 0.04, 1, "full_R")
        rows = list(csv.reader(io.StringIO(stream.getvalue())))
        self.assertEqual(len(rows), 400)
        self.assertTrue(all(len(row) == len(fw.FIELDS) for row in rows))
        self.assertFalse(result["reference_voltage_feasible"])
        self.assertTrue(full["reference_voltage_feasible"])
        self.assertEqual(result["voltage_limited_ticks"], 107)
        self.assertEqual(full["voltage_limited_ticks"], 9)
        self.assertIsNone(result["stop"])
        self.assertEqual(result["tail_samples"], 100)
        self.assertEqual(float(rows[0][6]), 0)
        self.assertEqual(float(rows[0][7]), fw.TS)
        self.assertAlmostEqual(float(rows[-1][7]), 0.025)
        self.assertEqual(rows[-1][-1], "complete_hold")
        self.assertLess(result["max_native_exact_err_a"], 2e-6)

    def test_receipt_tamper_rejected(self):
        trace = "a,b\n1,2\n"
        receipt = {"trace_sha256": hashlib.sha256(trace.encode()).hexdigest()}
        with patch.object(fw, "replay", return_value=(receipt, trace)):
            with (
                patch("sys.stdin", io.StringIO(json.dumps(receipt))),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                self.assertEqual(fw.main(["--verify", "-"]), 0)
            self.assertTrue(json.loads(output.getvalue())["verified"])
            with (
                patch("sys.stdin", io.StringIO('{"trace_sha256":"forged"}')),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as raised,
            ):
                fw.main(["--verify", "-"])
            self.assertEqual(raised.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
