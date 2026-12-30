import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_zhou_dp_czd as z


class ZhouCzdTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            z.source(Path(__file__))
        z.verify_core()
        with patch.dict(z.CORE_PINS,{"src/oeal/transforms.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"core identity"):
                z.verify_core()

    def test_polarity_threshold(self):
        self.assertEqual(z.source_sign(0.),1)
        self.assertEqual(z.choose((-.1,.1,0.),(1.,-1.,-1.),.1),(-1,1,-1))
        self.assertEqual(z.choose((-.099,.099,0.),(1.,-1.,1.),.1),(1,-1,1))
        for threshold in (math.nan,0.,-.1):
            with self.assertRaises(ValueError):
                z.choose((1.,1.,1.),(1.,1.,1.),threshold)
        with self.assertRaises(ValueError):
            z.choose((1.,math.nan,1.),(1.,1.,1.),.1)

    def test_publish_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            source=root/"source"
            source.write_bytes(b"source")
            alias=root/"alias"
            os.link(source,alias)
            result=root/"result"
            with patch.object(z,"run",return_value={"n":1}) as run:
                with self.assertRaises(FileExistsError):
                    z.publish(source,alias)
                run.assert_not_called()
                with patch.object(z.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        z.publish(source,result)
                self.assertFalse(result.exists())
                real_link=os.link

                def race(a,b,**kw):
                    result.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(z.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        z.publish(source,result)
                self.assertTrue(result.is_symlink())
                result.unlink()
                self.assertFalse(list(root.glob(".zhou-stage-*")))
                z.publish(source,result)
                self.assertEqual(result.read_text(),'{\n  "n": 1\n}\n')
                self.assertEqual(source.read_bytes(),b"source")

    @unittest.skipUnless(os.getenv("OEAL_ZHOU_CZD_PDF"),"operator-local exact source required")
    def test_source(self):
        src,s=z.source(os.environ["OEAL_ZHOU_CZD_PDF"])
        self.assertTrue(s["source_generic_ingest"])
        self.assertEqual(len(src["pages"]),22)
        self.assertIsNone(s["source_threshold_a"])
        self.assertEqual([q["thd_percent"] for q in s["source_figure12"]],[3.72,2.02,3.32,2.07])
        self.assertEqual([q["h5_percent"] for q in s["source_figure12"]],
                         [1.093,.5484,.9503,.4532])
        self.assertEqual([q["h7_percent"] for q in s["source_figure12"]],
                         [.4549,.174,.2826,.06049])
        self.assertAlmostEqual(s["source_figure12_reductions"][0]["thd_absolute_pp"],1.7)
        self.assertTrue(all(q["h5_h7_rss_percent"]<q["thd_percent"] for q in s["source_figure12"]))
        m=z.model(src)
        a=z.audit(m)
        self.assertEqual(a["transform_cases"],40)
        self.assertLess(a["transform_max_error"],3e-15)
        self.assertLess(max(x["corrected_error_a"] for x in a["eq12"]),1e-12)
        self.assertGreater(max(x["literal_error_a"] for x in a["eq12"]),.004)
        self.assertLess(max(x["literal_error_a"] for x in a["eq12"] if x["id_a"]==0.),1e-12)
        self.assertAlmostEqual(a["vdead_datasheet_v"],1.724797919167667)
        self.assertGreater(a["lms"][0]["final_error_v"],1000.)
        self.assertLess(a["lms"][1]["final_error_v"],.002)

    @unittest.skipUnless(os.getenv("OEAL_ZHOU_CZD_PDF"),"operator-local exact source required")
    def test_native(self):
        src,_=z.source(os.environ["OEAL_ZHOU_CZD_PDF"])
        n=z.native(z.model(src))
        rows=n["rows"]
        self.assertEqual((len(rows),n["holds"],n["substeps"]),(30,36000,288000))
        self.assertFalse(any(x["rejected"] or x["voltage_cap_events"] for x in rows))
        self.assertLess(max(x["native_exact_max_a"] for x in rows),1e-11)
        self.assertLess(max(x["compiler_voltage_max_v"] for x in rows),1e-12)
        self.assertLess(max(x["compiler_current_max_a"] for x in rows),1e-12)
        a,b,c,d=rows[:4]
        self.assertEqual((a["tail_wrong_signs"],b["tail_wrong_signs"],c["tail_wrong_signs"]),
                         (13,14,0))
        self.assertGreater(b["tail_tracking_rms_a"],a["tail_tracking_rms_a"])
        self.assertLess(c["tail_tracking_rms_a"],1e-12)
        self.assertEqual(b["tail_tracking_rms_a"],d["tail_tracking_rms_a"])
        self.assertFalse(n["source_thd_reproduced"])


if __name__=="__main__":
    unittest.main()
