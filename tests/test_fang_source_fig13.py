import os
import tempfile
import unittest
from pathlib import Path


class FangFig13Tests(unittest.TestCase):
    def test_wrong_pdf(self):
        from benchmarks.fang_source_fig13 import audit

        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original Fang PDF"):
                audit(wrong)

    @unittest.skipUnless(os.getenv("OEAL_FANG_PDF"), "exact local source absent")
    def test_actual(self):
        from benchmarks.fang_source_fig13 import audit

        r = audit(os.environ["OEAL_FANG_PDF"])
        rows = r["cases"]
        self.assertEqual([a["case"] for a in rows], ["p3_L20", "p1_L20", "p3_L25", "p1_L25"])
        self.assertEqual([a["columns"] for a in rows], [33] * 4)
        self.assertEqual([a["matching_columns"] for a in rows], [20, 31, 13, 28])
        self.assertLess(max(a["native_independent_gap_A"] for a in rows), 1e-10)
        self.assertTrue(all(a["native_physical_radius"] < 1 for a in rows))
        self.assertGreater(rows[2]["source_tail_guaranteed_excursion_A"], 0.34)
        self.assertTrue(
            all(
                a["source_tail_guaranteed_excursion_A"] > 0.19 for a in rows[2]["phase_sensitivity"]
            )
        )
        self.assertLess(rows[2]["native_tail_same_ticks_peak_error_A"], 0.018)
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
