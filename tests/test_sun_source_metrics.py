"""Sun user-authorized source metric and geometry-scope checks."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import sun_source_metrics as p


class SunSourceMetricsTests(unittest.TestCase):
    def test_source_printed_metric_scope(self):
        r = p.arithmetic()
        self.assertEqual(len(r["source_harmonic_labels"]), 20)
        self.assertTrue(r["source_fig7_fig8_all_fft_labels_equal"])
        self.assertEqual(r["source_load_step_fig8_minus_fig7_thd_pp"], [0.0] * 4)
        self.assertEqual(r["source_table3_prose_mpcc_200_iq_error_A"], 0.0179)
        self.assertEqual(r["source_table3_printed_mpcc_200_iq_error_A"], 0.1179)
        self.assertEqual(
            r["source_table3"][1]["proposed_minus_eso_A"], [-0.4473, 0.239, -0.0295, 0.0091]
        )
        self.assertEqual(
            r["source_proposed_minus_eso_thd_pp_h5_h7_mag"][-1]["proposed_minus_eso"],
            [-0.71, -0.0321, 0.0848],
        )
        self.assertEqual(r["source_compute_share_percent"], [32.7, 38.5, 34.2, 34.4])

    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            q = Path(d).resolve() / "result.json"
            p.publish(q, b"original", False)
            p.publish(q, b"original", True)
            with self.assertRaises(ValueError):
                p.publish(q, b"new", False)
            with self.assertRaises(ValueError):
                p.publish(q, b"new", True)
            self.assertEqual(q.read_bytes(), b"original")
            link = q.with_name("link.json")
            link.symlink_to(q)
            with self.assertRaises(ValueError):
                p.publish(link, b"new", False)

    @unittest.skipUnless(os.getenv("OEAL_SUN_PDF"), "authorized source absent")
    def test_exact_source_bytes(self):
        src = Path(os.environ["OEAL_SUN_PDF"])
        raw = p.source(src)
        with self.assertRaises(ValueError):
            p.publish(src, b"new", False)
        with tempfile.TemporaryDirectory() as d:
            q = Path(d).resolve() / "bad.pdf"
            q.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaises(ValueError):
                p.source(q)
            q.unlink()
            q.symlink_to(src.absolute())
            with self.assertRaises(ValueError):
                p.source(q)

    @unittest.skipUnless(os.getenv("OEAL_SUN_PDF"), "authorized source absent")
    @unittest.skipUnless(importlib.util.find_spec("fitz"), "optional PyMuPDF absent")
    def test_source_actual_figure_identity(self):
        r = p.audit(os.environ["OEAL_SUN_PDF"])
        self.assertEqual(r["source_fig8_internal_repeat_paths"], 4)
        a = r["source_fig7_fig8_phase_path_pairs"]
        self.assertEqual([v["fig7_vertices"] for v in a], [8016, 8060, 8056, 7869])
        self.assertEqual([v["fig8_vertices"] for v in a], [8016, 8060, 8056, 7868])
        self.assertTrue(all(v["within_0p002_pt"] for v in a))
        self.assertEqual(a[-1]["omitted_fig7_vertex"], 2338)
        self.assertLess(a[-1]["omitted_vertex_distance_to_line_pt"], 1e-6)
        for name in (
            "source_fig7_fig8_independent_acquisitions_established",
            "source_harmonic_mag_units_known",
            "source_fft_aperture_known",
            "author_fft_replay",
            "hardware_acceptance",
            "full_paper_acceptance",
        ):
            self.assertFalse(r[name])
        self.assertTrue(r["source_fig11_12_caption_experiment_prose_simulation"])
        self.assertEqual(r["source_raw_measurement_rows"], 0)
