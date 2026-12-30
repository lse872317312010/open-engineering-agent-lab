import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_jansen_fig13_kinematics as m


class JansenFig13(unittest.TestCase):
    def test_native_linear_integral(self):
        values = [-0.1, 0.0, 0.05, 0.1, -0.05]
        ref = m.trapezoid(values, 0.01)
        for n in (1, 2):
            a, count = m.native_integral(values, 0.01, n)
            self.assertAlmostEqual(a, ref, places=15)
            self.assertEqual(count, 4 * n)
        self.assertEqual(m.product([-2.0, -1.0], [-3.0, -2.0]), [2.0, 6.0])
        self.assertFalse(m.overlap([-1.0, 0.0], [1.0, 2.0]))

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.pdf"
            p.write_bytes(b"bad")
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            alias = Path(td) / "alias.json"
            alias.symlink_to(p)
            with self.assertRaises(FileExistsError):
                m.publish(p, alias)
            self.assertEqual(p.read_bytes(), b"bad")

    @unittest.skipUnless(
        os.getenv("OEAL_JANSEN_FIG13_PDF")
        and importlib.util.find_spec("PIL")
        and importlib.util.find_spec("scipy"),
        "exact source and optional raster dependencies absent",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_JANSEN_FIG13_PDF"]))
        tr = r["measured_training"]
        self.assertTrue(tr["training"])
        self.assertEqual(tr["channel"], "measured")
        self.assertLess(r["trained_scale_box_rad_per_pu_s"][1], -390.0)
        self.assertEqual(len(r["held_rows"]), 16)
        for c, expected in (("measured", [7, 2, 1, 6, 0]), ("estimated", [8, 5, 1, 7, 0])):
            rows = [a for a in r["held_rows"] if a["channel"] == c]
            self.assertEqual(len(rows), 8)
            self.assertTrue(
                all(
                    a["time_window_s"][1] < tr["time_window_s"][0] and not a["training"]
                    for a in rows
                )
            )
            keys = (
                "measured_late_calibration",
                "negative_60",
                "positive_60",
                "negative_120",
                "positive_120",
            )
            self.assertEqual(
                [sum(a["predictions"][k]["overlaps_source"] for a in rows) for k in keys], expected
            )
        all_rows = [tr] + r["held_rows"]
        self.assertEqual(sum(sum(a["native_steps"]) for a in all_rows), 1731)
        self.assertLess(max(max(a["native_integral_error_pu_s"]) for a in all_rows), 2e-18)
        self.assertIsNone(r["source_pu_base_rad_s"])
        self.assertIsNone(r["source_direction_convention"])
        self.assertFalse(r["hardware_acceptance"])
