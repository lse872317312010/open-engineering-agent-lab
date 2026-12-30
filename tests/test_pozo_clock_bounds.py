"""Normalized clock bounds and optional exact local source comparison."""

import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import pozo_clock_bounds as m


class PozoClock(unittest.TestCase):
    def test_phase_quadrant_and_gain(self):
        q = m.frequency(math.pi / 6)
        self.assertAlmostEqual(q["magnitude_squared"], 0.5, places=12)
        self.assertAlmostEqual(q["independent_magnitude_squared"], 0.5, places=12)
        self.assertAlmostEqual(q["phase_deg"], -105.0)
        self.assertAlmostEqual(q["literal_eq30_phase_deg"], -75.0)
        self.assertAlmostEqual(q["delay_ts"], 2.0)
        self.assertAlmostEqual(q["literal_eq30_delay_ts"], 1.0)
        self.assertFalse(q["gain_bound_monotonic"])
        self.assertTrue(q["gain_bound_no_resonance"])
        self.assertGreater(m.frequency(math.pi / 5)["delay_ts"], 2.0)
        self.assertLess(m.frequency(math.pi / 8)["delay_ts"], 2.0)
        self.assertFalse(m.frequency(math.pi / 4)["gain_bound_no_resonance"])

    def test_strict_clock_domain(self):
        q = m.gate(m.MOTORS[1], 100.0, 1.0, 0.01)
        self.assertFalse(q["equality_admitted_by_individual_inequalities"])
        self.assertGreater(q["conservative_integer_hz"], q["eq41_lower_bound_hz"])
        q = m.gate(m.MOTORS[0], 800.0, 1.0, 0.08)
        self.assertTrue(q["equality_admitted_by_individual_inequalities"])
        for bw, f, gamma in (
            (0.0, 1.0, 0.01),
            (100.0, 1.1, 0.01),
            (100.0, 1.0, 0.0),
            (100.0, 1.0, float("nan")),
        ):
            with self.assertRaises(ValueError):
                m.gate(m.MOTORS[0], bw, f, gamma)
        for x in (0.0, float("nan"), math.pi / 3):
            with self.assertRaises(ValueError):
                m.frequency(x)

    def test_normalized_compiler(self):
        m.check_runtime()
        rows = [m.frequency(v * math.pi) for v in (1 / 24, 1 / 12, 1 / 8, 1 / 6, 1 / 5, 1 / 4)]
        r = m.compiled_check(rows)
        self.assertEqual(r["compiled_ticks"], 384)
        self.assertLess(r["max_phasor_error"], 1e-12)

    def test_source_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.pdf"
            p.write_bytes(b"x" * m.PDF_SIZE)
            with self.assertRaisesRegex(ValueError, "digest differs"):
                m.exact_pdf(p)
            alias = Path(tmp) / "alias.pdf"
            alias.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                m.exact_pdf(alias)

    @unittest.skipUnless(
        os.environ.get("OEAL_POZO_PDF")
        and os.environ.get("OEAL_POZO_RESULT")
        and importlib.util.find_spec("fitz"),
        "exact private PDF and vector dependency",
    )
    def test_actual_source_and_report(self):
        r = m.run(Path(os.environ["OEAL_POZO_PDF"]))
        self.assertEqual(m.encode(r), Path(os.environ["OEAL_POZO_RESULT"]).read_bytes())
        self.assertEqual(len(r["fig3"]["rows"]), 78)
        self.assertEqual(sum(x["overlap"] for x in r["fig3"]["rows"]), 78)
        self.assertEqual(
            sum(not x["equality_admitted_by_individual_inequalities"] for x in r["table"]), 20
        )
        self.assertTrue(r["fig3"]["figure2_raster_not_read"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["prior_dynamic_replayed"])
        self.assertAlmostEqual(r["monotonic_clock_ratio"], 13.685533589577489)
        self.assertAlmostEqual(r["monotonic_gain_check"], 0.25)
