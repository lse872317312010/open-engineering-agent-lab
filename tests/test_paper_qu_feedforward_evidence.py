"""Source/aggregate identity, additive route and fail-closed local panel tests."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_qu_feedforward_evidence as panel
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_qu_double_position_evidence import RESULT_SHA as OLD_SHA


class TestQuFeedforwardPanel(unittest.TestCase):
    def test_default_and_forged_rows(self):
        doc=catalog(doi=panel.DOI)
        row=doc['entries'][0]
        self.assertNotIn('qu-feedforward-derived',render_catalog(doc))
        for bad in (dict(row,label='forged'),dict(row,source_url='https://example.org'),
                    dict(row,remaining_gate='forged'),dict(row,queue_match='not_in_queue')):
            with self.assertRaisesRegex(ValueError,'canonical Qu Fig12 row differs'):
                panel.load_qu_feedforward_projection('missing',panel.RESULT_SHA,'missing',bad)
        with self.assertRaisesRegex(ValueError,'result digest required'):
            panel.load_qu_feedforward_projection('missing','0'*64,'missing',row)
        with self.assertRaises(ValueError):
            render_catalog(doc,qu_feedforward_evidence=('missing','missing'))
        with patch.object(panel,'MANIFEST_SHA','0'*64),self.assertRaisesRegex(
                ValueError,'manifest differs'):
            panel.load_qu_feedforward_projection('missing',panel.RESULT_SHA,'missing',row)

    @unittest.skipUnless(os.getenv('OEAL_QU_FEEDFORWARD_RESULT')
                         and os.getenv('OEAL_QU_FEEDFORWARD_PDF')
                         and os.getenv('OEAL_QU_PREVIOUS_RESULT'),'exact local artifacts absent')
    def test_actual_coexistence_and_negatives(self):
        result=Path(os.environ['OEAL_QU_FEEDFORWARD_RESULT']).absolute()
        pdf=Path(os.environ['OEAL_QU_FEEDFORWARD_PDF']).absolute()
        old=Path(os.environ['OEAL_QU_PREVIOUS_RESULT']).absolute()
        doc=catalog(doi=panel.DOI)
        row=doc['entries'][0]
        newopt=(result,panel.RESULT_SHA,pdf)
        oldopt=(old,OLD_SHA,pdf)
        actual=panel.load_qu_feedforward_projection(*newopt,row)
        fragment=panel.render_local_qu_feedforward(actual)
        for phrase in ('0.006060171','448000','4个拒绝','Fig.12 实际速度及负载未知',
                       '未复现源84.4%','未运行','归一化未知',panel.RESULT_SHA):
            self.assertIn(phrase,fragment)
        for phrase in (str(result),str(pdf),'<script','<iframe','file://','data:image'):
            self.assertNotIn(phrase,fragment)
        with patch('oeal.multiphysics.rk4',side_effect=AssertionError('no replay')):
            old_page=render_catalog(doc,qu_evidence=oldopt)
            both=render_catalog(doc,qu_evidence=oldopt,qu_feedforward_evidence=newopt)
        self.assertEqual(both.count(fragment),1)
        self.assertEqual(both.replace(fragment,''),old_page)
        joined=copy.deepcopy(doc)
        joined['queue_sha256']='a'*64
        joined['entries'][0].update(queue_match='matched',queue_metadata=dict(
            doi=panel.DOI,title='Metadata only',year=2026,evidence_level='metadata_only'))
        with self.assertRaises(ValueError):
            panel.load_qu_feedforward_projection(*newopt,joined['entries'][0])
        self.assertIn(fragment,render_catalog(joined,qu_feedforward_evidence=newopt))
        self.assertEqual(joined['entries'][0]['queue_match'],'matched')
        forged=copy.deepcopy(joined)
        forged['entries'][0]['scope']='forged'
        with self.assertRaises(ValueError):
            render_catalog(forged,qu_feedforward_evidence=newopt)
        with tempfile.TemporaryDirectory() as d:
            temp=Path(d).resolve()
            original=pdf.read_bytes()
            wrong=temp/'bad.pdf'
            wrong.write_bytes(b'%PDF-incorrect')
            with self.assertRaisesRegex(ValueError,'source bytes differ'):
                panel.load_qu_feedforward_projection(result,panel.RESULT_SHA,wrong,row)
            bad=temp/'bad.json'
            bad.write_bytes(result.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'aggregate bytes differ'):
                panel.load_qu_feedforward_projection(bad,panel.RESULT_SHA,pdf,row)
            alias=temp/'linked.pdf'
            alias.symlink_to(pdf)
            with self.assertRaises(ValueError):
                panel.load_qu_feedforward_projection(result,panel.RESULT_SHA,alias,row)
            alias.unlink()
            self.assertEqual(pdf.read_bytes(),original)
        with patch.object(panel,'PINS',dict(panel.PINS, **{panel.ENTRY:'0'*64})):
            with self.assertRaisesRegex(ValueError,'runtime code differs'):
                panel.load_qu_feedforward_projection(*newopt,row)
        altered=copy.deepcopy(actual)
        altered['independent_hardware_acceptance']=True
        with self.assertRaises(ValueError):
            panel._validate(altered)


if __name__=='__main__':
    unittest.main()
