"""He exact Fig6 identity, structural alias and source/native evidence."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import he_fig6_compensation as m

PDF = os.getenv("OEAL_HE_FIG6_PDF")
RESULT = os.getenv("OEAL_HE_FIG6_RESULT")
RESULT_SHA = "eb32f4d6e58c5facf12f709e3aa2d628d2934d31ddf1f04d51d5e48b2f3c0d7f"


class Fig6Tests(unittest.TestCase):
    def test_sign_projection_and_identifiability(self):
        args = dict(vdc=300.0, T=250e-6, a=5e-6, b=1e-6, D=2.0)
        K = m.coefficient(**args)
        for s in m.SECTORS:
            for half in (0, 1):
                p = m.projected(s, **args, half=half)
                self.assertAlmostEqual(sum(p), 0.0)
                for v, x in zip(p, s, strict=True):
                    self.assertAlmostEqual(v, K * (x - sum(s) / 3))
        for sign in ((1, 1, 1), (1, 0, -1)):
            with self.assertRaises(ValueError):
                m.projected(sign, **args, half=0)
        with self.assertRaises(ValueError):
            m.projected(m.SECTORS[0], **args, half=2)
        with self.assertRaises(ValueError):
            m.coefficient(**dict(args, a=125e-6))

    def test_native_family_and_negative(self):
        n = m.native_families(7.37823275862069)
        self.assertEqual(n["rank"], 1)
        self.assertEqual(n["native_family_holds"], 72)
        self.assertEqual(n["negative_holds"], 24)
        self.assertTrue(all(r["native_max_family_delta_a"] < 1e-12 for r in n["rows"]))
        self.assertTrue(all(r["wrong_aperture_current_delta_a"] > 0.17 for r in n["rows"]))
        self.assertTrue(all(r["native_max_reference_error_a"] < 1e-8 for r in n["rows"]))
        with self.assertRaises(ValueError):
            m.native_families(float("nan"))

    def test_wrong_source_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.check(p)

    @unittest.skipUnless(PDF, "exact source required")
    def test_exact_source(self):
        m.check(PDF)

    @unittest.skipUnless(PDF and importlib.util.find_spec("fitz"), "source and optional PyMuPDF")
    def test_actual_figure(self):
        z = m.intervals_from_image(PDF)
        self.assertEqual(len(z["rows"]), 16)
        self.assertEqual(len(z["coarse_d_axis_visible_step_intervals_s"]), 10)
        self.assertEqual(z["overlaps"][0]["K_magnitude_overlap_v"], [7.0625, 7.69396551724138])
        self.assertFalse(z["source_pwm_period_figure_known"])
        self.assertTrue(min(q[0] for q in z["coarse_d_axis_visible_step_intervals_s"]) > 0.016)

    @unittest.skipUnless(RESULT, "exact local aggregate required")
    def test_actual_aggregate(self):
        raw = Path(RESULT).read_bytes()
        self.assertEqual(m.sha(raw), RESULT_SHA)
        z = json.loads(raw)
        self.assertEqual(z["core_sha256"], m.PINS)
        self.assertEqual(z["code_sha256"], m.sha(Path(m.__file__).read_bytes()))
        self.assertEqual(z["source_sha256"], m.PDF_SHA)
        self.assertFalse(z["full_acceptance"])
        self.assertFalse(z["independent_hardware"])
        self.assertEqual(z["conditional_native"]["native_family_holds"], 72)
        self.assertEqual(z["conditional_native"]["negative_holds"], 24)
