"""Chen display marker coverage, denominator ambiguity and safe publication."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import chen_dclink_display as b


class ChenDisplay(unittest.TestCase):
    def test_marker_guide(self):
        m=np.zeros((80,100),dtype=bool)
        m[20:22,30:70]=True
        m[38:46,46:54]=True
        v=b.candidates(m,50,10,70,[],5)
        self.assertEqual(len(v),1)
        self.assertAlmostEqual(v[0]["center_y"],41.5)
        self.assertFalse(b.candidates(m,50,10,70,[(40,60,35,50)],5))

    def test_denominator(self):
        self.assertIsNone(b.denom_ratio([-.01,.01],[-.01,.01]))
        self.assertIsNone(b.denom_ratio([.01,.02],[.05,.2]))
        self.assertEqual(b.denom_ratio([-.02,-.01],[-2,-1]),[.5,2.])
        self.assertEqual(b.denom_ratio([-.02,-.01],[-2,-1],False),[-2.,-.5])
        self.assertFalse(b.overlap([-2.,-.5],[.5,2.]))
        self.assertIsNone(b.overlap(None,[.5,2.]))

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            out=p/"fresh.json"
            args=[str(source/"src.pdf"),"--out",str(out)]
            with patch.object(b,"replay",return_value={"ok":True}):
                b.main(args)
                b.main(args+["--verify-only"])
                with self.assertRaises(ValueError):
                    b.main(args)
                out.write_text("tamper")
                with self.assertRaises(ValueError):
                    b.main(args+["--verify-only"])
            failed=p/"bad.json"
            with patch.object(b,"replay",return_value={"ok":True}),patch.object(
                b.atom,"write_stage",side_effect=OSError("injected")
            ):
                with self.assertRaises(OSError):
                    b.main([str(source/"src.pdf"),"--out",str(failed)])
            self.assertFalse(failed.exists())
            self.assertFalse(list(p.glob(".chen-display-stage-*")))

    def test_parent_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"src"
            source.mkdir()
            target=p/"target"
            target.mkdir()
            other=p/"other"
            other.mkdir()
            old=p/"old"
            def substitute(_):
                target.rename(old)
                target.symlink_to(other,target_is_directory=True)
                return {"ok":True}
            with patch.object(b,"replay",side_effect=substitute):
                with self.assertRaises((ValueError,OSError)):
                    b.main([str(source/"src.pdf"),"--out",str(target/"bad.json")])
            self.assertFalse((old/"bad.json").exists())
            self.assertFalse((other/"bad.json").exists())

    @unittest.skipUnless(os.getenv("OEAL_CHEN_DISPLAY_RESULT"),"private reviewed aggregate absent")
    def test_exact_aggregate(self):
        r=json.loads(Path(os.environ["OEAL_CHEN_DISPLAY_RESULT"]).read_text())
        runner,pins=b.check_code()
        self.assertEqual(r["runner_sha256"],runner)
        self.assertEqual(r["core_pins"],pins)
        self.assertEqual(r["source_sha256"],b.SOURCE_SHA)
        self.assertFalse(r["source_synchronous_samples_available"])
        self.assertFalse(r["source_relative_denominator_confirmed"])
        self.assertFalse(r["independent_hardware"])
        self.assertEqual([c["figure"] for c in r["cases"]],[16,17,18,19])
        for c in r["cases"][:3]:
            self.assertEqual(c["actual_reference_readable"],0)
            for name in ("blue","red"):
                x=c["maxima"][name]
                self.assertEqual(x["readable"],21)
                lo,hi=x["maximum_readable_abs_interval"]
                self.assertLessEqual(lo,c["source_claims_percent"][name])
                self.assertGreaterEqual(hi,c["source_claims_percent"][name])
            self.assertLess(c["maxima"]["blue"]["maximum_readable_abs_interval"][1],3.)
            self.assertTrue(all(x["conditional_derived_reference_overlap"]
                                for x in c["conditional_derived_reference_agreement"]))
        c=r["cases"][3]
        self.assertEqual(c["actual_reference_readable"],0)
        self.assertEqual(c["maxima"]["red"]["readable"],9)
        self.assertEqual(c["maxima"]["red"]["unreadable"],2)
        x=c["denominator_cases"][0]["ratio_overlaps"]
        self.assertTrue(x["derived_reference_signed"])
        self.assertFalse(x["derived_reference_abs"])
