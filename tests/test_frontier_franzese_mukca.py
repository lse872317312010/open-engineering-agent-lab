"""Portable invariants and optional exact-source replay (no redistributed data)."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_franzese_mukca as f


class FranzeseTests(unittest.TestCase):
    def test_native_transform(self):
        m, s = f.model()
        self.assertEqual(s["source_sha256"], f.TRANSCRIPTION_SHA)
        a = np.eye(4)
        b = np.eye(4)
        a[:3, :3] = f.rpy_rotation([.2, -.3, .4])
        b[:3, :3] = f.rpy_rotation([.3, .5, -.7])
        a[:3, 3] = [.1, .2, .3]
        b[:3, 3] = [-.2, .4, .5]
        np.testing.assert_allclose(f.compose_native(m, a, b), a @ b, atol=1e-14)

    def test_missing_and_tampered_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "source asset"):
                f.verified_assets(d)
            first = Path(d) / next(iter(f.PINS))
            first.parent.mkdir()
            first.write_bytes(b"wrong asset")
            with self.assertRaisesRegex(ValueError, "source bytes differ"):
                f.verified_assets(d)

    def test_translation_gauge_and_scale(self):
        p = [np.array([[0., 0., 0.], [.001, 0., 0.]]),
             np.array([[.05, 0., 0.], [.051, 0., 0.]])]
        a = f.metrics(p)
        b = f.metrics([x + [.1, -.2, .3] for x in p])
        for k, v in a.items():
            self.assertAlmostEqual(v, b[k], places=14)
        scaled = f.metrics([x*.01 for x in p])
        self.assertAlmostEqual(scaled["distance_distortion_m"], .0495, places=12)
        self.assertAlmostEqual(
            scaled["mean_absolute_consistency_m"]/a["mean_absolute_consistency_m"], .01,
        )

    @unittest.skipUnless(os.environ.get("OEAL_FRANZESE_SOURCE"), "operator-local source absent")
    def test_source_replay(self):
        r = f.run(f.verified_assets(os.environ["OEAL_FRANZESE_SOURCE"]))
        self.assertEqual(r["source_recorded_joint_rows"], 199)
        self.assertEqual(r["native_transform_products"], 5060)
        self.assertEqual(r["source_calibrated_saved_FK_rows"], 60)
        self.assertLess(r["native_vs_independent_max_m"], 1e-12)
        self.assertLess(r["saved_source_skip1_coordinate_max_m"], 1e-12)
        self.assertGreater(r["wrong_first_rows_coordinate_max_m"], 1e-4)
        self.assertAlmostEqual(r["source_saved_kpi_MAE_m"], .000221821013678276, places=12)
        self.assertGreater(r["uniformly_scaled_model_metrics"]["distance_distortion_m"], .049)
        self.assertFalse(r["source_optimizer_rerun"])
        self.assertFalse(r["full_paper_acceptance"])
        self.assertFalse(r["hardware_acceptance"])


if __name__ == "__main__":
    unittest.main()
