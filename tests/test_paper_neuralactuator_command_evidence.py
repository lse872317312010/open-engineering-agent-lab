import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_neuralactuator_command_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE=os.getenv("OEAL_NAD_SUBSET_ARCHIVE")
RESULT=os.getenv("OEAL_NAD_COMMAND_RESULT")
INDEX=r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class NeuralCommandPanel(unittest.TestCase):
    def test_default_and_identity(self):
        c=catalog()
        with patch.object(w,"load_neuralactuator_command_projection",side_effect=AssertionError):
            page=render_catalog(c,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(c,include_historical=True))
        for opt in (("a","b"),("a","b",""),("a","b","c","d")):
            with self.assertRaises(ValueError):
                render_catalog(c,neuralactuator_command_evidence=opt)
        row=next(x for x in c["entries"] if x["doi"]==w.DOI)
        raw=next(x for x in load_manifest()["entries"] if x["doi"]==w.DOI)
        for fr,fm in ((dict(row,label="forged"),raw),(row,dict(raw,scope="forged"))):
            with self.assertRaises(ValueError):
                w.load_neuralactuator_command_projection("x",w.RESULT_SHA,"y",fr,fm)
        forged=copy.deepcopy(c)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,neuralactuator_command_evidence=("x",w.RESULT_SHA,"y"))

    @unittest.skipUnless(SOURCE and RESULT,"exact reviewed source and result")
    def test_actual(self):
        c=catalog()
        opts=dict(neuralactuator_command_evidence=(RESULT,w.RESULT_SHA,SOURCE),
                  include_historical=True)
        with patch.object(w.b,"run",side_effect=AssertionError), patch.object(
                w.b.prior,"fit",side_effect=AssertionError):
            page=render_catalog(c,frontier_evidence_index=True,**opts)
            normal=render_catalog(c,**opts)
        self.assertEqual(re.sub(INDEX,"",page),normal)
        self.assertEqual(page.count('data-historical-gate="'),240)
        for phrase in ("1626个−999均为无测量标签","175行唯一、367行多候选","不是同步采样",
                       "3958个候选对","118</td>","不改变四级门槛"):
            self.assertIn(phrase,page)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for dimension in ("algorithm","native","publication","hardware"):
            self.assertIn(
                f'<td data-frontier-dimension="{dimension}"><span data-frontier-unknown="1">',
                row.group(1))
        self.assertNotIn(SOURCE,page)
        self.assertNotIn(RESULT,page)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json"
            p.write_bytes(Path(RESULT).read_bytes()+b" ")
            link=Path(d)/"link.json"
            link.symlink_to(Path(RESULT).absolute())
            for opt in ((p,w.RESULT_SHA,SOURCE),(link,w.RESULT_SHA,SOURCE),
                        (RESULT,"0"*64,SOURCE),(RESULT,w.RESULT_SHA,p)):
                with self.assertRaises(ValueError):
                    render_catalog(c,neuralactuator_command_evidence=opt)
