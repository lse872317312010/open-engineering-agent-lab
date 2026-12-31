"""Exact source optional, closed-form coordinate and display guards otherwise."""
import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import xiang_decel_coordinate_scope as m


class DecelerationScope(unittest.TestCase):
    def test_independent_native_and_area(self):
        self.assertEqual(m.area_abs(-2., 2., 3.), 3.)
        self.assertEqual(m.area_abs(2., 4., 3.), 9.)
        n = m.native_coordinates()
        common = n["common"]
        equivalent = n["output_equivalent"]
        alternative = n["output_unscaled_hypothesis"]
        self.assertLess(max(abs(np.array(common["endpoint_common_coordinates"])
                                - equivalent["endpoint_common_coordinates"])), 1e-12)
        self.assertLess(common["reference_speed_error_rad_s"], 1e-5)
        self.assertLess(alternative["reference_speed_error_rad_s"], 2e-4)
        self.assertTrue(all(x["energy_work_error_j"]<1e-9 for x in n.values()))
        self.assertGreater(abs(alternative["endpoint_common_coordinates"][3]
                               - common["endpoint_common_coordinates"][3]), 100)

    def test_exclusive_output_and_source_guard(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            source=root/"bad.pdf"
            source.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.run(source)
            result=root/"result.json"
            with patch.object(m,"run",return_value={"ok": True}) as run:
                m.write_result(source,result)
                with self.assertRaises(FileExistsError):
                    m.write_result(source,result)
                linked=root/"linked.json"
                linked.symlink_to(result)
                with self.assertRaises(FileExistsError):
                    m.write_result(source,linked)
                self.assertEqual(run.call_count,1)

    @unittest.skipUnless(os.getenv("OEAL_XIANG_DECEL_PDF") and find_spec("fitz"),
                         "actual local VOR and optional vector reader required")
    def test_actual(self):
        r=m.run(Path(os.environ["OEAL_XIANG_DECEL_PDF"]))
        a,b=r["display"]
        for s,d in zip(a["windows"],b["windows"],strict=True):
            self.assertLess(d["center_rpm_s"],s["center_rpm_s"])
            self.assertGreaterEqual(d["graphical_sensitivity_rpm_s"][1],
                                    s["graphical_sensitivity_rpm_s"][0])
        self.assertEqual(r["source_ratio_example_from_teeth"],109)
        self.assertGreater(r["trajectory_conditional_output_linear_ramp_pair_deg"],360)
        self.assertLess(r["trajectory_conditional_motor_reflected_linear_ramp_pair_deg"],360)
