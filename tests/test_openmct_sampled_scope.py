import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import openmct_sampled_scope as b


class OpenMCT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=b.replay()

    def test_source_and_clock(self):
        r=self.result
        self.assertEqual(r["source_transcription_sha256"],b.PINS[b.SOURCE])
        self.assertEqual(r["exact_rounds_to_printed"],[True,True])
        self.assertFalse(r["source_original_binary_verified"])
        self.assertFalse(r["source_raw_logs_recovered"])
        self.assertFalse(r["source_measured_comparison_verified"])
        self.assertEqual(r["raw_rows_read"],0)
        self.assertFalse(r["scientific_acceptance"])
        for v in (0,-1,float("inf"),float("nan")):
            with self.assertRaises(ValueError):
                b.zoh(25.59,22.37,v)

    def test_native_and_independent_guard(self):
        r=self.result
        self.assertEqual((r["cases"],r["complete"]),(31,25))
        self.assertEqual((r["native_compiler_holds"],r["normalized_scalar_rk4_substeps"]),
                         (5220,128640))
        for row in r["results"]:
            if row["status"]=="linear_guard":
                self.assertGreaterEqual(row["pole_radius"],1.)
                self.assertEqual(row["holds"],0)
            else:
                self.assertLess(row["independent_matrix_error"],1e-10)
                if row["printed_rounded_plant"]:
                    self.assertIsNone(row["same_hold_rk4_error"])
                    self.assertEqual(row["rk4_substeps"],0)
                else:
                    self.assertLess(row["same_hold_rk4_error"],1e-7)

    def test_retained_counterexamples(self):
        rows=self.result["results"]
        a=next(x for x in rows if x["family"]=="table6_pi"
               and x["period_s"]==.005 and x["mode"]=="matched")
        z=next(x for x in rows if x["family"]=="table6_wrong_ID_clock_gain")
        self.assertGreater(z["normalized_2pct_finite_3s_suffix_s"],2*a["normalized_2pct_finite_3s_suffix_s"])
        c=[x for x in rows if x.get("source_case")=="B" and not x["printed_rounded_plant"]]
        by={x["mode"]:x for x in c}
        self.assertGreater(by["extra_hold"]["normalized_overshoot_percent"],
                           by["matched"]["normalized_overshoot_percent"])
        self.assertEqual(by["feedback_sign"]["status"],"complete")
        self.assertLess(by["feedback_sign"]["normalized_final"],.15)
        self.assertIsNone(by["feedback_sign"]["normalized_2pct_finite_3s_suffix_s"])

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            out=p/"new.json"
            with patch.object(b,"replay",return_value={"ok":True}):
                b.main(["--output",str(out)])
                b.main(["--output",str(out),"--verify-only"])
                with self.assertRaises(ValueError):
                    b.main(["--output",str(out)])
                out.write_text("wrong")
                with self.assertRaises(ValueError):
                    b.main(["--output",str(out),"--verify-only"])
                dangling=p/"alias.json"
                dangling.symlink_to(p/"missing.json")
                with self.assertRaises(ValueError):
                    b.main(["--output",str(dangling)])
            failed=p/"failed.json"
            with (patch.object(b,"replay",return_value={"ok":True}),
                  patch.object(b.atom,"write_stage",side_effect=OSError("injected"))):
                with self.assertRaises(OSError):
                    b.main(["--output",str(failed)])
            self.assertFalse(failed.exists())
            self.assertFalse(list(p.glob(".openmct-stage-*")))


if __name__=="__main__":
    unittest.main()
