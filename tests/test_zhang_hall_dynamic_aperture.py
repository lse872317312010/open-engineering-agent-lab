"""Source display uncertainty, causal native counterexamples, atomic guards."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from benchmarks import zhang_hall_dynamic_aperture as m


class ZhangHallDynamicTests(unittest.TestCase):
    def test_causal_fit_and_epoch_negatives(self):
        cases=m.native()
        self.assertEqual(len(cases),10)
        self.assertEqual(sum(r["rejected_temporal_windows"] for r in cases),284)
        self.assertEqual(sum(r["methods"]["causal_temporal_fit"]["computed_samples"]
                             for r in cases),1136)
        self.assertLess(max(r["spatial_reference_max_signal"] for r in cases),1e-12)
        self.assertLess(max(r["temporal_reference_max_signal"] for r in cases
                            if r["temporal_reference_max_signal"] is not None),1e-12)
        self.assertLess(max(r["source_inverse_reference_max_a"] for r in cases),1e-10)
        for axis,idx,target,mean_ms,fit_ms in (("q",1,7.5,4.1,2.5),("d",0,-6.,4.3,2.6)):
            sub={r["variant"]:r for r in cases if r["axis"]==axis and r["rpm"]==600}
            a=sub["ideal"]
            self.assertEqual(a["min_temporal_rank"],3)
            self.assertGreater(a["max_temporal_condition"],20)
            methods=a["methods"]
            self.assertEqual(methods["instant"]["first_90_sample_ms"],0.)
            self.assertAlmostEqual(methods["trailing_spatial_mean"]["first_90_sample_ms"],mean_ms)
            self.assertAlmostEqual(methods["causal_temporal_fit"]["first_90_sample_ms"],fit_ms)
            self.assertGreater(methods["causal_temporal_fit"]["max_directed_progress"],1.8)
            self.assertGreater(methods["causal_temporal_fit"]["max_abs_current_error_a"],10.)
            self.assertAlmostEqual(methods["causal_temporal_fit"]["terminal_current_a"][idx],target)
            self.assertAlmostEqual(sub["dc_offset"]["methods"]["causal_temporal_fit"]
                                   ["terminal_current_a"][idx],target)
            self.assertGreater(sub["anti_previous"]["methods"]["instant"]
                               ["max_abs_current_error_a"],3.7)
            self.assertLess(sub["both_previous"]["methods"]["instant"]
                            ["max_abs_current_error_a"],1e-10)
            zero=next(r for r in cases if r["axis"]==axis and r["rpm"]==0.)
            self.assertEqual(zero["min_temporal_rank"],1)
            self.assertEqual(zero["methods"]["causal_temporal_fit"]["status"],"rank_rejected")
            self.assertLess(zero["methods"]["instant"]["max_abs_current_error_a"],1e-10)
        with self.assertRaises(ValueError):
            m.native_case("x",600,"ideal",m.compile_inverse())
        with self.assertRaises(ValueError):
            m.native_case("d",float("nan"),"ideal",m.compile_inverse())
        got=m.temporal(np.ones((46,3)),np.zeros(46))
        self.assertEqual(got,(None,None,1,None))

    def test_pixel_ratio_ambiguity(self):
        # Separate own plateau and reference denominator, same pre corner reused.
        pre=(0.,0.,0.)
        cursor=(5.,5.,5.)
        late=(6.,6.,6.)
        refpre=(0.,0.,0.)
        refend=(10.,10.,10.)
        got=m.progress(pre,cursor,late,refpre,refend,0)
        self.assertEqual(got["own_plateau_progress"],(5/6,5/6))
        self.assertEqual(got["reference_step_progress"],(.5,.5))
        self.assertEqual(got["reference_relation"],"below_90_percent")
        wide=m.progress(pre,cursor,late,refpre,refend,4)
        self.assertIsNone(wide["own_plateau_progress"])
        self.assertEqual(wide["own_relation"],"unresolved_positive_step")
        with self.assertRaises(ValueError):
            m.ink(np.zeros((8,8),dtype=bool),0,4,0,4,1)

    def test_atomic_guard(self):
        with tempfile.TemporaryDirectory() as d:
            td=Path(d).resolve()
            src=td/"source"
            src.mkdir()
            pdf=src/"wrong.pdf"
            pdf.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.check_source(pdf)
            with self.assertRaises(ValueError):
                m.publish(pdf,src/"result.json")
            out=td/"result.json"
            with patch.object(m,"run",return_value={"placeholder":1}):
                m.publish(pdf,out)
                original=out.read_bytes()
                m.publish(pdf,out,verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf,out)
                self.assertEqual(out.read_bytes(),original)
                link=td/"linked.json"
                link.symlink_to(out)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf,link)
                with self.assertRaises(ValueError):
                    m.publish(pdf,link,verify_only=True)
                other=td/"new.json"
                short=Mock()
                short.write.return_value=1
                with self.assertRaisesRegex(OSError,"short"):
                    m.stage_bytes(short,b"longer")
                short.flush.assert_not_called()
                with patch.object(m,"stage_bytes",side_effect=OSError("stage failure")):
                    with self.assertRaises(OSError):
                        m.publish(pdf,other)
                with patch.object(m.os,"link",side_effect=OSError("collision")):
                    with self.assertRaises(OSError):
                        m.publish(pdf,other)
                self.assertFalse(other.exists())
                self.assertEqual(list(td.glob(".zhang-hall-dynamic-stage-*")),[])
                out.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    m.publish(pdf,out,verify_only=True)

    def test_actual_source_and_replay(self):
        pdf=os.getenv("OEAL_ZHANG_HALL_DYNAMIC_PDF")
        if not pdf:
            self.skipTest("operator-local exact accepted manuscript absent")
        if importlib.util.find_spec("fitz") is None:
            self.skipTest("optional exact source image decoder unavailable")
        r=m.run(Path(pdf))
        self.assertEqual([a["nominal_samples"] for a in r["display"]],[46,48])
        self.assertTrue(all(a["printed_cursor_interval_overlap"] for a in r["display"]))
        for a in r["display"]:
            for g in a["interval_cases"]:
                self.assertEqual(g["own_relation"],"includes_90_percent")
                self.assertEqual(g["reference_relation"],"includes_90_percent")
                self.assertTrue(g["command_amplitude_in_reference_interval"])
                self.assertTrue(g["command_amplitude_in_plateau_interval"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        result=os.getenv("OEAL_ZHANG_HALL_DYNAMIC_RESULT")
        if result:
            self.assertEqual(json.loads(Path(result).read_bytes()),json.loads(json.dumps(r)))
