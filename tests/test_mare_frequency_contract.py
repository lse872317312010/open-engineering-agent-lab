"""Exact source-bound normalized frequency metrics and literal sampling-lag counterexamples."""

import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks import mare_frequency_contract as m


class FrequencyContractTests(unittest.TestCase):
    def test_distinct_scope_and_independent_roots(self):
        a = m.crossings("ip_1p3_chart_ratio")
        self.assertAlmostEqual(a["tracking_phase_45_omega_bar"], 0.09373269248011136)
        self.assertAlmostEqual(a["tracking_half_power_omega_bar"], 0.16034520712144987)
        self.assertAlmostEqual(a["open_loop_unity_omega_bar"], 0.11241216793034667)
        self.assertAlmostEqual(a["open_loop_phase_margin_deg"], 73.51060394772432)
        self.assertLess(a["existing_grid_max_crossing_difference"], 1e-7)
        self.assertNotAlmostEqual(a["tracking_magnitude_at_phase_45_db"], -3.0103)
        self.assertIsNone(a["physical_frequency_hz"])
        self.assertTrue(a["source_declared_phase_definition_eligible"])
        self.assertEqual(a["source_operating_point_identity"], "conditional_not_exact_author_case")

    def test_reject_untyped_csv_wrong_scope_and_modified_samples(self):
        with self.assertRaisesRegex(ValueError, "untyped CSV"):
            m.measure(Path("untrusted_frequency.csv"), "tracking_phase_45")
        tr = m.sweep("ip_1p3_chart_ratio", "tracking")
        op = m.sweep("ip_1p3_chart_ratio", "open_loop")
        with self.assertRaisesRegex(ValueError, "open-loop"):
            m.measure(tr, "open_loop_unity")
        with self.assertRaisesRegex(ValueError, "tracking"):
            m.measure(op, "tracking_phase_45")
        for bad in (
            replace(tr, clock="100kHz"),
            replace(tr, axis="frequency_hz"),
            replace(tr, source_sha256="0" * 64),
            replace(tr, response=tr.response * 2),
            replace(tr, omega=tr.omega[::-1]),
            replace(tr, response=np.full(30000, complex(float("nan"), 0))),
        ):
            with self.assertRaises(ValueError):
                m.measure(bad, "tracking_half_power")

    def test_literal_vs_derived_lag_negative(self):
        a = m.lag_checks()
        self.assertAlmostEqual(a["printed_eq10_min_ratio"], 34.06195564952735)
        self.assertGreater(a["printed_eq10_min_ratio"], a["derived_eq12_min_ratio"])
        bad, good = a["rows"][2], a["rows"][-1]
        self.assertTrue(bad["literal_eq17_eligible"])
        self.assertFalse(bad["printed_eq10_within_10deg"])
        self.assertFalse(good["literal_eq17_eligible"])
        self.assertTrue(good["printed_eq10_within_10deg"])
        self.assertLess(a["rows"][0]["filter_magnitude_db"], -0.18)
        self.assertAlmostEqual(
            a["processing_example"]["printed_eq10_deg"]
            - a["processing_example"]["zero_processing_deg"],
            1.8,
        )
        for n in (2, 0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                m.lag(n)


@unittest.skipUnless(os.getenv("OEAL_MARE_SOURCE_PDF"), "exact source PDF required")
class ActualSourceTests(unittest.TestCase):
    def test_exact_publisher_source_and_negative_claims(self):
        pdf = Path(os.environ["OEAL_MARE_SOURCE_PDF"])
        a = m.run(pdf)
        self.assertEqual(a, m.run(pdf))
        self.assertEqual(a["source_pdf_sha256"], m.PDF_SHA)
        self.assertEqual(a["source_conflict"]["printed_page5_gain_bar"], 0.58)
        self.assertGreater(
            a["source_conflict"]["printed_page5_gain_bar"],
            a["source_conflict"]["figure4_gain_axis_upper"],
        )
        c = a["crossings"]
        self.assertGreater(c["text_pair_conditional"]["tracking_phase_45_omega_bar"], 0.4)
        self.assertLess(c["text_pair_conditional"]["open_loop_phase_margin_deg"], 65.0)
        self.assertGreater(
            abs(c["ip_1p3_literal_divide"]["tracking_phase_45_omega_bar"] - 0.0937), 0.05
        )
        self.assertFalse(a["native_closed_loop"])
        self.assertFalse(a["scientific_acceptance"])

    def test_wrong_source_and_alias_reject(self):
        pdf = Path(os.environ["OEAL_MARE_SOURCE_PDF"])
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "source.pdf"
            raw = bytearray(pdf.read_bytes())
            raw[-50] ^= 1
            bad.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "source hash differs"):
                m.run(bad)
            bad.unlink()
            bad.symlink_to(pdf)
            with self.assertRaisesRegex(ValueError, "exact local"):
                m.run(bad)
