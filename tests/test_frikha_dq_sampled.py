import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frikha_dq_sampled as f


class FrikhaSampled(unittest.TestCase):
    def test_wrong_source_before_replay(self):
        with patch.object(f,"map_case") as case:
            with self.assertRaises(ValueError):
                f.run(Path(__file__))
            case.assert_not_called()

    def test_map_domain_and_inverse(self):
        for x in ([.1,50.],[-50.,-.1],[-100.,1.],[-50.,math.nan]):
            with self.assertRaises(ValueError):
                f.domain(np.array(x))
        for model in ("literal","reciprocal_candidate","nominal"):
            c=f.coefficients(model)
            x=np.array([-30.,40.])
            np.testing.assert_allclose(f.flux(c,x),f.independent_flux(c,x),atol=1e-15)
            y=f.invert_flux(c,f.flux(c,x),np.array([-20.,30.]))
            np.testing.assert_allclose(x,y,atol=1e-9)
            self.assertGreater(min(np.linalg.eigvalsh((f.jac(c,x)+f.jac(c,x).T)/2)),0.)

    def test_continuous_and_sampled(self):
        a=f.continuous_metrics()
        self.assertIsNone(a[0]["gm_dB"])
        self.assertIsNone(a[1]["overshoot_pct"])
        self.assertAlmostEqual(a[3]["pm_deg"],66.880199,places=5)
        self.assertAlmostEqual(a[3]["overshoot_pct"],8.318791,places=5)
        self.assertLess(abs(a[3]["gm_dB"]-f.TABLE8["gm_dB"]),.01)
        self.assertGreater(abs(a[3]["bw_Hz"]-f.TABLE8["bw_Hz"]),2.)
        rows=[f.sampled_scalar(q) for q in (0.,.5,1.)]
        self.assertTrue(all(r["max_native_exact_A"]<1e-8 for r in rows))
        self.assertTrue(all(r["pole_radius"]<1. for r in rows))
        self.assertGreater(rows[1]["sampled_overshoot_pct"],20.)
        self.assertGreater(rows[2]["sampled_overshoot_pct"],60.)

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            p=root/"out"
            p.symlink_to(root/"missing")
            with patch.object(f,"run",return_value={"n":1}) as run:
                with self.assertRaises(FileExistsError):
                    f.publish(root/"source",p)
                run.assert_not_called()
                p.unlink()
                real_link=os.link

                def race(a,b,**kw):
                    p.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(f.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        f.publish(root/"source",p)
                self.assertTrue(p.is_symlink())
                self.assertFalse(list(root.glob(".frikha-stage-*")))
                p.unlink()
                with patch.object(f.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        f.publish(root/"source",p)
                self.assertFalse(list(root.iterdir()))
                f.publish(root/"source",p)
            self.assertEqual(p.read_text(),'{\n  "n": 1\n}\n')

    @unittest.skipUnless(os.getenv("OEAL_FRIKHA_DQ_PDF"),"exact operator-local VOR required")
    def test_actual_source_and_cap(self):
        self.assertEqual(f.verify_source_core(os.environ["OEAL_FRIKHA_DQ_PDF"]),
                         "empty or oversized input")

    @unittest.skipUnless(os.getenv("OEAL_FRIKHA_DQ_PDF"),"exact operator-local VOR required")
    def test_actual_source_replay(self):
        r=f.run(os.environ["OEAL_FRIKHA_DQ_PDF"])
        self.assertTrue(r["dq_subsystem_only"])
        self.assertFalse(r["full_six_phase_normalization_resolved"])
        self.assertFalse(r["source_thd_reproduced"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["scientific_acceptance"])
        rows=r["nonlinear_dq_cases"]
        self.assertEqual(len(rows),11)
        self.assertEqual(r["dq_holds"],1807)
        self.assertEqual([q["failure"]["tick"] for q in rows if q["failure"]],[3,1,1,1,1])
        self.assertTrue(all(q["failure"]["reason"]==
                     "native: outside identified quadrant/current domain"
                     for q in rows if q["failure"]))
        self.assertLess(max(q["max_independent_flux_state_A"] for q in rows),2e-9)
        self.assertTrue(all(q["tail"] is None for q in rows if q["failure"]))
        self.assertAlmostEqual(rows[0]["tail"]["conditional_balanced_phase_rms_A"],50.,places=5)
        self.assertAlmostEqual(rows[2]["tail"]["conditional_balanced_phase_rms_A"],50.,places=5)
        self.assertGreater(rows[2]["tail"]["mean_voltage_V"][1]-
                           rows[0]["tail"]["mean_voltage_V"][1],.25)
        self.assertEqual([q["source_measured_mean_inside_map_domain"]
                         for q in r["source_table13_static"]],[False,True,True])
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        self.assertEqual(f.sha(raw),
                         "53ca134d89647351d45c339884a9063e01f7b7363c4ebca258ac99249124b30a")


if __name__=="__main__":
    unittest.main()
