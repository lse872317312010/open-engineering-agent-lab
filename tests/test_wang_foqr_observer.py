import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import wang_foqr_observer as w


class WangFoqrObserver(unittest.TestCase):
    def test_wrong_source_before_plant(self):
        with patch.object(w,"plant_trace") as trace:
            with self.assertRaises(ValueError):
                w.run(Path(__file__))
            trace.assert_not_called()

    def test_source_bandwidth_and_continuous_coupling(self):
        wr=6*300*2*math.pi*4/60
        wc,width,actual=w.matched_wc(wr)
        self.assertAlmostEqual(width,2*.01*wr,places=8)
        self.assertAlmostEqual(actual,width,places=8)
        self.assertGreater(wc,.01*wr)
        q=w.continuous_coupled("ioqr_tustin",wr,.01*wr)
        self.assertFalse(q["stable"])
        self.assertAlmostEqual(q["max_real_s_per_s"],10.4679998,places=6)
        self.assertGreater(q["min_unstable_normalized_numerator"],1e-3)
        self.assertLess(q["independent_root_diff_per_s"],1e-8)
        q=w.continuous_coupled("foqr_matched",wr,wc)
        self.assertFalse(q["stable"])
        self.assertLess(q["min_root_arg_deg"],18.)
        self.assertEqual(q["unstable_count"],2)
        self.assertGreater(q["min_unstable_normalized_numerator"],1e-3)

    def test_printed_operator_and_coupled_gate(self):
        wr=6*300*2*math.pi*4/60
        io,*_=w.stability("ioqr_tustin",wr)
        self.assertLess(io["isolated_discrete_pole_radius"],1.)
        self.assertGreater(io["coupled_discrete_pole_radius"],1.)
        self.assertFalse(io["stable_conditional"])
        fo,*_=w.stability("foqr_matched",wr)
        self.assertGreater(fo["isolated_discrete_pole_radius"],1.03)
        self.assertGreater(fo["coupled_discrete_pole_radius"],1.03)
        self.assertLess(fo["passband_matching"]["root_factor_max_difference"],1e-5)
        high,*_=w.stability("foqr_matched",6*2000*2*math.pi*4/60)
        self.assertTrue(high["stable_conditional"])
        self.assertTrue(high["continuous_coupled"]["stable"])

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
                self.assertFalse(list(root.glob(".foqr-stage-*")))
                p.unlink()
                with patch.object(w.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        w.publish(root/"source",p)
                self.assertFalse(list(root.iterdir()))
                w.publish(root/"source",p)
            self.assertEqual(p.read_text(),'{\n  "n": 1\n}\n')

    @unittest.skipUnless(os.getenv("OEAL_FOQR_OBSERVER_PDF"),"exact operator-local PDF required")
    def test_actual_source_and_core(self):
        self.assertEqual(w.verify_source_core(os.environ["OEAL_FOQR_OBSERVER_PDF"]),
                         "empty or oversized input")

    @unittest.skipUnless(os.getenv("OEAL_FOQR_OBSERVER_PDF"),"exact operator-local PDF required")
    def test_actual_replay(self):
        r=w.run(os.environ["OEAL_FOQR_OBSERVER_PDF"])
        self.assertEqual(len(r["cases"]),21)
        self.assertEqual(sum(q["observer"] is None for q in r["cases"]),12)
        self.assertEqual(sum(q["holds"] for q in r["native_traces"]),9600)
        self.assertEqual(sum(q["observer"]["observer_ticks"] for q in r["cases"]
                             if q["observer"]),28800)
        self.assertLess(max(q["native_exact_max_A"] for q in r["native_traces"]),3e-10)
        self.assertLess(max(q["observer"]["max_history_vs_state_A"] for q in r["cases"]
                            if q["observer"]),1e-8)
        self.assertFalse(r["full_sensorless_control"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        i={(q["rpm"],q["stability"]["branch"]):q for q in r["cases"]}
        for rpm in (300,600):
            for branch in w.BRANCHES[1:]:
                self.assertIsNone(i[rpm,branch]["observer"])
        high_eso=i[2000,"eso"]["observer"]
        high_io=i[2000,"ioqr_tustin"]["observer"]
        high_fo=i[2000,"foqr_matched"]["observer"]
        self.assertLess(high_io["emf_tail_sixth_harmonic_V"][0],
                        high_fo["emf_tail_sixth_harmonic_V"][0])
        self.assertLess(high_fo["emf_tail_sixth_harmonic_V"][0],
                        high_eso["emf_tail_sixth_harmonic_V"][0])
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        self.assertEqual(w.sha(raw),
                         "d801a6aee935df72c55df696cd5a6acda2ee03a653e1b7d215bd5c43fd8f820e")


if __name__=="__main__":
    unittest.main()
