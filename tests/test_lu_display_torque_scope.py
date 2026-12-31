"""Private Lu visible ink aperture and ideal torque-port regression."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import lu_display_torque_scope as b


class LuDisplayTorque(unittest.TestCase):
    def test_inset(self):
        a=np.full((100,100,3),255,dtype=np.int16)
        a[40:50,10:90]=[200,30,180]
        r=b.inset(a,(10,90,20,80),"magenta",(20,80,4.,2.))
        self.assertEqual(len(r["variants"]),3)
        self.assertEqual(r["nominal_median"],b.nominal(44.5,(20,80,4.,2.)))
        self.assertLess(r["bounds"]["8"]["peak_to_peak"][0],
                        r["bounds"]["4"]["peak_to_peak"][0]+1e-10)
        with self.assertRaises(ValueError):
            b.inset(a,(10,90,20,80),"yellow",(20,80,4.,2.))

    def test_torque_port(self):
        for d in (-1.,0.,1.):
            self.assertAlmostEqual(b.torque_port(3.,d),3.15)
        i={"bounds":{"8":{"median":[2.9,3.1]}}}
        t={"bounds":{"8":{"median":[5.9,6.1]}}}
        r=b.torque_compare(i,t)
        self.assertFalse(r["peak_overlap"])
        self.assertFalse(r["hypothetical_RMS_overlap"])
        self.assertLess(r["printed_eq2_first_line_conditional_id0_Nm"][1],
                        r["conditional_peak_convention_torque_Nm"][0])

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            out=p/"fresh.json"
            args=[str(source/"source.pdf"),"--out",str(out)]
            with patch.object(b,"replay",return_value={"ok":True}):
                b.main(args)
                b.main(args+["--verify-only"])
                with self.assertRaises(ValueError):
                    b.main(args)
                out.write_text("wrong")
                with self.assertRaises(ValueError):
                    b.main(args+["--verify-only"])
            failed=p/"failed.json"
            with patch.object(b,"replay",return_value={"ok":True}),patch.object(
                b.atom,"write_stage",side_effect=OSError("injected")
            ):
                with self.assertRaises(OSError):
                    b.main([str(source/"source.pdf"),"--out",str(failed)])
            self.assertFalse(failed.exists())
            self.assertFalse(list(p.glob(".lu-display-stage-*")))

    def test_parent_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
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
                    b.main([str(source/"source.pdf"),"--out",str(target/"bad.json")])
            self.assertFalse((original/"bad.json").exists())
            self.assertFalse((other/"bad.json").exists())

    @unittest.skipUnless(os.getenv("OEAL_LU_DISPLAY_RESULT"),"private reviewed result absent")
    def test_exact_aggregate(self):
        r=json.loads(Path(os.environ["OEAL_LU_DISPLAY_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"],b.check_code())
        self.assertEqual(r["core_pins"],b.PINS)
        self.assertEqual(r["source_pdf_sha256"],b.lu.PDF_SHA)
        self.assertEqual(r["decoded_RGB_hashes"],list(b.PIXELS))
        self.assertEqual(r["page2_png_sha256"],b.PAGE2_PNG_SHA)
        self.assertTrue(r["source_eq2_first_line_differs_from_second_at_nonzero_iq"])
        self.assertFalse(r["original_current_torque_sampling_synchronized"])
        self.assertFalse(r["source_scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
        self.assertEqual(len(r["insets"]),6)
        self.assertEqual(len(r["speed_steps"]),4)
        for x,target in zip(r["insets"][2:4],(.7,.4),strict=True):
            low,high=x["bounds"]["8"]["half_peak_to_peak"]
            self.assertTrue(low<=target<=high)
            low,high=x["bounds"]["8"]["peak_to_peak"]
            self.assertFalse(low<=target<=high)
        for x in r["ideal_torque_ports"]:
            self.assertFalse(x["peak_overlap"])
            self.assertFalse(x["hypothetical_RMS_overlap"])
            self.assertLess(x["independent_native_torque_max_Nm"],1e-12)
