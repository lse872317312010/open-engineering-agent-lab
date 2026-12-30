import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_hu_mfpdsc as h


class HuTests(unittest.TestCase):
    def test_compiler(self):
        a=h.compiler_checks(h.model())
        self.assertEqual(a["probes"],27)
        self.assertLess(a["max_error"],1e-14)
        self.assertAlmostEqual(a["max_endpoint_minus_hold"],1.)

    def test_wrong_pdf_predecoder(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Hu"):
                h.display(p)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"optional numpy poles")
    def test_scalar_and_hidden_state(self):
        r=h.scalar_poles()
        row=next(x for x in r["cases"] if x["k"]==2.5)
        self.assertAlmostEqual(row["source_radius"],.25)
        self.assertTrue(row["source_strict"])
        self.assertGreater(row["actual_delay_radius"],1.)
        self.assertFalse(row["delay_strict"])
        self.assertGreater(r["hidden_current_ideal_hold_radius"],1.47)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"optional native numpy")
    def test_native_conditional(self):
        rows=h.native(h.model())
        self.assertEqual(len(rows),6)
        self.assertEqual(sum(x["accepted_holds"] for x in rows),143)
        self.assertEqual(sum(x["native_substeps"] for x in rows),1144)
        for a in rows:
            self.assertGreater(a["physical_augmented_radius"],1.45)
            self.assertLess(a["matrix_max_abs_error"],1e-8)
            self.assertLess(a["max_same_hold_reference_error"],2e-8)
            self.assertEqual(a["accepted_holds"],a["rejected_prefix_at"])
            self.assertFalse(a["source_gain_confirmed"])
        with self.assertRaises(ValueError):
            h.plant(0.)

    @unittest.skipUnless(os.getenv("OEAL_HU_MFPDSC_PDF") and
                         importlib.util.find_spec("fitz") and importlib.util.find_spec("numpy"),
                         "exact operator-local PDF and decoder")
    def test_actual_display(self):
        a=h.display(Path(os.environ["OEAL_HU_MFPDSC_PDF"]))
        self.assertEqual(len(a["troughs"]),3)
        self.assertTrue(all(x["printed_overlap"] for x in a["troughs"]))
        self.assertEqual(a["bar_overlap_count"],24)
        self.assertEqual(a["narrative_half_mfpdsc_iq_change_pct"],4.7)
        self.assertEqual(a["displayed_half_mfpdsc_iq_change_pct"],7.8)
