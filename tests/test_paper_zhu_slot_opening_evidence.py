import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zhu_slot_opening_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER='data-local-evidence="zhu-slot-opening"'


def rows():
    a,b=(next(r for r in d["entries"] if r["doi"]==e.DOI) for d in (catalog(),load_manifest()))
    c=next(r for r in classic_inventory()[0] if r["id"]=="4.4")
    return a,b,c


class Contract(unittest.TestCase):
    def test_identity_route(self):
        c,m,h=rows()
        for a,b,z,s in (
            (dict(c,remaining_gate="forged"),m,h,e.RESULT_SHA),
            (c,dict(m,remaining_gate="forged"),h,e.RESULT_SHA),
            (c,m,dict(h,hardware_gate="forged"),e.RESULT_SHA),
            (c,m,h,"0"*64),(c,m,h,e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_zhu_slot_opening_projection("/missing",s,a,b,z)
        d=catalog()
        old=render_catalog(d,include_historical=True)
        self.assertNotIn(MARKER,old)
        with patch.object(e,"load_zhu_slot_opening_projection") as load:
            for opt,hist in ((("a",),True),(("a","b"),False)):
                with self.assertRaises(ValueError):
                    render_catalog(d,include_historical=hist,zhu_slot_opening_evidence=opt)
            load.assert_not_called()
            from tools.workbench import paper_zhu_slot_factor_evidence as prior
            with patch.object(prior,"load_zhu_slot_factor_projection"), patch.object(
                prior,"render_local_zhu_slot_factor",return_value="<section>old-zhu</section>"
            ), patch.object(
                e,"render_local_zhu_slot_opening",return_value=f"<section {MARKER}>new</section>"
            ):
                joined=render_catalog(
                    d,include_historical=True,zhu_slot_evidence=("a","b","c"),
                    zhu_slot_opening_evidence=("a","b")
                )
                self.assertEqual(joined.count(MARKER),1)
                self.assertEqual(joined.count("old-zhu"),1)
                self.assertLess(joined.index("old-zhu"),joined.index(MARKER))
                load.assert_called_once_with("a","b",c,m,h)
        self.assertEqual(old,render_catalog(d,include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_ZHU_SLOT_OPENING_RESULT"),"exact private aggregate")
    def test_actual(self):
        p=Path(os.environ["OEAL_ZHU_SLOT_OPENING_RESULT"])
        original=hashlib.sha256(p.read_bytes()).hexdigest()
        args=(p,e.RESULT_SHA,*rows())
        with patch(
            "benchmarks.classic_zhu_slot_opening.run",side_effect=AssertionError("no replay")
        ):
            h=e.render_local_zhu_slot_opening(e.load_zhu_slot_opening_projection(*args))
            for token in (
                "并集的外包络","2mm不辨","不证明精确比例","2.7077…4.4222",
                "1.3000…47.0000","9/8相邻增加仍不辨","本轮未取得原PDF字节",
            ):
                self.assertIn(token,h)
            for token in (str(p),"file://","<img","<script"):
                self.assertNotIn(token,h)
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                cat=root/"catalog.json"
                cat.write_text(json.dumps(catalog()),encoding="utf-8")
                output=root/"out.html"
                self.assertEqual(main([
                    "--catalog",str(cat),"--output",str(output),"--include-historical",
                    "--frontier-evidence-index","--local-zhu-slot-opening",str(p),e.RESULT_SHA
                ]),0)
                h=output.read_text()
                self.assertEqual(h.count(MARKER),1)
                self.assertEqual(h.count('data-frontier-scoped="1"'),0)
                alias=root/"alias"
                alias.symlink_to(p)
                with self.assertRaises(ValueError):
                    e.load_zhu_slot_opening_projection(alias,*args[1:])
                bad=root/"bad"
                b=bytearray(p.read_bytes())
                b[10]^=1
                bad.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_zhu_slot_opening_projection(bad,*args[1:])
        self.assertEqual(original,hashlib.sha256(p.read_bytes()).hexdigest())
