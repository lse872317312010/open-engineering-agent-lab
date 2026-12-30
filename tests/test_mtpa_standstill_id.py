import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks import mtpa_standstill_id as s


class MtpaStandstillTests(unittest.TestCase):
    def test_polarity_and_two_plateaus(self):
        self.assertEqual([s.dd(x) for x in (-2.0, 0.0, 1.0)], [-4.0, 0.0, 4.0])
        r, v = s.estimate_steady(-1, -2.656, -2, -3.496)
        self.assertAlmostEqual(r, 0.84)
        self.assertAlmostEqual(v, -0.454)
        for args in ((-1, -2.0, 1, 2.0), (-1, -2.0, -1, -2.0), (0, 0.0, 1, 2.0)):
            with self.assertRaises(ValueError):
                s.estimate_steady(*args)

    def test_source_crossing_arithmetic(self):
        r = s.reported_crossing()
        self.assertAlmostEqual(r["branches"]["literal_source_3p14_mh"], 26.2425238145)
        self.assertAlmostEqual(r["branches"]["opposing_signed_mh"], 38.4770995084)
        self.assertNotEqual(r["source_text_injection_a"], r["source_caption_injection_a"])

    def test_native_sine_and_negative_port(self):
        r = s.scenario("sine", "identified", -1)
        self.assertLess(r["max_native_exact_local_a"], 1e-9)
        self.assertAlmostEqual(r["integral_hold_ld_mh"], 26.24, places=7)
        self.assertEqual(len(r["source_downward_zero_windows"]), 4)
        self.assertEqual(r["retained_rows"], 400)
        x = r["source_downward_zero_windows"][0]
        self.assertGreater(abs(x["signed_loaded_corrected_mh"] - 26.24), 5)
        self.assertLess(abs(x["finite_difference_mh"] - 26.24), 0.05)
        self.assertGreater(abs(x["wrong_dd_mh"] - x["signed_loaded_corrected_mh"]), 5)

    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "x.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "size"):
                s.verify_source(p)
            p.write_bytes(b"x" * s.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "SHA"):
                s.verify_source(p)
            linked = Path(temp) / "link.pdf"
            linked.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "size"):
                s.verify_source(linked)

    @unittest.skipUnless(
        os.environ.get("OEAL_MTPA_PDF")
        and shutil.which("pdftoppm")
        and importlib.util.find_spec("PIL"),
        "optional exact source aperture",
    )
    def test_actual_figure8(self):
        a = s.ink_voltage(Path(os.environ["OEAL_MTPA_PDF"]))
        for name, literal, opposing in (("minus1", 0.976, -2.656), ("minus2", 0.136, -3.496)):
            lo, hi = a["plateaus"][name]["range_v"]
            self.assertLess(hi, 0)
            self.assertFalse(lo <= literal <= hi)
            self.assertTrue(lo <= opposing <= hi)


if __name__ == "__main__":
    unittest.main()
