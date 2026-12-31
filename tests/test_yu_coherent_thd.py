"""Yu source harmonic gate: numerical and publication-path regression."""
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import yu_coherent_thd as b


class YuCoherentTHD(unittest.TestCase):
    def test_spectrum(self):
        t=np.arange(b.WINDOW)*b.TS
        x=10*np.cos(b.W*t)+.5*np.sin(5*b.W*t)+.2*np.cos(7*b.W*t)
        r=b.spectrum(x)
        self.assertAlmostEqual(r["fundamental_peak_A"],10)
        self.assertAlmostEqual(r["thd_2_25_percent"],math.sqrt(29))
        self.assertAlmostEqual(r["thd_2_50_percent"],r["direct_dft_2_50_percent"])
        self.assertGreater(b.spectrum(x[:1100],False)["fft_direct_max_A"],.01)
        self.assertEqual(b.spectrum(np.zeros(b.WINDOW))["status"],"zero_fundamental")
        with self.assertRaises(ValueError):
            b.spectrum(x[:1100])

    def test_short_native_and_guard(self):
        r=b.case(b.yu.model(),.3,"LNS2",True,steps=16)
        self.assertEqual(r["holds"],16)
        self.assertEqual(r["native_steps"],128)
        self.assertLess(r["native_exact_max_A"],1e-5)
        self.assertFalse(r["windows"])
        with self.assertRaises(ValueError):
            b.case(b.yu.model(),.2,"LNS2",True)
        with self.assertRaises(ValueError):
            b.replay(Path("/__absent_yu_source__"))

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            out=p/"result.json"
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
            with patch.object(b,"replay",return_value={"ok":True}), patch.object(
                b.atom,"write_stage",side_effect=OSError("injected")
            ):
                with self.assertRaises(OSError):
                    b.main([str(source/"source.pdf"),"--out",str(failed)])
            self.assertFalse(failed.exists())
            self.assertFalse(list(p.glob(".yu-thd-stage-*")))

    def test_substituted_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            target=p/"target"
            target.mkdir()
            other=p/"other"
            other.mkdir()
            original=p/"original"
            out=target/"result.json"

            def substitute(_):
                target.rename(original)
                target.symlink_to(other,target_is_directory=True)
                return {"ok":True}

            with patch.object(b,"replay",side_effect=substitute):
                with self.assertRaises((ValueError,OSError)):
                    b.main([str(source/"source.pdf"),"--out",str(out)])
            self.assertFalse((original/"result.json").exists())
            self.assertFalse((other/"result.json").exists())

    @unittest.skipUnless(os.getenv("OEAL_YU_COHERENT_RESULT"),"private aggregate absent")
    def test_exact_aggregate(self):
        import json
        r=json.loads(Path(os.environ["OEAL_YU_COHERENT_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"],b.check_code())
        self.assertEqual(r["core_pins"],b.PINS)
        self.assertEqual(r["source_sha256"],b.yu.PDF_SHA)
        self.assertFalse(r["source_scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
        self.assertEqual(r["electrical_hz"],50)
        self.assertEqual(len(r["rows"]),30)
        self.assertEqual(r["source"]["table2_thd_percent"][0],[5.58,8.38,13.27])
        self.assertEqual(len({(x["ratio"],x["method"],x["delayed"]) for x in r["rows"]}),30)
        for x in r["rows"]:
            self.assertEqual(x["native_steps"],8*x["holds"])
            self.assertLess(x["native_exact_max_A"],1e-5)
            if x["stop"] is None:
                for w in x["windows"].values():
                    self.assertTrue(w["phase_a"]["coherent"])
                    self.assertFalse(w["noncoherent_phase_a"]["coherent"])
                    self.assertEqual(w["end_tick_exclusive"]-w["start_tick"],1200)
