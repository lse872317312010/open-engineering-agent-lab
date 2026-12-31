"""Source-indexed private Zhao aggregate only, no simulation or source I/O."""
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zhao_observer_epoch_evidence as p
from tools.workbench.paper_experiments import render_catalog


class TestZhaoObserverEpochPanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(x for x in self.doc["entries"] if x["doi"] == p.DOI)
        self.manifest = next(x for x in load_manifest()["entries"] if x["doi"] == p.DOI)

    def test_negative_default(self):
        for row,manifest in ((dict(self.row, label="fake"),self.manifest),
                             (self.row,dict(self.manifest,label="fake"))):
            with self.assertRaises(ValueError):
                p.load_zhao_observer_epoch_projection("bad",p.RESULT_SHA,row,manifest)
        with self.assertRaises(ValueError):
            render_catalog(self.doc,zhao_observer_epoch_evidence=("bad",))
        with self.assertRaises(ValueError):
            render_catalog(self.doc,zhao_observer_epoch_evidence=("bad","0"*64))
        default = render_catalog(self.doc,include_historical=True)
        self.assertNotIn('data-local-evidence="zhao-observer-epoch"',default)

    def test_actual_projection(self):
        path = os.environ.get("OEAL_ZHAO_OBSERVER_EPOCH_JSON")
        if not path:
            self.skipTest("reviewed operator-local aggregate required")
        r = p.load_zhao_observer_epoch_projection(path,p.RESULT_SHA,self.row,self.manifest)
        panel = p.render_local_zhao_observer_epoch(r)
        self.assertIn("22,846",panel)
        self.assertIn("反转及零速为源范围外",panel)
        self.assertIn("未读取原PDF",panel)
        self.assertNotIn("<script",panel)
        self.assertNotIn("<img",panel)
        self.assertNotIn(path,panel)
        with tempfile.TemporaryDirectory() as d:
            link = Path(d).resolve()/"linked.json"
            link.symlink_to(Path(path).resolve())
            with self.assertRaises(ValueError):
                p.load_zhao_observer_epoch_projection(link,p.RESULT_SHA,self.row,self.manifest)
        h = render_catalog(self.doc,include_historical=True,frontier_evidence_index=True,
                           zhao_observer_epoch_evidence=(path,p.RESULT_SHA))
        self.assertIn(panel,h)
        self.assertEqual(h.count('data-frontier-scoped="1"'),2)
        self.assertEqual(h.count('data-frontier-unknown="1"'),544)
        self.assertNotIn('data-local-evidence="zhao-hold-source-display"',h)
