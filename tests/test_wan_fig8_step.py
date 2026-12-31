"""Wan exact source/plateau and native multistep case checks."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wan_fig8_step as w

PDF=os.getenv("OEAL_WAN_STEP_PDF")
RESULT=os.getenv("OEAL_WAN_STEP_RESULT")


class WanStep(unittest.TestCase):
    def test_modulation_negatives(self):
        v=np.array([400.,40.])
        with self.assertRaises(ValueError):
            w.modulate(v,"invalid")
        actual,_,limited,_=w.modulate(v,"D_strict")
        self.assertTrue(limited)
        self.assertIsNone(actual)
        for mode in ("T_radial","M","D_capped","D_literal_extrapolation"):
            actual,m,limited,g=w.modulate(v,mode)
            self.assertGreater(m,1.)
            self.assertTrue(limited)
            self.assertLessEqual(max(w.old.NORMALS@actual),w.old.APOTHEM+1e-9)

    def test_necessary_bound(self):
        row={"rpm":1500,"torque_command_Nm":9.,"display":{
            "d":{"guards":{"3":[-6.99,-6.28]}},"q":{"guards":{"3":[14.83,15.62]}}}}
        r=w.feasibility(row,3)
        self.assertGreater(r["effective_p_range"][0],1)
        self.assertTrue(r["p_ge2_excluded_by_hexagon"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.pdf"
            p.write_bytes(b"%PDF-1.4\nwrong")
            with self.assertRaises(ValueError):
                w.source(p)

    @unittest.skipUnless(PDF,"exact publisher PDF needed")
    def test_exact_source(self):
        w.source(PDF)

    @unittest.skipUnless(PDF and importlib.util.find_spec("PIL"),
                         "optional Pillow exact source image decoder")
    def test_actual_native(self):
        p=w.read_fig8(PDF)[0]
        q=w.native(p,0,"M")
        self.assertEqual(q["holds"],80)
        self.assertLess(q["max_reference_error_A"],1e-7)
        self.assertIsNone(q["metrics"][0]["settling_ms"])
        r=w.native(p,0,"D_strict")
        self.assertEqual(r["status"],"unsupported_gain_domain_stop")
        self.assertEqual(r["holds"],20)

    @unittest.skipUnless(RESULT,"exact reviewed aggregate needed")
    def test_actual_result(self):
        raw=Path(RESULT).read_bytes()
        self.assertEqual(w.sha(raw),
                         "8bfb094395733ee217ccd115148ffc2ca7d3307de0acc671ac266acff629898d")
        r=json.loads(raw)
        self.assertEqual(r["runner_sha256"],w.sha(Path(w.__file__).read_bytes()))
        self.assertEqual(r["native_cases"],93)
        self.assertEqual(r["native_completed"],75)
        self.assertEqual(r["native_holds"],6360)
        self.assertFalse(r["original_paper_acceptance"])
        self.assertFalse(r["independent_hardware"])
        native=w.native(r["rows"][0],0,"M")
        old=next(x for x in r["rows"][0]["native"] if x["mode"]=="M"
                 and not x["delayed"] and x["angle_mech_deg"]==0)
        self.assertEqual(native,{k:old[k] for k in native})
        self.assertGreater(r["fig7_p_ge1_voltage_lower_V"],w.old.RADIUS)
        for mode in ("T","M","D"):
            self.assertEqual(r["conditional_pooled_comparison"][mode]["0.05"]["settling_ms"]
                             ["valid"],0)
