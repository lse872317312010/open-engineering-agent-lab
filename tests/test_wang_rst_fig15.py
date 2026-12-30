import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wang_rst_fig15 as s


class WangRstFig15Tests(unittest.TestCase):
    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "identity/size"):
                s.verify_source(p)
            p.write_bytes(b"x" * s.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "SHA"):
                s.verify_source(p)
            alias = Path(temp) / "link.pdf"
            alias.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "identity/size"):
                s.verify_source(alias)

    def test_exact_bias_coefficients(self):
        for d in (1, 2):
            a, b, _, t, S, R, T = s.coeff(d, True)
            den = np.polynomial.polynomial.polymul([1, -a], S)
            den[2:4] += b * np.array(R)
            np.testing.assert_allclose(
                den,
                np.polynomial.polynomial.polymul(
                    [1, -t], [1, -3 * s.w.P, 3 * s.w.P**2, -(s.w.P**3)]
                ),
                rtol=0,
                atol=1e-12,
            )
            self.assertNotEqual(s.coeff(d, False)[0], a)
            self.assertAlmostEqual(S[0] + S[1] + S[2] + S[3], 0)
            self.assertGreater(abs(T[0]), 0)
        with self.assertRaises(ValueError):
            s.coeff(3, True)

    def test_native_biased_and_saturation_gate(self):
        r = s.run_case(2, True)
        self.assertEqual(r["ticks"], 1000)
        self.assertEqual(r["clips"], 0)
        self.assertLess(r["full_rational_error_a"], 1e-7)
        self.assertGreater(r["matched_reduced_negative_error_a"], 1.0)
        self.assertGreater(r["max_abs_id_a"], 1.0)
        r = s.run_case(2, True, 235.0)
        self.assertGreater(r["clips"], 0)
        self.assertIsNone(r["full_rational_error_a"])
        self.assertLess(r["max_global_flow_error_a"], 1e-7)
        self.assertLess(r["max_ir_fig8_realization_error_v"], 1e-8)

    @unittest.skipUnless(
        os.environ.get("OEAL_WANG_RST_PDF")
        and shutil.which("pdftoppm")
        and importlib.util.find_spec("PIL"),
        "optional exact source aperture",
    )
    def test_actual_source_aperture(self):
        a = s.figure_apertures(Path(os.environ["OEAL_WANG_RST_PDF"]))
        self.assertEqual(set(a["panels"]), {"14b", "14c", "15a", "15b"})
        for name, p in a["panels"].items():
            self.assertEqual(p["variants"], 9)
            for key, rg in p.items():
                if key == "variants":
                    continue
                wide = a["wide_panels"][name][key]
                self.assertLessEqual(wide[0], rg[0])
                self.assertGreaterEqual(wide[1], rg[1])
        self.assertLess(a["wide_panels"]["15b"]["q_first_delta_a"][1], 6.0)


if __name__ == "__main__":
    unittest.main()
