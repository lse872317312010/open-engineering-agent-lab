import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.li_acsmdo_source_load import PDF, pi, run_case, source


class TestLiSourceLoad(unittest.TestCase):
    def test_pi_saturation_and_release(self):
        self.assertEqual(pi(1500, 0), (30, 0, False))
        self.assertEqual(pi(-1500, 0), (-30, 0, False))
        q, z, active = pi(-1, 40)
        self.assertEqual(q, 30)
        self.assertLess(z, 40)
        self.assertTrue(active)
        self.assertEqual(pi(0, 0), (0, 0, True))

    def test_native_local_and_epoch_negative(self):
        a = run_case("combinedhigh", "ACSMDO", 20, steps=40)
        b = run_case("combinedhigh", "ACSMDO", 30, steps=40)
        self.assertEqual(a["plant_midpoints"], 160)
        self.assertLess(a["max_cost_delta_A"], 1e-9)
        self.assertLess(max(a["local_independent_max_abs"]), 1e-3)
        self.assertNotEqual(a["max_current_A"], b["max_current_A"])
        self.assertGreater(a["pi_frozen_ticks"], 0)

    def test_wrong_source_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong source PDF identity"):
                source(p)

    @unittest.skipUnless(os.getenv("LI_ACSMDO_PDF"), "exact local source not supplied")
    def test_actual_source(self):
        self.assertEqual(source(Path(os.environ["LI_ACSMDO_PDF"]))["pdf_sha256"], PDF)
