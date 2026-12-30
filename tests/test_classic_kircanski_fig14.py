import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_kircanski_fig14 as kirc


class KircanskiFig14(unittest.TestCase):
    def test_independent_native(self):
        for f in (2.0, 25.0, 50.0, 100.0):
            self.assertLess(
                abs(
                    kirc.native_restrained_response(f, 1100.0)
                    - kirc.ideal_restrained_response(f, 1100.0)
                ),
                1e-11,
            )

    @unittest.skipUnless(os.environ.get("OEAL_KIRCANSKI_PDF"), "exact authorized source required")
    def test_original(self):
        r = kirc.run(Path(os.environ["OEAL_KIRCANSKI_PDF"]))
        self.assertFalse(r["ideal_second_order_overlap_display"])
        self.assertLess(
            r["ideal_second_order_relative_peak_db_interval"][1],
            r["display_relative_peak_db_interval"][0],
        )
        self.assertEqual(r["native_frequency_response_checks"], 28)
        self.assertLess(r["native_independent_complex_ratio_max_error"], 1e-11)
        self.assertFalse(
            any(x["overlap_source_peak_frequency"] for x in r["conditional_native_cases"])
        )
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_experiment_reproduction"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "wrong.pdf"
            p.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                kirc.run(p)
