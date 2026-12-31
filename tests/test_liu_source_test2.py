"""Liu source Test2 full-grid metrics and exact per-controller receipt boundaries."""
import os
import struct
import tempfile
import unittest
from pathlib import Path

from benchmarks import liu_source_test2 as m

PDF = os.getenv("OEAL_LIU_TEST2_PDF")
RESULTS = [os.getenv("OEAL_LIU_TEST2_"+k.upper()) for k in ("cta","standard","modified")]


class Test2(unittest.TestCase):
    def test_metric_tap_pass_through(self):
        pack=struct.Struct("<2d").pack
        tap=m.MetricTap(pack,["time_s","position_error_rad"],1,5)
        for k,e in enumerate((0.0,0.005,0.0005,0.003,0.0)):
            row=(k/m.HZ,e)
            self.assertEqual(tap(*row),pack(*row))
        result=tap.window.summary()
        self.assertEqual(result["ticks"],4)
        self.assertEqual(result["settling_s"],3/m.HZ)
        self.assertEqual(tap.count,5)
        with self.assertRaises(ValueError):
            tap(6/m.HZ,0.0)

    def test_incomplete_and_unsettled(self):
        pack=struct.Struct("<2d").pack
        tap=m.MetricTap(pack,["time_s","position_error_rad"],0,2)
        tap(0.0,0.0)
        with self.assertRaises(ValueError):
            tap.window.summary()
        tap(1/m.HZ,0.1)
        self.assertIsNone(tap.window.summary()["settling_s"])

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"%PDF-1.4\nwrong")
            with self.assertRaises(ValueError):
                m.verify_source(p)

    @unittest.skipUnless(PDF,"exact local source required")
    def test_actual_source(self):
        m.verify_source(Path(PDF))

    @unittest.skipUnless(PDF and all(RESULTS),"exact source and branch results required")
    def test_actual_frozen(self):
        targets={"cta":[6.85,1.35],"standard":[6.44,.88],"modified":[5.71,.65]}
        for (law,target),filename in zip(targets.items(),RESULTS,strict=True):
            path=Path(filename)
            raw=path.read_bytes()
            r=m.validate_frozen(Path(PDF),raw,m.sha(raw),law)
            self.assertEqual(r["source_table5"],target)
            self.assertEqual(r["native"]["ticks"],2_000_000)
            self.assertEqual(r["full_suffix"]["ticks"],400_000)
            self.assertEqual(r["full_suffix"]["settling_s"],r["native"]["settling_s"])
            self.assertNotIn("trace",r["native"])
            self.assertFalse(r["inferred_pwm_command_update_epoch"])
            self.assertFalse(r["full_acceptance"])
            self.assertFalse(r["independent_hardware"])
            self.assertLess(max(r["independent_retained_trace"]["residual_maxima"].values()),1e-5)
            with self.assertRaises(ValueError):
                m.validate_frozen(Path(PDF),raw,"0"*64,law)
            wrong="standard" if law!="standard" else "cta"
            with self.assertRaises(ValueError):
                m.validate_frozen(Path(PDF),raw,m.sha(raw),wrong)
