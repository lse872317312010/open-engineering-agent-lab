"""Guard/provenance tests and optional exact author archive replay."""

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_bacha_inverter_data as b


class TestBachaInverterData(unittest.TestCase):
    def test_guard_adc(self):
        b.guard_adc([512] * 8)
        for bad in (math.nan, math.inf, -1, 1024, 512.5, 0, 1023):
            v = [512] * 8
            v[4] = bad
            with self.assertRaises(ValueError):
                b.guard_adc(v)

    def test_archive_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "altered.zip"
            p.write_bytes(b"not the dataset archive")
            with self.assertRaisesRegex(ValueError, "identity"):
                b.source_bytes(p)
            link = Path(temp) / "link"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "regular"):
                b.source_bytes(link)

    def test_ratio_guard_and_model(self):
        base, ratio, spread = b.build_models()
        self.assertIsNone(b.ratio_or_none(ratio, 1.0, 0.0))
        self.assertEqual(b.ratio_or_none(ratio, 2.0, -1.0), -2)
        with self.assertRaises(ValueError):
            b.ratio_or_none(ratio, math.nan, 1.0)
        a = np.array([[532, 388, 507, 506, 515, 504, 495, 510]], dtype=float)
        c, _ = b.native_features(a, base, ratio, spread)
        ref = b.independent_features(a)
        for k in c:
            b.compare(c[k], ref[k], k)

    def test_nonfinite_comparison_and_numeric_mismatch(self):
        with self.assertRaisesRegex(ValueError, "domain"):
            b.compare(np.array([1.0, math.nan]), np.array([1.0, 2.0]), "domain")
        with self.assertRaisesRegex(ValueError, "Numerical"):
            b.compare(np.array([1.0]), np.array([2.0]), "delta")

    def test_atomic_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            with patch.object(b, "render", side_effect=ValueError("failure")):
                with self.assertRaisesRegex(ValueError, "failure"):
                    b.run(root/"archive", out)
            self.assertFalse(out.exists())
            with patch.object(b, "render", return_value={"ok": True}):
                b.run(root/"archive", out)
                b.run(root/"archive", out, verify_only=True)
                (out/"result.json").write_bytes(b"tampered")
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    b.run(root/"archive", out, verify_only=True)

    @unittest.skipUnless(os.environ.get("OEAL_BACHA_ARCHIVE"), "exact author archive absent")
    def test_actual_optional(self):
        r = b.render(Path(os.environ["OEAL_BACHA_ARCHIVE"]))
        self.assertEqual(r["rows"], 10892)
        self.assertTrue(r["table4_rounded_summary_matches"])
        self.assertEqual(r["physical_scope"]["negative_dc_voltage_rows"], 10856)
        self.assertEqual(r["invalid_ratio_rows"]["Current_Imbalance"], 21)
        self.assertEqual(r["original_acquisition_timestamps"]["F6"]["duplicate_intervals"], 37)
        self.assertEqual(r["original_acquisition_timestamps"]["F6"]["max_interval_ms"], 3921)
        self.assertEqual(r["time_features"]["VDC"]["cross_class_moving_average_rows"], 72)
        self.assertFalse(r["native_dynamic_simulation_verified"])
        self.assertFalse(r["independent_hardware_verified"])


if __name__ == "__main__":
    unittest.main()
