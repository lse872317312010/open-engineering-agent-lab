import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import classic_colgate_figure3 as m


class ColgateFigure3Test(unittest.TestCase):
    def test_native(self):
        m.core_guard()
        a = m.native(0.01, 0.035, 0.071, 0.001)
        b = m.native(0.01, 0.035, 0.071, 0.0005)
        self.assertEqual((a["steps"], b["steps"]), (400, 800))
        self.assertLess(b["position_error_rad"], a["position_error_rad"] / 10)

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "source.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())

    def test_extremum_guard_rejects_side_slope(self):
        im = np.full((490, 680), 255, dtype=np.uint8)
        for x in range(390, 411):
            im[100 + (x - 400), x] = 0
        with self.assertRaisesRegex(ValueError, "boundary"):
            m.read_extremum(im, 400, "peak")
        im[:] = 255
        for x in range(390, 411):
            im[100 + abs(x - 400), x] = 0
        p = m.read_extremum(im, 400, "peak")
        self.assertEqual((p["extremum_column_px"], p["extremum_row_px"]), (400, 100))

    @unittest.skipUnless(
        os.getenv("OEAL_COLGATE_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_COLGATE_PDF"]))
        self.assertEqual(
            (r["held_count"], r["held_time_matches"], r["held_position_matches"]), (8, 5, 0)
        )
        self.assertEqual(
            (r["positive_peak_count"], r["negative_trough_count"], r["stable_positive_count"]),
            (6, 5, 6),
        )
        self.assertEqual(
            (r["trough_rows"][1]["extremum_column_px"], r["trough_rows"][1]["extremum_row_px"]),
            (477, 245),
        )
        self.assertEqual(r["trough_rows"][1]["threshold_extremum_rows_px"], [245] * 3)
        self.assertFalse(r["trough_rows"][1]["position_center_in_box"])
        self.assertAlmostEqual(r["calibrated_frequency_Hz"], 14.13043478, places=6)
        self.assertFalse(r["hardware_acceptance"])
