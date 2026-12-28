"""FEM comparison tests; exact publisher sources are explicit optional inputs."""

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
