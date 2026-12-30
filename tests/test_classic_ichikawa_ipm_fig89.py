import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_ichikawa_ipm_fig89 as m

SOURCE = os.environ.get("OEAL_ICHIKAWA_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class IchikawaIPMFig89Test(unittest.TestCase):
    def test_actual_condition_native_and_invariants(self):
        # Reviewed source-display median conditions, not measured motor parameters.
        r0, r1 = 0.2640845070422535, 1.0804195804195804
        ld, lq = 0.005664335664335664, 0.01437062937062937
        self.assertLess(max(v["error"] for v in m.recovery(r1, ld, lq)), 1e-12)
        n = m.native_equivalence(r0, r1, ld, lq)
        self.assertLess(n["independent_affine_error_A"], 1e-8)
        gaps = n["max_trajectory_difference_A"]
        self.assertLess(gaps["instantaneous_drop"], 1e-12)
        self.assertGreater(gaps["sample_held_drop"], 0.001)
        self.assertGreater(gaps["unmodeled_drop_omitted"], 2.0)
        self.assertEqual(n["first_current_guard_tick"], {"unmodeled_drop_omitted": 70})
        self.assertEqual(n["ticks_by_branch"]["effective"], 600)
        with self.assertRaises(ValueError):
            m.native_equivalence(r1, r0, ld, lq)
        with self.assertRaises(ValueError):
            m.recovery(r1, lq, ld)

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact source PDF and optional PyMuPDF required")
    def test_exact_source_display(self):
        r = m.build(SOURCE)
        wide = r["wide_parameter_comparisons"]
        self.assertFalse(wide["R_ohm"]["overlap"])
        self.assertFalse(wide["Lq_mH"]["overlap"])
        self.assertTrue(wide["Ld_mH"]["overlap"])
        self.assertEqual(
            r["conditional_native"]["first_current_guard_tick"], {"unmodeled_drop_omitted": 70}
        )
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact source PDF and optional PyMuPDF required")
    def test_original_source_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            data = bytearray(Path(SOURCE).read_bytes())
            data[len(data) // 2] ^= 1
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                m.source_plateaus(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.source_plateaus(p)
