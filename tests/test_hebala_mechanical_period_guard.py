import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import hebala_mechanical_period_guard as bench


class HebalaPeriodTests(unittest.TestCase):
    def test_interval_minimax(self):
        self.assertEqual(bench.periodic_minimax_necessary(0., 6.), 3.)
        self.assertEqual(bench.periodic_minimax_necessary(1., 6.), 2.5)
        self.assertEqual(bench.periodic_minimax_necessary(1., .5), 0.)
        self.assertEqual(bench.periodic_minimax_necessary(1., -2.), 0.)
        for first, later in ((-1., 6.), (math.nan, 6.), (1., math.inf)):
            with self.assertRaisesRegex(ValueError, "invalid"):
                bench.periodic_minimax_necessary(first, later)

    def test_wrong_pdf_and_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bad.pdf"
            p.write_bytes(b"not PDF")
            with self.assertRaisesRegex(ValueError, "identity"):
                bench.source_image(p)
            linked = Path(d)/"linked.pdf"
            linked.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "identity"):
                bench.source_image(linked)

    @unittest.skipUnless(os.getenv("OEAL_HEBALA_SOURCE_PDF"), "authorized local source absent")
    def test_exact_source(self):
        result = bench.run(os.environ["OEAL_HEBALA_SOURCE_PDF"])
        self.assertFalse(result["source_data_bytes_available"])
        self.assertFalse(result["native_dynamic_model_confirmation"])
        self.assertFalse(result["hardware_acceptance"])
        v = result["source_display_necessary_bounds"]
        self.assertAlmostEqual(v["voltage"]["conservative_necessary_bound"], 2.8699421965317917)
        self.assertAlmostEqual(v["torque"]["conservative_necessary_bound"], 1.0331632653061225)
        for signal in v.values():
            self.assertEqual(len(signal["variants"]), 6)
            for row in signal["variants"]:
                self.assertGreaterEqual(row["same_phase_guard_mech_deg"][0], 10)
                self.assertLessEqual(row["same_phase_guard_mech_deg"][1], 70)


if __name__ == "__main__":
    unittest.main()
