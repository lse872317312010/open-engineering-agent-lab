"""Actual operator-local TNN holdout panel tests, no fitting."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_tnn_article_fold_holdout_evidence as p

KEYS=("OEAL_TNN_HOLDOUT_RESULT","OEAL_TNN_CSV","OEAL_TNN_PROTOCOL_RESULT","OEAL_TNN_PRIOR")
LOCAL=all(os.getenv(k) for k in KEYS)


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"]==p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"]==p.DOI),
    )


def assets():
    return tuple(Path(os.environ[k]).absolute() for k in KEYS)


class TNNFoldPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        h,c=rows()
        p._bind(h,c)
        with self.assertRaises(ValueError):
            p._bind(h,next(v for v in catalog()["entries"] if v["doi"]==p.DOI))
        with self.assertRaises(ValueError):
            p.load_tnn_article_fold_holdout_projection("","0"*64,"","","",h,c)
        h["group"]="A"
        with self.assertRaises(ValueError):
            p._bind(h,c)

    @unittest.skipUnless(LOCAL,"reviewed operator-local source assets absent")
    def test_actual_display(self):
        res,csv,proto,old=assets()
        h,c=rows()
        r=p.load_tnn_article_fold_holdout_projection(res,p.RESULT_SHA,csv,proto,old,h,c)
        html=p.render_local_tnn_article_fold_holdout(r)
        self.assertEqual(html,p.render_local_tnn_article_fold_holdout(r))
        for needle in ("185,461","1,145,345","16.362/16.416","67", "4.592","4.595",
                       "0.01下限","四条单侧","完整10档案","原PDF字节核验仍待完成",p.RESULT_SHA):
            self.assertIn(needle,html)
        for needle in (*map(str,assets()),"<script","<img","file://","data:image"):
            self.assertNotIn(needle,html)
        for k in ("heldout_model_selection_or_tuning","heldout_used_for_scaling",
                  "source_author_model_or_training_reproduced","hardware_acceptance"):
            v=copy.deepcopy(r)
            v[k]=True
            with self.assertRaises(ValueError):
                p._validate(v)
        v=copy.deepcopy(r)
        v["train_ids"][0]=60
        with self.assertRaises(ValueError):
            p._validate(v)

    @unittest.skipUnless(LOCAL,"reviewed operator-local source assets absent")
    def test_tamper_links(self):
        res,csv,proto,old=assets()
        h,c=rows()
        with tempfile.TemporaryDirectory() as d:
            q=Path(d).resolve()/"result"
            q.write_bytes(res.read_bytes()[:-1]+b"x")
            with self.assertRaises(ValueError):
                p.load_tnn_article_fold_holdout_projection(q,p.RESULT_SHA,csv,proto,old,h,c)
            q.unlink()
            q.symlink_to(csv)
            with self.assertRaises(ValueError):
                p._data_digest(q)
            q.unlink()
            q.symlink_to(proto)
            with self.assertRaises(ValueError):
                p.source.pinned_inputs(q,old)
