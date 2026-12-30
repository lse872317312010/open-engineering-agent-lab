import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import classic_gao_pid_scaling_fig22 as m


class GaoPidScaling(unittest.TestCase):
    def test_reference_and_scaling(self):
        a = m.margins()
        self.assertEqual(round(a["original_cross_rad_s"], 4), 2.3935)
        self.assertEqual(round(a["scaled_cross_rad_s"], 3), 23.935)
        self.assertEqual(round(a["phase_margin_deg"], 3), 82.372)
        self.assertTrue(a["gain_margin_infinite"])
        t = np.array([0.1, 0.2, 0.5, 1.0, 2.0])
        a, _ = m.native(t, 1, (3, 1, 2), False, 0.001)
        b, _ = m.native(t / 10, 10, (3, 10, 0.2), False, 0.001)
        np.testing.assert_allclose(a, b, atol=1e-11, rtol=0)
        np.testing.assert_allclose(a, np.array([m.exact(x, 0) for x in t]), atol=1e-11, rtol=0)
        kick, _ = m.native(t, 1, (3, 1, 2), True, 0.001)
        np.testing.assert_allclose(kick, np.array([m.exact(x, 2) for x in t]), atol=1e-11, rtol=0)
        self.assertGreater(np.max(abs(kick - a)), 1)

    def test_guard_and_fresh_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "source.pdf"
            p.write_bytes(b"bad")
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            alias = Path(td) / "alias"
            alias.symlink_to(p)
            with self.assertRaises(FileExistsError):
                m.publish(p, alias)
            self.assertEqual(p.read_bytes(), b"bad")

    @unittest.skipUnless(
        os.getenv("OEAL_GAO_BANDWIDTH_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency absent",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_GAO_BANDWIDTH_PDF"]))
        self.assertEqual(len(r["source_graph"]), 31)
        self.assertEqual([a["selected_source_matches"] for a in r["branches"]], [17, 12, 3, 5, 0])
        self.assertEqual(sum(sum(a["steps"]) for a in r["branches"]), 75134)
        self.assertTrue(all(a["independent_max_error"][1] < 1e-11 for a in r["branches"][:4]))
        self.assertLess(r["normalized_measurement_d_max_difference"], 1e-11)
        self.assertGreater(r["normalized_unscaled_gains_max_difference"], 1)
        self.assertIsNone(r["source_clock"])
        self.assertIsNone(r["source_derivative_implementation"])
        self.assertFalse(r["hardware_acceptance"])
