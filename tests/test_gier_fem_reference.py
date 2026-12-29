"""FEM comparison tests; exact publisher sources are explicit optional inputs."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.gier_fem_reference import col, load_maps, lookup, probe


class GierFEMTest(unittest.TestCase):
    def test_interpolation_axis_and_no_extrapolation(self):
        axis = np.arange(-280, 281, 10)
        a = axis[:, None]*2 + axis[None, :]*3
        self.assertEqual(lookup(a, -50., 40.), 20.)
        self.assertAlmostEqual(lookup(a, -53., 42.5), 21.5)
        self.assertEqual(lookup(a, 280., 280.), 1400.)
        for cur in ((280.001, 0), (0, -281), (float("nan"), 0)):
            with self.assertRaisesRegex(ValueError, "outside FEM"):
                lookup(a, *cur)
        self.assertEqual(col(4), "D")
        self.assertEqual(col(60), "BH")

    def test_reject_changed_source(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "invalid.zip"
            path.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "unexpected FEM supplement"):
                load_maps(path)

    def test_static_evidence_verifier_rejects_forged_properties(self):
        from benchmarks.ab8_gier_flux_differential import cell_audit, verify_static_cells
        from benchmarks.gier_fem_reference import AXIS

        # Distinct, non-reciprocal flux and differential-L surfaces exercise the
        # verifier without author assets or a second dynamic simulation.
        d, q = np.meshgrid(AXIS, AXIS, indexing="ij")
        pd = .075 + .000617*d + 1e-7*d*q
        pq = .001221*q + 2e-7*d*q
        maps = dict(FluxD=pd, FluxQ=pq, Ldd=np.full(d.shape, .0006),
                    Lqq=np.full(d.shape, .0012), Trq=6*(pd*q-pq*d))
        maps["Ldq,Lqd"] = np.full(d.shape, .00002)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            receipt = cell_audit(maps, p)
            points = np.loadtxt(p / "cell_points.csv", delimiter=",", skiprows=1)
            loops = np.loadtxt(p / "cell_loops.csv", delimiter=",", skiprows=1)
            verify_static_cells(maps, points, loops, receipt)

        for label in ("all_zero_properties", "duplicate_point", "false_loop_drift",
                      "false_summary", "false_wide_path"):
            static_rows, loop_rows, reported = points.copy(), loops.copy(), copy.deepcopy(receipt)
            if label == "all_zero_properties":
                static_rows[:, 2:] = 0.
            elif label == "duplicate_point":
                static_rows[1] = static_rows[0]
            elif label == "false_loop_drift":
                loop_rows[0, -1] += 1e-3
            elif label == "false_summary":
                reported["jacobian_cross_reciprocity_h"]["max"] = 0.
            else:
                reported["wide_paths"][0]["integral_l_path_difference_wb"][0] += .001
            with self.subTest(label=label), self.assertRaises(AssertionError):
                verify_static_cells(maps, static_rows, loop_rows, reported)

    @unittest.skipUnless(os.environ.get("OEAL_GIERCZYNSKI_FEM_SUPPLEMENT")
                         and os.environ.get("OEAL_GIERCZYNSKI_SUPPLEMENT"),
                         "requires two exact public publisher supplements")
    def test_both_author_sources(self):
        result = probe(Path(os.environ["OEAL_GIERCZYNSKI_FEM_SUPPLEMENT"]),
                       Path(os.environ["OEAL_GIERCZYNSKI_SUPPLEMENT"]))
        m = result["metrics"]
        self.assertEqual(result["experimental_rows"], 2084)
        self.assertAlmostEqual(m["FluxD_error_wb"]["disk_max_percent"], 11.5411166584)
        self.assertAlmostEqual(m["FluxQ_error_wb"]["disk_max_percent"], 11.1251422538)
        self.assertEqual(m["measured_above_2_5_percent_count"], 1)
        self.assertEqual(m["measured_disk"]["count"], 2057)
        self.assertEqual(m["nominal_disk"]["count"], 2064)
        self.assertEqual(m["max_measured_source_row"]["row"], 223)
        self.assertLess(m["native_derivative_reference_max_a_per_s"], 1e-7)
        self.assertEqual(result["closed_loop_admission"], "blocked")


if __name__ == "__main__":
    unittest.main()
