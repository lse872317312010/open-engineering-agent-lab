import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.classic_katz_measured_thermal import (
    AMBIENT,
    RTH,
    TAU,
    contiguous,
    group,
    run,
    thermal,
)


class KatzMeasuredThermalTest(unittest.TestCase):
    def test_missing_author_checkout_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaises(ValueError):
                run(Path(work) / "missing")

    def test_thermal_exact_constant(self):
        t = np.linspace(0.0, 2.0, 101)
        r = thermal(t, np.full(len(t), 20.0))
        expected = AMBIENT + RTH * 20 * (-math.expm1(-2 / TAU))
        self.assertAlmostEqual(r["final_temperature_c"], expected, places=11)
        self.assertAlmostEqual(r["input_energy_j"], 40.0, places=10)
        self.assertLess(r["energy_balance_max_j"], 1e-10)

    def test_duplicate_groups_no_map_extrapolation(self):
        raw = np.array(
            [
                [0, 1, 1, 10, 1, 0],
                [0, 2, 1, 10, 2, 1],
                [0.01, 1, 1, 10, 1, 0],
                [0.02, 1, 1, 10, 1, 0],
                [0.03, 1, 1, 10, 1, 0],
            ]
        )
        ok = np.array([True, False, True, True, True])
        maps = np.array([[10, 9], [np.nan, np.nan], [10, 9], [10, 9], [10, 9]])
        t, data, valid, counts = group(raw, ok, maps, "mean")
        self.assertEqual(counts.tolist(), [2, 1, 1, 1])
        self.assertEqual(valid.tolist(), [False, True, True, True])
        self.assertAlmostEqual(data[0, 2], 13.5)
        self.assertTrue(np.isnan(data[0, 4]))
        self.assertEqual(contiguous(valid), [(1, 4)])
        self.assertEqual(len(t), 4)

    @unittest.skipUnless(
        os.getenv("OEAL_KATZ_AUTHOR_REPO") and importlib.util.find_spec("scipy"),
        "exact author checkout and SciPy required",
    )
    def test_original_author_log_matrix(self):
        r = run(os.environ["OEAL_KATZ_AUTHOR_REPO"])
        self.assertEqual(r["raw_total_rows"], 67320)
        self.assertEqual(r["time_reset_first_row_1indexed"], 33589)
        self.assertEqual(r["duplicate_timestamp_rows"], 25684)
        self.assertEqual(r["original_row_negative_net_loss_count"], 4458)
        self.assertEqual(r["native_thermal_intervals"], 459400)
        self.assertFalse(r["exact_thesis_pdf_supplied_this_run"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertLess(r["map_interpolation_max_w"], 1e-10)
        self.assertEqual(len(r["rows"]), 4)
        a, b = r["rows"][0], r["rows"][2]
        self.assertAlmostEqual(a["map_valid_duration_s"], 243.92)
        self.assertAlmostEqual(b["map_valid_duration_s"], 213.764)
        self.assertGreater(
            a["compared_segment_energy_j"]["raw_signed"], a["compared_segment_energy_j"]["map_loss"]
        )
        self.assertLess(
            b["compared_segment_energy_j"]["raw_signed"], b["compared_segment_energy_j"]["map_loss"]
        )
        self.assertGreater(a["raw_signed"]["peak_temperature_c"], 200)
        self.assertGreater(b["raw_signed"]["peak_temperature_c"], 250)
        for row in r["rows"]:
            self.assertLess(row["raw_signed"]["native_exact_max_k"], 1e-8)
            self.assertLess(row["comparison_native_exact_max_k"], 1e-8)
            self.assertLess(row["comparison_energy_balance_max_j"], 1e-7)
            self.assertGreater(
                row["raw_nonnegative"]["input_energy_j"], row["raw_signed"]["input_energy_j"]
            )
