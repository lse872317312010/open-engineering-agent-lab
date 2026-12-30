"""BAM measured momentum fit and complete-log heldout source checks."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import bam_erob_momentum_holdout as m

LOCAL=os.getenv("OEAL_BAM_EROB_SOURCE")
SCIPY=bool(importlib.util.find_spec("scipy"))


class BAMMomentumHoldoutTests(unittest.TestCase):
    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/"result"
            m.publish(p,b"reviewed",False)
            m.publish(p,b"reviewed",True)
            with self.assertRaises(ValueError):
                m.publish(p,b"alter",False)
            with self.assertRaises(ValueError):
                m.publish(p,b"alter",True)

    @unittest.skipUnless(LOCAL,"exact local BAM source absent")
    def test_actual_split(self):
        raw=m.source.source_bytes(Path(LOCAL).absolute())
        groups=m.split(m.source.parse_logs(raw["erob80_100.tgz"]))
        self.assertEqual([len(v) for v in groups.values()],[39,6,13,2])
        self.assertFalse(any(r[1]==19.6 or r[2]==100 for r in groups["train"]))
        X,y,j,ex,gap=m.integrals(groups["train"])
        self.assertEqual(X.shape,(2853,4))
        self.assertEqual(len(y),len(j))
        self.assertEqual(ex,{"disabled":720,"near_zero_or_reversal":1107})
        self.assertLess(gap,1e-12)

    @unittest.skipUnless(LOCAL and SCIPY,"exact local source and optional SciPy required")
    def test_actual_fit_and_forward(self):
        r=m.analyze(LOCAL)
        self.assertEqual(r["split_log_counts"],{"train":39,"mass_only":6,"gain_only":13,"both":2})
        self.assertEqual(r["fit_train_summary"]["accepted_windows"],2853)
        self.assertEqual(r["heldout_full_summary"]["accepted_windows"],1548)
        self.assertEqual(r["heldout_full_summary"]["excluded"],
                         {"disabled":240,"near_zero_or_reversal":732})
        self.assertAlmostEqual(r["fit_parameters"]["kt"],8.25073296,places=6)
        self.assertLess(r["fit_train_summary"]["independent_parameter_max_abs"],1e-8)
        models={x["label"]:x for x in r["heldout_forward_rollouts"]}
        self.assertTrue(all(x["status"]=="completed" and x["ticks"]==126000
                            for x in models.values()))
        self.assertLess(models["fit_measured_current"]["compiler_max_abs"],1e-10)
        self.assertGreater(models["fit_zero_friction"]["mae_rad"],3.)
        self.assertGreater(models["fit_wrong_demand_port"]["mae_rad"],
                           models["fit_measured_current"]["mae_rad"])
        self.assertLess(models["author_M1_unknown_split"]["mae_rad"],
                        models["fit_measured_current"]["mae_rad"])
        for k in ("train_fit_uses_heldout","author_original_membership_known",
                  "measured_flux_or_friction_torque_truth_available","author_optimizer_reproduced",
                  "physical_cause_identified","full_paper_acceptance","hardware_acceptance"):
            self.assertFalse(r[k])
