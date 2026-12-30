import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import chen_idv_affrls_loop as c


class ChenAffrlsLoop(unittest.TestCase):
    def test_wrong_source_before_plant(self):
        with patch.object(c,"run_case") as case:
            with self.assertRaises(ValueError):
                c.run(Path(__file__))
            case.assert_not_called()

    def test_causal_regression_and_future_rejection(self):
        x0,x1,x2=complex(-1.,2.),complex(-.5,3.),complex(.2,2.7)
        y=c.voltage_euler(x1,x2)-c.voltage_euler(x0,x1)
        aligned=c.regression(x1-x0,x2-x1,"aligned")
        np.testing.assert_allclose(aligned@np.ones(2),[y.real,y.imag],atol=1e-12)
        literal=c.regression(x1-x0,x2-x1,"eq21")
        self.assertGreater(np.linalg.norm(literal@np.ones(2)-[y.real,y.imag]),.01)
        with self.assertRaisesRegex(ValueError,"future Eq24"):
            c.regression(x1-x0,x2-x1,"eq24_future")

    def test_zero_excitation_and_projection(self):
        initial=np.array([2.,2.])
        p=10*np.eye(2)
        theta,nextp,lam,clip,err=c.update(initial,p,np.zeros((2,2)),np.zeros(2))
        np.testing.assert_array_equal(theta,initial)
        np.testing.assert_allclose(nextp,p/c.LAM_MAX)
        self.assertEqual((lam,clip,err),(c.LAM_MAX,0,0.))
        theta,p,lam,clip,err=c.update(initial,p,np.eye(2),np.array([100.,-100.]))
        np.testing.assert_allclose(theta,[4.,.2])
        self.assertEqual(clip,1)
        self.assertEqual(lam,c.LAM_MIN)
        self.assertLess(err,1e-10)

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            p=root/"out"
            p.symlink_to(root/"missing")
            with patch.object(c,"run",return_value={"n":1}) as run:
                with self.assertRaises(FileExistsError):
                    c.publish(root/"source",p)
                run.assert_not_called()
                p.unlink()
                real_link=os.link

                def race(a,b,**kw):
                    p.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(c.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        c.publish(root/"source",p)
                self.assertTrue(p.is_symlink())
                self.assertFalse(list(root.glob(".chen-affrls-stage-*")))
                p.unlink()
                with patch.object(c.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        c.publish(root/"source",p)
                self.assertFalse(list(root.iterdir()))
                c.publish(root/"source",p)
            self.assertEqual(p.read_text(),'{\n  "n": 1\n}\n')

    @unittest.skipUnless(os.getenv("OEAL_CHEN_AFFRLS_PDF"),"exact local VOR required")
    def test_actual_source_and_core(self):
        r=c.source_core(os.environ["OEAL_CHEN_AFFRLS_PDF"])
        self.assertEqual(r["source_load_torque_nm"],.5)
        self.assertEqual(r["source_speed_rpm"],1500)

    @unittest.skipUnless(os.getenv("OEAL_CHEN_AFFRLS_PDF"),"exact local VOR required")
    def test_actual_replay(self):
        r=c.run(os.environ["OEAL_CHEN_AFFRLS_PDF"])
        self.assertEqual(len(r["cases"]),11)
        self.assertEqual(r["total_holds"],16500)
        self.assertEqual(r["total_rk4_substeps"],174000)
        self.assertEqual(r["total_id_updates"],5991)
        self.assertFalse(r["source_eq24_future_row_used_online"])
        self.assertFalse(r["source_affrls_numeric_parameters_known"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertLess(max(q["max_native_exact_A"] for q in r["cases"]),5e-9)
        self.assertLess(max(q["max_eq7_compiler_V"] for q in r["cases"]),1e-10)
        self.assertLess(max(q["max_independent_id_dimensionless"] for q in r["cases"]),1e-8)
        self.assertTrue(all(q["tail_completed_full_case"] for q in r["cases"]))
        for q in r["cases"]:
            rows={(x["voltage_port"],x["regressor"]):x for x in q["offline_id"]}
            o=rows["oracle_euler_equivalent","aligned"]
            self.assertTrue(o["unique_identification"])
            self.assertAlmostEqual(o["estimate_R_ohm"],c.R,places=11)
            self.assertAlmostEqual(o["estimate_L_H"],c.L,places=14)
            self.assertLess(o["true_parameter_RMS_V"],1e-12)
        i={q["branch"]:q for q in r["cases"]}
        self.assertEqual(i["idv_nominal"]["tail_dq_tracking_RMS_A"],
                         i["idv_double_flux"]["tail_dq_tracking_RMS_A"])
        rows={(x["voltage_port"],x["regressor"]):x for x in i["idv_nominal"]["offline_id"]}
        self.assertGreater(rows["oracle_euler_equivalent","eq21"]["true_parameter_RMS_V"],
                           rows["oracle_euler_equivalent","aligned"]["true_parameter_RMS_V"])
        self.assertLess(rows["held_mean_start","eq21"]["true_parameter_RMS_V"],
                        rows["held_mean_start","aligned"]["true_parameter_RMS_V"])
        self.assertEqual(i["affrls_stale_y"]["projected_updates"],1193)
        self.assertGreater(i["affrls_stale_y"]["tail_sampled_torque_peak_to_peak_Nm"],
                           i["idv_double_rl"]["tail_sampled_torque_peak_to_peak_Nm"])
        self.assertLess(i["affrls_dq_mean"]["final_estimate_R_ohm"],.1)
        self.assertLess(i["affrls_eq21_literal"]["tail_dq_tracking_RMS_A"][1],
                        i["affrls_aligned"]["tail_dq_tracking_RMS_A"][1])
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        self.assertEqual(c.sha(raw),
                         "41919485564d57618efae37e2f1aef5c9f3115354d7dc94327dc8a66e38d49bd")


if __name__=="__main__":
    unittest.main()
