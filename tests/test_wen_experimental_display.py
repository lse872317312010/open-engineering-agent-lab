import math
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import wen_experimental_display as w


class WenExperimentalDisplay(unittest.TestCase):
    def test_wrong_source_before_render(self):
        with patch.object(w,"render_pages") as render:
            with self.assertRaises(ValueError):
                w.run(Path(__file__))
            render.assert_not_called()

    def test_bounds_color_and_domain(self):
        self.assertTrue(w.color(bytes([0,112,187]),"fft"))
        self.assertFalse(w.color(bytes([0,0,250]),"fft"))
        self.assertFalse(w.color(bytes([255,255,255]),"fft"))
        a=w.interval(3.,2.,10.)
        b=w.interval(3.,2.,10.,4.)
        self.assertLessEqual(b[0],a[0])
        self.assertGreaterEqual(b[1],a[1])
        for inputs in [(math.nan,1.,10.),(1.,0.,10.),(1.,1.,2.)]:
            with self.assertRaises(ValueError):
                w.interval(*inputs)
        with self.assertRaises(ValueError):
            w.crop_rows(b"","red",(0,0,w.WIDTH+1,2))

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            p=root/"out"
            p.symlink_to(root/"missing")
            with patch.object(w,"run",return_value={"n":1}) as run:
                with self.assertRaises(FileExistsError):
                    w.publish(root/"source",p)
                run.assert_not_called()
                p.unlink()
                real_link=os.link

                def race(a,b,**kw):
                    p.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(w.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        w.publish(root/"source",p)
                self.assertTrue(p.is_symlink())
                self.assertFalse(list(root.glob(".wen-stage-*")))
                p.unlink()
                with patch.object(w.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        w.publish(root/"source",p)
                self.assertFalse(list(root.iterdir()))
                w.publish(root/"source",p)
            self.assertEqual(p.read_text(),'{\n  "n": 1\n}\n')

    @unittest.skipUnless(os.getenv("OEAL_WEN_DISPLAY_PDF"),"exact operator-local VOR required")
    def test_actual_source_identity(self):
        raw=w.exact_source(os.environ["OEAL_WEN_DISPLAY_PDF"])
        self.assertEqual(len(raw),w.SOURCE_BYTES)
        self.assertEqual(w.sha(raw),w.SOURCE_SHA)

    @unittest.skipUnless(shutil.which("pdftoppm"),"optional exact Poppler renderer needed")
    @unittest.skipUnless(os.getenv("OEAL_WEN_DISPLAY_PDF"),"exact operator-local VOR required")
    def test_actual_source_display(self):
        r=w.run(os.environ["OEAL_WEN_DISPLAY_PDF"])
        self.assertEqual(r["raw_rows"],0)
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(len(r["steady_display"]),13)
        self.assertEqual(len(r["transient_display"]),24)
        f10,f11,f12=r["source_fft"]
        self.assertTrue(f10["body_graphic_rounding_compatible"])
        self.assertFalse(f11["body_graphic_rounding_compatible"])
        self.assertTrue(f12["body_graphic_rounding_compatible"])
        self.assertEqual((f11["graphic_thd_pct"],f11["body_thd_pct"]),(8.21,8.61))
        self.assertGreater(f11["partial_display_rss_interval_pct"][0],
                           f10["partial_display_rss_interval_pct"][1])
        for f in (f10,f11,f12):
            self.assertEqual(f["visible_harmonic_count"],38)
            self.assertLess(f["independent_difference_pct"],1e-12)
            self.assertFalse(f["complete_thd_from_display"])
        s,t=r["steady_display"],r["transient_display"]
        self.assertAlmostEqual(s["fig12_ed"]["visible_peak_to_peak"],.197368421)
        self.assertAlmostEqual(s["fig11_dld"]["center"],-4.166666667)
        self.assertAlmostEqual(t["fig15_iq_middle"]["center"],.664451827)
        self.assertAlmostEqual(t["fig16_iq_middle"]["center"],0.)
        self.assertTrue(all(r["flux_vs_R_display_intervals_overlap"].values()))
        self.assertEqual(r["source_conditions"]["electrical_frequency_hz"],50.)
        self.assertTrue(r["source_fig13_display_has_both"])
        self.assertNotEqual(r["source_conditions"]["fig14_a_time_ms_div"],
                            r["source_conditions"]["fig14_b_time_ms_div"])


if __name__=="__main__":
    unittest.main()
