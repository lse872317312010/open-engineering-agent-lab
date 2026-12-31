"""Display aperture, resistance endpoint hold and atomic output guards."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import ortatepe_resistance_display as b


class OrtatepeDisplay(unittest.TestCase):
    def test_marker_occlusion(self):
        a=np.full((635,1215,3),255,dtype=np.int16)
        self.assertEqual(b.resistance_marker(a,186,"blue_reference")["status"],
                         "color_occluded_or_missing")
        a[445:465,181:192]=[80,160,210]
        x=b.resistance_marker(a,186,"blue_reference")
        self.assertEqual(x["status"],"readable_center")
        self.assertLess(x["interval_Ohm"][0],.154)
        self.assertGreater(x["interval_Ohm"][1],.154)
        a[450:465,181:192]=255
        self.assertEqual(b.resistance_marker(a,186,"blue_reference")["status"],
                         "partial_visible_ink_not_center")

    def test_native(self):
        a=b.hold(200,4.,.234,.234,steps=8)
        c=b.hold(200,4.,.234,.154,steps=8)
        self.assertEqual(c["native_RK4_steps"],32)
        self.assertLess(a["terminal_error_A"],1e-10)
        self.assertGreater(c["terminal_error_A"],.1)
        self.assertLess(c["independent_local_error_A"],1e-8)
        with self.assertRaises(ValueError):
            b.hold(200,4.,.2,.154)

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            dst=p/"new.json"
            args=[str(source/"src.pdf"),"--out",str(dst)]
            with patch.object(b,"replay",return_value={"ok":True}):
                b.main(args)
                b.main(args+["--verify-only"])
                with self.assertRaises(ValueError):
                    b.main(args)
                dst.write_text("bad")
                with self.assertRaises(ValueError):
                    b.main(args+["--verify-only"])
            bad=p/"bad.json"
            with patch.object(b,"replay",return_value={"ok":True}),patch.object(
                b.atom,"write_stage",side_effect=OSError("injected")
            ):
                with self.assertRaises(OSError):
                    b.main([str(source/"src.pdf"),"--out",str(bad)])
            self.assertFalse(bad.exists())
            self.assertFalse(list(p.glob(".ortatepe-display-stage-*")))

    def test_parent_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"src"
            source.mkdir()
            target=p/"target"
            target.mkdir()
            other=p/"other"
            other.mkdir()
            original=p/"original"
            def substitute(_):
                target.rename(original)
                target.symlink_to(other,target_is_directory=True)
                return {"ok":True}
            with patch.object(b,"replay",side_effect=substitute):
                with self.assertRaises((ValueError,OSError)):
                    b.main([str(source/"src.pdf"),"--out",str(target/"bad.json")])
            self.assertFalse((original/"bad.json").exists())
            self.assertFalse((other/"bad.json").exists())

    @unittest.skipUnless(os.getenv("OEAL_ORTATEPE_DISPLAY_RESULT"),"private aggregate absent")
    def test_exact_aggregate(self):
        r=json.loads(Path(os.environ["OEAL_ORTATEPE_DISPLAY_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"],b.check_code())
        self.assertEqual(r["runner_entry"],"benchmarks/ortatepe_resistance_display.py")
        self.assertEqual(r["core_pins"],b.PINS)
        self.assertEqual(r["decoded_RGB_hashes"],list(b.PIXELS))
        self.assertEqual(r["source_pdf_sha256"],b.ort.PDF_SHA)
        self.assertTrue(r["source_temperature_unknown"])
        self.assertFalse(r["source_original_RLS_trajectory_reproduced"])
        self.assertFalse(r["source_scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
        chart=r["thermal_display"]
        self.assertTrue(chart["caption_conflicts_with_resistance_axis"])
        self.assertEqual(chart["paired_readable_centers"],6)
        self.assertEqual(len(chart["rows"]),13)
        self.assertEqual(chart["rows"][11]["blue_reference"]["status"],
                         "color_occluded_or_missing")
        self.assertIsNone(chart["rows"][11]["delta"])
        self.assertLess(chart["rows"][-1]["delta"]["interval_Ohm"][1],0)
        for x in r["scope_displays"]:
            self.assertTrue(x["absolute_parameter_scale_unknown"])
            self.assertTrue(x["trigger_time_origin_unknown"])
        self.assertEqual(len(r["conditional_native_rows"]),24)
        for x in r["conditional_native_rows"]:
            self.assertEqual(x["native_RK4_steps"],4*x["holds"])
            self.assertLess(x["independent_local_error_A"],1e-8)
