"""Exact source optional, independent geometry and output conflict always checked."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import mtpa_differential_scope as m


class DifferentialScope(unittest.TestCase):
    def test_geometry_and_guard(self):
        for coeff, ld, _, cap, _, anchors, _ in m.MOTORS.values():
            a, b, c, d, _ = coeff
            for q in anchors:
                i = np.array([0., q])
                mat = np.column_stack([
                    (m.flux(i+e*1e-5, coeff, ld, cap, "reciprocal")
                     - m.flux(i-e*1e-5, coeff, ld, cap, "reciprocal"))/2e-5
                    for e in np.eye(2)
                ])
                expected = [[ld, d], [d, 3*a*q*q+2*b*q+c]]
                self.assertLess(float(abs(mat-expected).max()), 1e-10)
                self.assertAlmostEqual(m.loop(coeff, ld, cap, q, "literal"), -1.5*d*.25)
                self.assertAlmostEqual(m.loop(coeff, ld, cap, q, "reciprocal"), 0.)
                self.assertAlmostEqual(m.loop(coeff, ld, cap, q, "wrong_sign"), -3*d*.25)
                for branch in ("literal", "wrong_sign"):
                    with self.assertRaises(ValueError):
                        m.flux(np.array([0., -1.]), coeff, ld, cap, branch)

    def test_output_and_source_rejection(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            bad = root/"bad.pdf"
            bad.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.experiment(bad)
            out = root/"new.json"
            with patch.object(m, "experiment", return_value={"checked": True}) as run:
                m.write_result(bad, out)
                with self.assertRaises(FileExistsError):
                    m.write_result(bad, out)
                link = root/"link.json"
                link.symlink_to(out)
                with self.assertRaises(FileExistsError):
                    m.write_result(bad, link)
                self.assertEqual(run.call_count, 1)
            failed = root/"failed.json"
            with patch.object(m, "experiment", side_effect=ValueError("stop")):
                with self.assertRaises(ValueError):
                    m.write_result(bad, failed)
            self.assertFalse(failed.exists())

    @unittest.skipUnless(os.getenv("OEAL_MTPA_DIFFERENTIAL_PDF"), "exact authorized PDF absent")
    def test_actual(self):
        result = m.experiment(Path(os.environ["OEAL_MTPA_DIFFERENTIAL_PDF"]))
        self.assertEqual(result["native_frozen_holds"], 14)
        self.assertEqual(result["reciprocal_local_holds"], 14)
        self.assertEqual(result["rejected_literal_diagnostic_holds"], 14)
        self.assertEqual(result["rk4_substeps"], 168)
        self.assertEqual(result["voltage_guard_rejections"], 2)
        for row in result["held_probes"]:
            if row["branches"]:
                self.assertLess(max(x["independent_error_a"] for x in row["branches"].values()),
                                1e-11)
            else:
                self.assertGreater(row["voltage_norm_v"], row["ideal_bus_radius_v"])
        for row in result["geometry"]:
            self.assertTrue(row["literal_and_wrong_sign_rejected_by_local_map"])
            self.assertGreater(row["off_axis_torque_change_nm"], .008)
            self.assertGreater(row["reciprocal_min_eigenvalue_h"], 0.)
        high = next(r for r in result["held_probes"] if r["motor"]=="M1"
                    and r["iq_center_a"]==10 and r["axis"]=="q" and r["rpm"]==0)
        b = high["branches"]
        self.assertGreater(b["reciprocal"]["current_increment_a"][1],
                           2*b["frozen"]["current_increment_a"][1])
