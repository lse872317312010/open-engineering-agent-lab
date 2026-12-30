import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_yu_lns_dpcc as y
from oeal.paper_source import ingest_source


class YuSourceTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            y.load_source(Path(__file__))

    @unittest.skipUnless(os.getenv("OEAL_YU_LNS_PDF"),"operator-local exact Yu VOR required")
    def test_actual_source(self):
        p=Path(os.environ["OEAL_YU_LNS_PDF"])
        with self.assertRaisesRegex(ValueError,"oversized"):
            ingest_source(p,citation=y.DOI)
        r=y.load_source(p)
        self.assertEqual(r["source_current_hz"],6000.)
        self.assertEqual(r["source_speed_hz"],1000.)
        self.assertEqual(r["source_load_duration_s"],4.)
        self.assertEqual(r["table1"]["inertia_kg_m2"],164.33e-6)
        self.assertEqual(r["table2_thd_percent"][-1],[4.55,7.13,12.15])
        self.assertEqual(r["table3_improvement_percentage_points"][-1],[1.03,1.25,1.12])
        self.assertEqual(r["table3_discrepancies"],[
            dict(method="LNS1",ratio=.3,calculated=1.03,reported=1.02)])
        self.assertEqual(r["raw_rows"],0)

    def test_branches(self):
        for name,pair in y.SETTINGS.items():
            for params in pair:
                for x in (1.,4.,9.,10.):
                    self.assertEqual(y.injection(-x,params),-y.injection(x,params),name)
        for params in ((-1.,),(.2,1.,4.),(40.,40.,180.,.5,9.,4.)):
            with self.assertRaises(ValueError):
                y.injection(1.,params)
        with self.assertRaises(ValueError):
            y.injection(math.nan,(1.,))
        r=y.audit(y.model())
        self.assertLess(max(x["corrected_error_v"] for x in r["eq12"]),1e-12)
        self.assertGreater(max(x["literal_error_v"] for x in r["eq12"]),1.)
        self.assertAlmostEqual(r["eq15_flux_only_missing_term_v"],math.pi/2)
        self.assertEqual(len(r["boundaries"]),6)
        self.assertEqual(r["boundaries"][0]["jump"],-280.)
        self.assertTrue(all(not x["first_equality_met"] and not x["second_equality_met"]
                            for x in r["sufficient_hypotheses"]))

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"native PMSM requires NumPy")
    def test_native(self):
        y.verify_core()
        r=y.native(y.model())
        self.assertEqual((r["holds"],r["substeps"]),(18000,144000))
        self.assertEqual(len(r["rows"]),30)
        self.assertFalse(any(x["rejected"] for x in r["rows"]))
        self.assertEqual(sum(x["conditional_tail_pass"] for x in r["rows"]),2)
        self.assertLess(max(x["native_exact_max_a"] for x in r["rows"]),2e-10)
        self.assertLess(max(x["compiler_command_max_v"] for x in r["rows"]),1e-12)
        self.assertLess(max(x["compiler_observer_update_max"] for x in r["rows"]),1e-12)
        a=[x for x in r["rows"] if x["ratio"]==.3 and x["method"]=="LNS2"]
        self.assertGreater(a[0]["tail_rms_a"],5.)
        self.assertGreater(a[1]["tail_rms_a"],9.)
        with patch.dict(y.CORE_PINS,{"src/oeal/algorithm_model.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"core identity"):
                y.verify_core()

    def test_atomic_output(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d).resolve()
            p=d/"out"
            p.symlink_to(d/"nonexistent")
            with patch.object(y,"run",return_value={"a":1}) as run:
                with self.assertRaises(FileExistsError):
                    y.publish(d/"source",p)
                run.assert_not_called()
                p.unlink()
                with patch.object(y.os,"fsync",side_effect=OSError("write failure")):
                    with self.assertRaises(OSError):
                        y.publish(d/"source",p)
                self.assertFalse(list(d.iterdir()))
                y.publish(d/"source",p)
                with self.assertRaises(FileExistsError):
                    y.publish(d/"source",p)
            self.assertEqual(p.read_text(),'{\n  "a": 1\n}\n')


if __name__=="__main__":
    unittest.main()
