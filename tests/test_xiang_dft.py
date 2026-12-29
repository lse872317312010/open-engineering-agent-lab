"""Source and timing gates on the synthetic high-frequency identification port."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import xiang_dft as x
from oeal.algorithm_model import compile_model


class InjectionTests(unittest.TestCase):
    def test_source_and_units(self):
        src = x.source()
        self.assertEqual(src["source_sha256"], x.SHA)
        spec = x.specification(src, 20000, True)
        self.assertEqual(spec["period_s"], 2)
        self.assertEqual(spec["inputs"]["ii"], "A")
        spec["parameters"]["omega"]["unit"] = "1"
        with self.assertRaises(ValueError):
            compile_model(spec, src)
        with self.assertRaises(ValueError):
            x.specification(src, 5000)

    def test_native_window_sign_and_independent_fft(self):
        raw = x.simulate("coherent")
        self.assertEqual(raw.shape, (1000, 7))
        with tempfile.TemporaryDirectory() as folder:
            runs = {}
            result = x._window(Path(folder), "coherent", x.source(), raw, runs)
        self.assertEqual(result["bin"], 20)
        self.assertEqual(runs["coherent_0"]["receipt"]["ticks"], 1000)
        self.assertEqual(runs["coherent_estimate"]["receipt"]["ticks"], 1)
        self.assertLess(result["max_fft_difference"], 1e-10)
        self.assertLess(result["max_native_error_a"], 2e-6)
        self.assertLess(abs(result["r_ohm"] - 2), 1e-6)
        self.assertLess(abs(result["l_h"] - 0.0012), 1e-9)
        self.assertLess(result["positive_sine_l_h"], 0)
        self.assertGreater(result["max_q_voltage_v"], 500)

    def test_no_current_is_not_an_estimate(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            self.assertRaisesRegex(ValueError, "unobservable"),
        ):
            x._window(Path(folder), "coherent", x.source(), np.zeros((1000, 7)), {})

    def test_table_conflicts_are_retained(self):
        rows = x.table_audit()
        self.assertEqual([r["dead_time_us"] for r in rows if not r["r_overlap"]], [0])
        self.assertEqual([r["dead_time_us"] for r in rows if not r["l_overlap"]], [0, 1])
        self.assertLess(rows[0]["r_range_ohm"][1], 1.94)
        self.assertLess(rows[1]["l_range_mh"][1], 1.23)
