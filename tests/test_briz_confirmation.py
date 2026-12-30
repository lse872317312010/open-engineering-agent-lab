import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.confirm_briz import archived_replay, publish, reviewed
from oeal.briz_confirmation import confirm
from oeal.paper_pipeline import generate_algorithm


class BrizConfirmationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.source = reviewed()

    def test_exact_complex_and_sampled_zero(self):
        report, witnesses, _, rows = confirm(self.model, self.source)
        c = report["checks"]
        self.assertEqual(len(witnesses), 40)
        self.assertEqual(len(rows), 240)
        self.assertTrue(c["exact_bilinear"])
        self.assertLess(c["sequential_max_error_V"], 1e-10)
        self.assertGreater(c["wrong_rotation_sign_integral_max_V"], 0.1)
        self.assertGreater(c["wrong_new_state_output_max_V"], 0.1)
        self.assertGreater(
            c["continuous_vs_discrete_roots"][2]["sampled_zero_pole_difference"], 0.008
        )
        self.assertFalse(report["scope"]["digital_zero_pole_cancellation_confirmed"])

    def test_changed_model_source_rejected(self):
        spec = copy.deepcopy(self.model["specification"])
        next(e for e in spec["equations"] if e["name"] == "zd_next")["expr"] = (
            "zd + period_s*(ki*ed + omega*kp*eq)"
        )
        with self.assertRaises(ValueError):
            confirm(generate_algorithm(spec, self.source), self.source)
        source = copy.deepcopy(self.source)
        source["citation"] = "wrong"
        with self.assertRaises(ValueError):
            confirm(self.model, source)

    @unittest.skipUnless(os.environ.get("OEAL_BRIZ_ARCHIVE"), "operator exact archive not supplied")
    def test_actual_native_archive(self):
        r, rows = archived_replay(self.model, self.source, Path(os.environ["OEAL_BRIZ_ARCHIVE"]))
        self.assertEqual(len(rows), 1001)
        self.assertEqual(r["recorded_active_intervals"], 1000)
        self.assertIsNone(rows[-1][-1])
        self.assertLess(r["generated_command_max_error_V"], 1e-10)
        self.assertLess(r["generated_state_max_error_V"], 1e-10)
        self.assertLess(r["independent_rl_hold_max_error_A"], 1e-7)
        self.assertFalse(r["phase_dip_inside_band"])
        self.assertGreater(
            abs(r["phase_dip_model_A"] - r["phase_dip_source_raster_A"]),
            r["phase_dip_two_pixel_band_A"],
        )

    def test_wrong_pdf_archive_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "source.pdf").write_bytes(b"%PDF-wrong")
            (p / "archive.zip").write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                publish(p / "source.pdf", p / "archive.zip", p / "out")
            self.assertFalse((p / "out").exists())
            with self.assertRaises(ValueError):
                archived_replay(self.model, self.source, p / "archive.zip")
