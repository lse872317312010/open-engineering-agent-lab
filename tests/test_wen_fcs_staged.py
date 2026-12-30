import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import wen_fcs_staged as w


class WenFcsStaged(unittest.TestCase):
    def test_wrong_source_before_replay(self):
        with patch.object(w,"replay_case") as replay:
            with self.assertRaises(ValueError):
                w.run(Path(__file__))
            replay.assert_not_called()

    def test_source_sign_and_pole(self):
        r=w.source_conflicts()
        self.assertTrue(np.allclose(r["fig6"]["model_minus_plant_mH"],[-10.8,19.85]))
        self.assertTrue(np.allclose(r["fig7"]["model_minus_plant_mH"],[10.8,-19.85]))
        self.assertEqual(r["fig7"]["source_final_literal_dq_mH_approx"],[-20.,10.])
        self.assertEqual(r["fig7"]["source_final_if_display_labels_swapped_mH_approx"],[10.,-20.])
        self.assertAlmostEqual(r["source_characteristic"]["exact_first_order_zoh_pole"],
                               math.exp(-.1))
        self.assertNotEqual(r["source_characteristic"]["polynomial_roots"][1],
                            r["source_characteristic"]["stated_pole"])

    def test_estimator_domain_and_rebase_identity(self):
        with self.assertRaisesRegex(ValueError,"nonpositive"):
            w.active_model(np.array([.01,.02]),np.array([.01,0.]),1)
        initial=np.array([.0108,.05955])
        true=initial-np.array([w.LD,w.LQ])
        current=true/2
        x=np.array([[1.,2.],[3.,4.]])
        error=x@(true-current)
        self.assertTrue(np.allclose(error,x@current))
        self.assertTrue(np.allclose(error+x@current,x@true))
        q,p,clip,err=w.update(np.zeros(2),np.eye(2)*1e4,np.eye(2),np.array([1.,-1.]))
        self.assertEqual(clip,1)
        np.testing.assert_allclose(q,[w.LD/2,-w.LQ/2])
        self.assertTrue(np.all(np.linalg.eigvalsh(p)>0))
        self.assertLess(err,1e-10)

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
                self.assertFalse(list(root.glob(".wen-fcs-stage-*")))
                p.unlink()
                with patch.object(w.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        w.publish(root/"source",p)
                self.assertFalse(list(root.iterdir()))
                w.publish(root/"source",p)
            self.assertEqual(p.read_text(),'{\n  "n": 1\n}\n')

    @unittest.skipUnless(os.getenv("OEAL_WEN_FCS_PDF"),"exact operator-local PDF required")
    def test_actual_source_and_core(self):
        w.source_and_core(os.environ["OEAL_WEN_FCS_PDF"])

    @unittest.skipUnless(os.getenv("OEAL_WEN_FCS_PDF"),"exact operator-local PDF required")
    def test_actual_replay(self):
        r=w.run(os.environ["OEAL_WEN_FCS_PDF"])
        self.assertEqual(len(r["cases"]),12)
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertTrue(r["native_closed_loop_conditional"])
        self.assertLess(max(q["max_native_exact_A"] for q in r["cases"]),1e-8)
        self.assertLess(max(q["max_cost_error_A2"] for q in r["cases"]),1e-8)
        self.assertLess(max(q["max_rls_reference_H"] for q in r["cases"]),1e-8)
        self.assertEqual(r["source_switches_s"],[1.,1.2])
        self.assertFalse(r["author_R_Vbus_deadtime_known"])
        self.assertEqual(r["total_holds"],160002)
        self.assertEqual(r["total_RLS_updates"],32002)
        cases={(q["model"],q["branch"],q["conditional_resistance_ohm"],q["conditional_bus_V"]):q
               for q in r["cases"]}
        direct=cases["fig6","direct_increment",.3,300.]
        rebased=cases["fig6","rebased_increment",.3,300.]
        self.assertAlmostEqual(direct["stage_metrics"][1]["estimate_mean_mH"][0],-5.4314,places=3)
        self.assertAlmostEqual(rebased["stage_metrics"][1]["estimate_mean_mH"][0],-10.799,places=3)
        self.assertGreater(rebased["stage_metrics"][2]["prediction_rms_A"][1],
                           rebased["stage_metrics"][1]["prediction_rms_A"][1])
        for branch in ("literal_pi_diagonal","opposed_update_sign"):
            q=cases["fig6",branch,.3,300.]
            self.assertEqual(q["failure"]["tick"],10001)
            self.assertIsNone(q["stage_metrics"][1])
            self.assertIsNone(q["stage_metrics"][2])
        adverse=cases["fig7","literal_pi_diagonal",.3,300.]
        self.assertEqual(adverse["clipped_updates"],4000)
        self.assertGreater(adverse["stage_metrics"][2]["prediction_rms_A"][1],
                           adverse["stage_metrics"][0]["prediction_rms_A"][1])
        limited=cases["fig6","direct_increment",.3,150.]
        self.assertLess(limited["stage_metrics"][2]["prediction_rms_A"][1],
                        limited["stage_metrics"][0]["prediction_rms_A"][1])
        self.assertGreater(limited["stage_metrics"][2]["tracking_rms_A"][1],
                           limited["stage_metrics"][0]["tracking_rms_A"][1])
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        self.assertEqual(w.sha(raw),
                         "f5e319438f353ac0ec8a7d43af142f3eb9ad58ea1aca085184639786d874c1aa")


if __name__=="__main__":
    unittest.main()
