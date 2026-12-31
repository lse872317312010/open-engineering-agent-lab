"""Matched scope and exclusive output, no ground-truth inference."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import sorrentino_reversal_scope as b


class SorrentinoReversal(unittest.TestCase):
    def test_matching(self):
        data=dict(v=np.array([.04,-.04,.04,-.04,.04,-.04,.04,0.]),
                  s=np.array([.01,.02,.01,.07,.01,.02,.01,.02]),
                  a=np.array([0.,0.,0.,0.,0.,0.,2.,0.]),
                  im=np.zeros(8),edges=np.array([0,3,5,8]),c=np.array([0,0,0,1,1,2,2,2]))
        strict,coverage=b.pair_indices(data,1.)
        self.assertEqual(strict,[(0,0,0,0,1)])
        self.assertEqual(coverage["unmatched_eligible"],4)
        broad,coverage=b.pair_indices(data,10.)
        self.assertEqual(broad,[(0,0,0,0,1),(2,0,0,6,5)])
        self.assertEqual(coverage["matched_pairs"],2)
        # Effort cannot steer pairing, except the declared validity guard.
        data["im"][:]=np.array([1.,-1.,2.,-2.,3.,-3.,4.,-4.])
        self.assertEqual(b.pair_indices(data,10.)[0],broad)
        with self.assertRaises(ValueError):
            b.pair_indices(data,2.)
        data["edges"]=np.arange(9)
        self.assertFalse(b.pair_indices(data,10.)[0])

    def test_no_transfer(self):
        no=dict(groups=[])
        yes=dict(groups=[dict(position_bin=0,speed_bin=0,pairs=1,model={})])
        result=b.compare_groups(yes,no)
        self.assertEqual(result["common_bins"],0)
        self.assertEqual(result["sine_only_bins"],1)
        self.assertTrue(all(x["odd_bin_median_transfer_RMS_Nm"] is None
                            for x in result["model"].values()))

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            out=p/"fresh.json"
            args=[str(source),"--out",str(out)]
            with patch.object(b,"replay",return_value={"ok":True}):
                b.main(args)
                b.main(args+["--verify-only"])
                with self.assertRaises(ValueError):
                    b.main(args)
                out.write_text("tamper")
                with self.assertRaises(ValueError):
                    b.main(args+["--verify-only"])
            bad=p/"bad.json"
            with patch.object(b,"replay",return_value={"ok":True}),patch.object(
                b.atom,"write_stage",side_effect=OSError("injected")
            ):
                with self.assertRaises(OSError):
                    b.main([str(source),"--out",str(bad)])
            self.assertFalse(bad.exists())
            self.assertFalse(list(p.glob(".sorrentino-reversal-stage-*")))

    def test_parent_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            source=p/"source"
            source.mkdir()
            target=p/"target"
            target.mkdir()
            other=p/"other"
            other.mkdir()
            original=p/"original"
            def substitute(_):
                target.rename(original)
                target.symlink_to(other,target_is_directory=True)
                return {"ok":True}
            with patch.object(b,"replay",side_effect=substitute):
                with self.assertRaises((OSError,ValueError)):
                    b.main([str(source),"--out",str(target/"bad.json")])
            self.assertFalse((other/"bad.json").exists())
            self.assertFalse((original/"bad.json").exists())

    @unittest.skipUnless(os.getenv("OEAL_SORRENTINO_REVERSAL_RESULT"),"private aggregate absent")
    def test_reviewed_aggregate(self):
        r=json.loads(Path(os.environ["OEAL_SORRENTINO_REVERSAL_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"],b.check_code())
        self.assertEqual(r["core_pins"],b.PINS)
        self.assertEqual(r["source_sha256"],{k:v[1] for k,v in b.s.PINS.items()})
        self.assertTrue(r["source_is_author_preprint_not_vor"])
        self.assertFalse(r["source_joint_load_truth_available"])
        self.assertFalse(r["original_pinn_recovered"])
        self.assertFalse(r["independent_hardware_acceptance"])
        for g,expected in (("1.0",2410),("10.0",7692)):
            x=r["rows"]["sinusoid.mat"][g]
            self.assertEqual(x["pair_count"],expected)
            self.assertEqual(x["coverage"]["eligible"],2*expected+x["coverage"]["unmatched_eligible"])
            self.assertLess(x["compiler_error_Nm"],1e-10)
            for group in x["summary"].values():
                self.assertEqual(group["scv_abs"]["abs_odd_less_than_uncorrected"],expected)
                self.assertEqual(group["wrong_motor_velocity"]["modeled_negative_friction_power_samples"],
                                 2*expected)
            self.assertEqual(r["rows"]["ramp.mat"][g]["status"],"no_matches")
            self.assertEqual(r["transfer"][g]["common_bins"],0)
