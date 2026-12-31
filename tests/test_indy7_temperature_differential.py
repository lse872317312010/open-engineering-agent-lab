"""Indy7 exact PDF source scope; native and numerical negatives run without raster extras."""

import importlib.util
import itertools
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import indy7_temperature_differential as m


class Indy7TemperatureTests(unittest.TestCase):
    def test_domain_and_interval(self):
        self.assertEqual(m.magnitude([10, 2, 1], 0), 0)
        self.assertAlmostEqual(m.magnitude([10, 2, 1], 0.5), 10 * (1 - math.exp(-1)))
        self.assertEqual(m.magnitude([10, 2, 1], -0.5), m.magnitude([10, 2, 1], 0.5))
        for a, v in (([0, 2, 1], 1), ([10, -2, 1], 1), ([10, 2, 0], 1), ([10, 2, 1], math.nan)):
            with self.assertRaises(ValueError):
                m.magnitude(a, v)
        with self.assertRaises(ValueError):
            m.coefficient(296.15, [[10, 20], [1, 2], [1, 2]])
        lo, hi = [10, 0.4, 0.7], [20, 2, 1.2]
        for v in (0.5, 1, 2):
            box = m.conservative_magnitude(lo, hi, v)
            for a in itertools.product(*[(x, (x + y) / 2, y) for x, y in zip(lo, hi, strict=True)]):
                self.assertLessEqual(box[0] - 1e-12, m.magnitude(a, v))
                self.assertGreaterEqual(box[1] + 1e-12, m.magnitude(a, v))

    def test_native_scope(self):
        # Fixed teaching case; source-specific numerical comparison is separate.
        fit4 = [[79, 0, 0, 0, 0, 0, 25], [2.1, 0, 0, 0, 0, 0, 0.4], [0.7, 0, 0, 0, 0, 0, 1.1]]
        r = m.native(dict(fit4=fit4))
        self.assertEqual(r["cases"], 84)
        self.assertEqual(r["native_bristle_ticks"], 4200)
        self.assertEqual(r["native_rk4_steps"], 4200)
        self.assertEqual(r["negative_steady_power_cases"]["odd"], 0)
        self.assertGreater(r["negative_steady_power_cases"]["literal"], 0)
        self.assertLess(r["independent_torque_max_Nm"], 1e-10)
        self.assertLess(r["independent_z_max_rad"], 1e-12)
        self.assertLess(r["independent_temperature_delta_speed_max_rad_s"], 1e-10)

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sub = root / "source"
            sub.mkdir()
            source = sub / "source.pdf"
            source.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.validate(source)
            result = root / "result.json"
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(source, result)
                m.publish(source, result, verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(source, result)
                with self.assertRaises(ValueError):
                    m.publish(source, sub / "no.json")
                with self.assertRaises(ValueError):
                    m.publish(source, sub / ".." / "no.json")
                link = root / "link"
                link.symlink_to(result)
                with self.assertRaises(ValueError):
                    m.publish(source, link, verify_only=True)
                with patch.object(m.os, "link", side_effect=OSError("forced")):
                    with self.assertRaises(OSError):
                        m.publish(source, root / "failed.json")
                self.assertFalse((root / "failed.json").exists())
                self.assertFalse(any(p.name.startswith(".indy7-stage-") for p in root.iterdir()))

    @unittest.skipUnless(
        os.getenv("OEAL_INDY7_PDF")
        and importlib.util.find_spec("PIL")
        and importlib.util.find_spec("fitz"),
        "exact PDF and optional source graphics dependencies",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_INDY7_PDF"]))
        s = r["summary"]
        self.assertEqual(s["raster4"]["centers_inside_strict"], 21)
        self.assertEqual(s["raster5"]["centers_inside_strict"], 42)
        self.assertEqual(s["raster5"]["wider_mask_disjoint"], 2)
        self.assertEqual(s["differential_cases"], 36)
        self.assertEqual(s["overlap_count"], [8, 12])
        self.assertEqual(s["conditional_residual_g_negative"], 22)
        self.assertLess(s["source_fit_odd_symmetry_max_Nm"], 0.002)
        self.assertAlmostEqual(s["differential_rmse_Nm"]["odd"], 6.96514286, places=6)
        row = next(x for x in r["differential"] if x["T_C"] == 51 and x["v_rad_s"] == 2)
        self.assertAlmostEqual(row["source_delta_Nm"], -48.61774871, places=6)
        self.assertAlmostEqual(row["odd_delta_Nm"], -59.89302809, places=6)
        self.assertFalse(row["uncertainty_boxes"][0]["overlaps"])
        self.assertFalse(row["uncertainty_boxes"][1]["overlaps"])
        self.assertEqual(r["native"]["negative_steady_power_cases"], {"literal": 18, "odd": 0})
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
