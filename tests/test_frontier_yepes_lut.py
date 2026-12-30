"""Actual public author-LUT and independent phase-reference gates."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_yepes_lut as mdl

SOURCE_DIR = os.environ.get("OEAL_YEPES_SOURCE_DIR")


class YepesCoreTests(unittest.TestCase):
    def test_harmonic_current_compiler_and_vsd(self):
        comp = mdl.model()
        # Independently calculate a simple signed H1/H3 current at angle zero.
        v = {"w": 100.0}
        for h in mdl.H:
            v.update({f"r{h}": 0.0, f"m{h}": 0.0, f"c{h}": 1.0, f"s{h}": 0.0})
        v.update({"r1": 2.0, "m3": -1.0})
        x = comp.step(v, comp.initial_state)["outputs"]
        self.assertAlmostEqual(x["i"], 2.0)
        self.assertAlmostEqual(x["di"], -300.0)
        _, inductance = mdl.vsd()
        self.assertLess(np.max(np.abs(inductance - inductance.T)), 1e-12)
        with patch.object(mdl, "TEXT", mdl.TEXT + "bad"):
            with self.assertRaisesRegex(ValueError, "typed source transcription differs"):
                mdl.model()

    def test_wrong_source_before_optional_scipy(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "LUTs_data.mat").write_bytes(b"bogus")
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                mdl.source_data(p)

    @unittest.skipUnless(SOURCE_DIR, "exact author files absent")
    def test_actual_raw_file_blob_and_sha(self):
        self.assertEqual(set(mdl.source_bytes(Path(SOURCE_DIR))), set(mdl.PINS))


@unittest.skipUnless(
    SOURCE_DIR and importlib.util.find_spec("scipy"), "actual author files/SciPy absent"
)
class YepesActualDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = mdl.replay(Path(SOURCE_DIR))

    def test_actual_axes_and_padding(self):
        x = self.x
        self.assertEqual(x["map_shape"], [389, 786])
        self.assertEqual(x["valid_nodes"], 217313)
        self.assertEqual(x["invalid_zero_padding"], 88441)
        self.assertEqual(x["valid_zero_rows"], 332)
        self.assertEqual(x["closed_loop_admission"], "blocked")

    def test_source_sampled_vs_stricter_constraint(self):
        a = self.x["source_50_angle_metrics"]
        self.assertEqual(a["nodes"], 217313)
        self.assertLess(a["maxima"]["torque_error_Nm"]["max"], 2e-6)
        for k in ("first_phase_positive_A", "selected_opposite_positive_V", "torque_ripple_Nm"):
            self.assertEqual(a["exceeds_limit_plus_0p001"][k], 0)
        self.assertEqual(a["exceeds_limit_plus_0p001"]["all_phase_abs_A"], 89133)
        self.assertEqual(a["exceeds_limit_plus_0p001"]["all_line_abs_V"], 136663)
        b = self.x["dense_subset_1440_angle_metrics"]
        self.assertEqual(b["nodes"], 2156)
        self.assertEqual(b["exceeds_limit_plus_0p001"]["all_phase_abs_A"], 971)
        self.assertEqual(b["exceeds_limit_plus_0p001"]["all_line_abs_V"], 1202)
        self.assertEqual(b["exceeds_limit_plus_0p001"]["torque_ripple_Nm"], 13)
        self.assertGreater(b["maxima"]["all_line_abs_V"]["max"], 311.0)

    def test_compiler_independent_voltage_and_boundary_negative(self):
        c = self.x["compiler_and_independent_reference"]
        self.assertEqual(c["compiler_probes"], 648)
        self.assertLess(c["compiled_current_vs_independent_max_A"], 1e-12)
        self.assertLess(c["compiled_derivative_vs_independent_max_A_per_s"], 1e-10)
        self.assertLess(c["independent_voltage_max_error_V"], 1e-10)
        b = self.x["partial_cell_interpolation"]
        self.assertEqual(b["partial_cells"], 1507)
        self.assertEqual(b["partial_midpoints_inside_interpolated_envelope"], 386)
        self.assertEqual(b["partial_envelope_midpoints_torque_error_gt_0p001"], 385)
        self.assertAlmostEqual(b["worst_partial_midpoint"]["error_Nm"], 4.85, places=5)
        self.assertLess(b["complete_midpoint_max_abs_torque_error_Nm"], 2e-6)


if __name__ == "__main__":
    unittest.main()
