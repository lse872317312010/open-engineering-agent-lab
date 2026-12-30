import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_lu_composite as l


class LuCompositeTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            l.source(Path(__file__))

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"native PMSM requires NumPy")
    def test_core_pins(self):
        self.assertEqual(l.verify_core(),l.CORE_PINS)
        with patch.dict(l.CORE_PINS,{"src/oeal/algorithm_model.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"reviewed core identity"):
                l.verify_core()

    def test_fresh_publication(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root).resolve()
            inp=root/"source.pdf"
            inp.write_bytes(b"source")
            alias=root/"alias"
            os.link(inp,alias)
            dangling=root/"dangling"
            dangling.symlink_to(root/"nonexistent")
            directory=root/"dir"
            directory.mkdir()
            linked=root/"linked"
            linked.symlink_to(directory)
            with patch.object(l,"run",return_value={"value":1}) as run:
                for p in (inp,alias,dangling,directory):
                    with self.assertRaises(FileExistsError):
                        l.publish(inp,p)
                with self.assertRaises(OSError):
                    l.publish(inp,linked/"result.json")
                with self.assertRaises(ValueError):
                    l.publish(inp,directory/".."/"result.json")
                run.assert_not_called()
                self.assertEqual(inp.read_bytes(),b"source")
                output=root/"result.json"
                l.publish(inp,output)
                self.assertEqual(output.read_text(),'{\n  "value": 1\n}\n')
                with self.assertRaises(FileExistsError):
                    l.publish(inp,output)
            self.assertEqual(output.stat().st_mode & 0o777,0o600)
            self.assertFalse(list(root.glob(".lu-stage-*")))

    def test_publication_failures_and_races(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve()
            p=root/"result.json"
            with patch.object(l,"run",side_effect=ValueError("bad computation")):
                with self.assertRaisesRegex(ValueError,"bad computation"):
                    l.publish(root/"missing",p)
            self.assertFalse(p.exists())
            with patch.object(l,"run",return_value={"value":float("nan")}):
                with self.assertRaises(ValueError):
                    l.publish(root/"missing",p)
            self.assertFalse(p.exists())
            with patch.object(l,"run",return_value={"value":1}):
                with patch.object(l.os,"fsync",side_effect=OSError("write failure")):
                    with self.assertRaisesRegex(OSError,"write failure"):
                        l.publish(root/"missing",p)
            self.assertFalse(p.exists())
            self.assertFalse(list(root.glob(".lu-stage-*")))
            real_link=os.link
            for symbolic in (False,True):
                def race(src,dst,symbolic=symbolic,**kw):
                    if symbolic:
                        p.symlink_to(root/"nonexistent")
                    else:
                        p.write_bytes(b"competitor")
                    return real_link(src,dst,**kw)
                with patch.object(l,"run",return_value={"value":1}):
                    with patch.object(l.os,"link",side_effect=race):
                        with self.assertRaises(FileExistsError):
                            l.publish(root/"missing",p)
                if symbolic:
                    self.assertTrue(p.is_symlink())
                else:
                    self.assertEqual(p.read_bytes(),b"competitor")
                p.unlink()
            self.assertFalse(list(root.glob(".lu-stage-*")))
            sub=root/"sub"
            sub.mkdir()
            renamed=root/"renamed"
            def parent_race(_):
                sub.rename(renamed)
                sub.mkdir()
                return {"value":1}
            with patch.object(l,"run",side_effect=parent_race):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    l.publish(root/"missing",sub/"result.json")
            self.assertFalse(list(sub.iterdir()))
            self.assertFalse(list(renamed.iterdir()))

    def test_filter_math(self):
        for k in (.5,.8,1.4,1.414,2.):
            self.assertEqual(l.response(k,314.,.0001,0.),0.)
            peak=2/.0001*math.atan(314.*.0001/2)
            self.assertAlmostEqual(abs(l.response(k,314.,.0001,peak)),1)
        with self.assertRaises(ValueError):
            l.coeff(0,314.,.0001)
        with self.assertRaises(ValueError):
            l.response(1.,314.,.0001,math.pi/.0001)
        out=l.ev(l.model(),r=l.R,l=l.L,w=300.,idc=.2,iq=2.,refd=.5,refq=3.)
        q=l.ev(l.model(),w=300.,idc=.2,iq=2.,vdin=out["vd"],vqin=out["vq"])
        self.assertAlmostEqual(q["id_next"],.5)
        self.assertAlmostEqual(q["iq_next"],3.)
        self.assertNotAlmostEqual(q["iq_missing_voltage"],3.)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"native PMSM requires NumPy")
    def test_native_current_branches(self):
        r=l.current(l.model())
        self.assertEqual(r["native_holds"],16)
        self.assertEqual(r["native_substeps"],128)
        self.assertEqual(sum(x["rejected"] for x in r["rows"]),2)
        good=[x for x in r["rows"] if x["branch"]=="electrical_correct"]
        wrong=[x for x in r["rows"] if x["branch"]=="double_p_literal" and not x["rejected"]]
        self.assertEqual(len(good),9)
        self.assertTrue(all(x["euler_target_error_a"]<1e-12 for x in good))
        self.assertLess(max(x["native_target_error_a"] for x in good),.012)
        self.assertGreater(max(x["native_target_error_a"] for x in wrong),3.)
        self.assertTrue(all(x["native_exact_reference_a"]<4e-10 for x in good+wrong))

    @unittest.skipUnless(os.environ.get("OEAL_LU_COMPOSITE_PDF"),
                         "operator-local exact PDF required")
    def test_source(self):
        r=l.source(os.environ["OEAL_LU_COMPOSITE_PDF"])
        self.assertEqual(r["table1_manual"]["rated_voltage_v"],380.)
        self.assertEqual(r["table1_manual"]["pole_pairs"],4)
        self.assertEqual(r["source_speed_fluctuation_rpm"],[[-16,16],[-10,8]])
        self.assertEqual(len(r["source_display"]),12)
        self.assertEqual(r["source_q_ripple_a"],[.7,.4])

    @unittest.skipUnless(os.environ.get("OEAL_LU_COMPOSITE_PDF"),
                         "operator-local exact PDF required")
    def test_source_display_and_filter(self):
        d=l.source(os.environ["OEAL_LU_COMPOSITE_PDF"])
        r=l.filter_audit(l.model(),d["source_display"])
        self.assertEqual(sum(x["overlap"] for x in r["comparisons"]),5)
        self.assertEqual(len(r["shared_shape_checks"]),4)
        self.assertTrue(all(not x["common_parameter_overlap"] for x in r["shared_shape_checks"]))
        self.assertTrue(all(x["dc_gain"]==0 and abs(x["step_terminal"])<1e-6
                            and x["max_pole"]<1 and x["transfer_reference_max"]<1e-12
                            for x in r["rows"]))
        self.assertGreater(r["rows"][3]["step_transient_peak"],.6)


if __name__=="__main__":
    unittest.main()
