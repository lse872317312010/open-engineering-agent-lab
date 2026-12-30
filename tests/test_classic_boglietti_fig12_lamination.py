import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import classic_boglietti_fig12_lamination as m


class BogliettiFig12(unittest.TestCase):
    def test_relative_thermal_chain(self):
        r = [0.2, 0.3, 0.5]
        t, n, err = m.native_chain(r, [300.0, 320.0], 0.005)
        np.testing.assert_allclose(t, [304.0, 310.0], atol=1e-9, rtol=0)
        self.assertLess(err, 1e-8)
        self.assertEqual(n, 2400)
        self.assertEqual(m.envelope([300, 301], [310, 311], [0.4, 0.6]), [304, 307])

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.pdf"
            p.write_bytes(b"wrong")
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            linked = Path(td) / "alias.json"
            linked.symlink_to(p)
            with self.assertRaises(FileExistsError):
                m.publish(p, linked)
            self.assertEqual(p.read_bytes(), b"wrong")

    @unittest.skipUnless(
        os.getenv("OEAL_BOGLIETTI_FIG12_PDF") and importlib.util.find_spec("PIL"),
        "exact local source and optional raster dependency absent",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_BOGLIETTI_FIG12_PDF"]))
        self.assertEqual(r["source_left_minus_right_hottest_visible_K"], [17, 23])
        self.assertEqual(r["source_left_minus_right_local_rise_K"], [8, 21])
        self.assertEqual(
            [a["hottest_visible_color_bin_K"] for a in r["designs"]], [[439, 442], [419, 422]]
        )
        self.assertEqual([a["hottest_palette_pixel_count"] for a in r["designs"]], [672, 458])
        for a in r["designs"]:
            b = [x for x in a["stations"] if x["role"] == "held_interior"]
            self.assertEqual(len(b), 6)
            self.assertTrue(all(x["shape_box_overlap"] and x["uniform_box_overlap"] for x in b))
            self.assertEqual(sum(x["shape_midpoint_inside"] for x in b), 5)
            self.assertLess(a["native_relaxation"]["fine_independent_max_error_K"], 4e-7)
        self.assertEqual(
            sum(
                a["native_relaxation"][k]
                for a in r["designs"]
                for k in ("coarse_steps", "fine_steps")
            ),
            7200,
        )
        self.assertIsNone(r["source_total_copper_loss_W"])
        self.assertIsNone(r["source_boundary_conditions"])
        self.assertTrue(r["source_fig12_prediction_not_measurement"])
        self.assertFalse(r["hardware_acceptance"])
