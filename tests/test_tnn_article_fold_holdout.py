"""Measured TNN paper-fold independent-rate holdout; optional SciPy."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import tnn_article_fold_holdout as m

LOCAL = all(os.getenv(k) for k in ("OEAL_TNN_CSV","OEAL_TNN_PROTOCOL_RESULT","OEAL_TNN_PRIOR"))
SCIPY = bool(importlib.util.find_spec("scipy"))


class TNNArticleFoldTests(unittest.TestCase):
    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve()/"result"
            m.publish(p,b"reviewed",False)
            m.publish(p,b"reviewed",True)
            with self.assertRaises(ValueError):
                m.publish(p,b"alter",False)
            with self.assertRaises(ValueError):
                m.publish(p,b"alter",True)
            with self.assertRaises(ValueError):
                m.exact(p,8,"0"*64)
            link=p.with_name("link")
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                m.exact(link,8,m.sha(b"reviewed"))

    @unittest.skipUnless(LOCAL,"reviewed local sources absent")
    def test_exact_protocol_and_prior(self):
        declared, prior = m.pinned_inputs(os.environ["OEAL_TNN_PROTOCOL_RESULT"],
                                          os.environ["OEAL_TNN_PRIOR"])
        self.assertEqual(declared["profiles"],59)
        self.assertEqual(declared["samples"],1145345)
        self.assertEqual(len(prior["train_ids"]),65)
        self.assertFalse(set(declared["ids"])&set().union(*map(set,m.GROUPS.values())))

    @unittest.skipUnless(LOCAL and SCIPY,"reviewed local assets and optional SciPy required")
    def test_actual_measured_holdout(self):
        r=m.analyze(os.environ["OEAL_TNN_CSV"],os.environ["OEAL_TNN_PROTOCOL_RESULT"],
                    os.environ["OEAL_TNN_PRIOR"])
        self.assertEqual(r["train_rows"],1145345)
        self.assertEqual(len(r["train_ids"]),59)
        self.assertEqual([g["transitions"] for g in r["heldout_measured_groups"]],
                         [67656,53904,63901])
        self.assertLess(max(r["native_independent_transition_max"]),1e-12)
        self.assertLess(max(r["max_stable_eigenvalue_real_per_s"]),0)
        self.assertIn("stator_tooth",r["reciprocal_fit"]["near_lower_or_upper_capacity_bound"])
        self.assertEqual(len(r["one_sided_edges"]),4)
        for g in r["heldout_measured_groups"]:
            for row in g["sample_weighted_rmse_C"][:2]:
                self.assertTrue(all(x<y for x,y in zip(
                    row,g["sample_weighted_rmse_C"][2],strict=True,
                )))
            for p in g["per_profile"]:
                self.assertLess(max(p["exact_series_max_C"]),1e-8)
        self.assertGreater(r["heldout_measured_groups"][1]["max_abs_C"][1][3],16)
        for k in ("source_pdf_binary_verified","heldout_model_selection_or_tuning",
                  "heldout_used_for_scaling","source_author_model_or_training_reproduced",
                  "hardware_acceptance","prior_65_train_context_same_training"):
            self.assertFalse(r[k])
