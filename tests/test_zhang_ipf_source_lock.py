"""Source pin, historical lock refusal and bounded current-runtime witnesses."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import zhang_ipf_source_lock as m


class SourceLock(unittest.TestCase):
    def test_historical_guard_remains_refused(self):
        r = m.verify_runtime()
        self.assertTrue(r["old_archive_guard_rejected"])
        self.assertFalse(r["old_archive_revalidated"])
        self.assertNotEqual(r["expected"], r["actual"])

    def test_design_and_port_negatives(self):
        r = m.designs()
        self.assertEqual(len(r["rejected_designs"]), 4)
        self.assertEqual(r["native_aiding_torque_correct"], [3.0, 2.0, -4.0, 3.0])
        self.assertLess(r["reversed_port_counterexample"][-1], 0)
        for q in r["table3"]:
            self.assertAlmostEqual(q["equation_gains"]["kp_nms_per_rad"], 1.5215230518074705)
            self.assertLess(q["coefficient_residual"], 1e-10)
            self.assertGreater(q["literal_table3_residual"], 0.9)

    def test_bad_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.verify_source(p, p)

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_ZHANG_IPF_PDF", "OEAL_ZHANG_IPF_CORRECTION", "OEAL_ZHANG_IPF_RESULT")
        ),
        "exact private sources and result",
    )
    def test_actual_source_lock(self):
        pdf, correction, result = (
            Path(os.environ[k])
            for k in ("OEAL_ZHANG_IPF_PDF", "OEAL_ZHANG_IPF_CORRECTION", "OEAL_ZHANG_IPF_RESULT")
        )
        r = m.run(pdf, correction)
        self.assertEqual(m.encode(r), result.read_bytes())
        self.assertEqual(sum(p["control_ticks"] for p in r["bounded_native_prefixes"]), 726)
        self.assertEqual(
            [p["first_active_indices"]["iq_request_a"] for p in r["bounded_native_prefixes"]],
            [1, 2, 1, 2],
        )
        self.assertEqual(
            r["bounded_native_prefixes"][2]["first_active_indices"]["current_limited"], 50
        )
        self.assertEqual(
            r["bounded_native_prefixes"][3]["first_active_indices"]["voltage_limited"], 620
        )
        self.assertTrue(all(p["no_settling_metric"] for p in r["bounded_native_prefixes"]))
        self.assertFalse(r["full_old_history_rerun"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertTrue(r["original_static_pdf_eq8_missing_s"])
        self.assertTrue(r["separate_correction_applied_in_design"])
        before = m.sha(correction.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "changed.pdf"
            raw = bytearray(correction.read_bytes())
            raw[len(raw) // 2] ^= 1
            p.write_bytes(raw)
            with self.assertRaises(ValueError):
                m.verify_source(pdf, p)
        self.assertEqual(m.sha(correction.read_bytes()), before)
        self.assertEqual(json.loads(result.read_bytes())["runtime_pins"], m.PINS)
