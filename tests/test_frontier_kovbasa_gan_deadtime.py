import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_kovbasa_gan_deadtime as k


class KovbasaTest(unittest.TestCase):
    def test_source_identity(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            k.source(Path(__file__))
        k.verify_core()
        with patch.dict(k.CORE_PINS,{"src/oeal/transforms.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"core identity"):
                k.verify_core()

    def test_domain(self):
        self.assertEqual([k.sign(i,.01) for i in (-.02,-.01,0,.01,.02)],[-1,0,0,0,1])
        with self.assertRaises(ValueError):
            k.sign(math.nan,.01)
        with self.assertRaises(ValueError):
            k.sign(1.,-.1)
        for kw in (dict(td=0),dict(td=k.TS),dict(td=1e-6,toff=2e-6),
                   dict(td=1e-6,vdc=0),dict(td=1e-6,ton=-1e-8)):
            with self.assertRaisesRegex(ValueError,"averaged voltage domain"):
                k.ev(None,s=(1,-1,-1),meas=(1,-1,-1),**kw)
        with self.assertRaises(ValueError):
            k.ev(None,1e-6,(1,-1,-1),(1,2,0))

    def test_publish_race(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            source=root/"source"
            source.write_bytes(b"source")
            alias=root/"alias"
            os.link(source,alias)
            out=root/"result"
            with patch.object(k,"run",return_value={"n":1}) as run:
                with self.assertRaises(FileExistsError):
                    k.publish(source,alias)
                run.assert_not_called()
                with patch.object(k.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        k.publish(source,out)
                self.assertFalse(out.exists())
                real_link=os.link

                def race(a,b,**kw):
                    out.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(k.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        k.publish(source,out)
                self.assertTrue(out.is_symlink())
                out.unlink()
                self.assertFalse(list(root.glob(".kovbasa-stage-*")))
                k.publish(source,out)
                self.assertEqual(out.read_text(),'{\n  "n": 1\n}\n')
                self.assertEqual(source.read_bytes(),b"source")

    @unittest.skipUnless(os.getenv("OEAL_KOVBASA_GAN_PDF"),"reviewed operator-local PDF required")
    def test_source_actual(self):
        src,s=k.source(os.environ["OEAL_KOVBASA_GAN_PDF"])
        self.assertTrue(s["source_generic_ingest"])
        self.assertEqual(len(src["pages"]),11)
        self.assertEqual(s["source_voltage_proxy"],"R1*phase_current")
        self.assertEqual(s["table1"][-1],[3.,13.43,3.4,14.8,2.93,15.16,2.0334,13.7,1.6])
        self.assertEqual(s["table2"][-1],[3.,.56,.86,1.57,2.75])
        t=k.fit_table(s)
        self.assertEqual(t["source_table_numeric_cells"],60)
        a,b,c,d=t["source_table1_holdouts"]
        self.assertEqual(a["train_dt_us"],[.5,1.,1.5])
        self.assertEqual([x["dt_us"] for x in a["holdout"]],[2.,2.5,3.])
        self.assertEqual(a["holdout"][0]["ideal_compensated"],2.5)
        self.assertEqual(b["holdout"][0]["ideal_compensated"],0.)
        self.assertLess(b["calibrated_physical_rms_v"],b["empirical_linear_rms_v"])
        self.assertGreater(d["calibrated_physical_rms_v"],d["empirical_linear_rms_v"])
        self.assertAlmostEqual(d["empirical_linear_rms_v"],.025331140255950388)
        self.assertLess(c["compensated_mean_holdout_rms_v"],.006)
        self.assertAlmostEqual(t["source_table2_amplitude"][0]["uncompensated_drop_percent"],30.)

    @unittest.skipUnless(os.getenv("OEAL_KOVBASA_GAN_PDF"),"reviewed operator-local PDF required")
    def test_exact_model(self):
        src,_=k.source(os.environ["OEAL_KOVBASA_GAN_PDF"])
        m=k.model(src)
        t=k.transforms(m)
        self.assertEqual(t["cases"],162)
        self.assertLess(t["max_compensation_reference_v"],3e-15)
        self.assertLess(t["max_phase_reference_v"],3e-15)
        self.assertGreater(t["wrong_beta_max_residual_v"],4.8)
        a=k.epoch(m)
        self.assertEqual(a["compiler_evaluations"],60480)
        self.assertEqual(len(a["rows"]),84)
        self.assertTrue(all(x["nonzero_samples"]==0 for x in a["rows"]
                            if x["branch"]=="oracle_same"))
        r={x["branch"]:x for x in a["rows"] if x["frequency_hz"]==100.
           and x["power_kw"]==.75 and x["dt_us"]==3.}
        self.assertGreater(r["previous_sample"]["residual_rms_v"],
                           r["causal_sample"]["residual_rms_v"])
        self.assertAlmostEqual(r["reversed_sign"]["residual_peak_v"],26.4)
        self.assertAlmostEqual(r["timing_skew"]["residual_peak_v"],.44)
        self.assertGreater(r["source_crossing_zero_oracle"]["residual_peak_v"],0)
        bad=src|dict(source_sha256="0"*64)
        with self.assertRaisesRegex(ValueError,"exact source manifest"):
            k.model(bad)


if __name__=="__main__":
    unittest.main()
