import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_haddadin_fig6_momentum_evidence as prior
from tools.workbench import paper_haddadin_perturbation_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER='data-local-evidence="haddadin-perturbation"'


def row():
    return next(r for r in classic_inventory()[0] if r["id"]=="8.1")


class Contract(unittest.TestCase):
    def test_identity_route(self):
        h=row()
        for z,s in ((dict(h,hardware_gate="forged"),e.RESULT_SHA),
                    (h,"0"*64),(h,e.RESULT_SHA)):
            with self.assertRaises(ValueError):
                e.load_haddadin_perturbation_projection("/missing",s,"/missing",z)
        d=catalog()
        old=render_catalog(d,include_historical=True)
        self.assertNotIn(MARKER,old)
        with patch.object(e,"load_haddadin_perturbation_projection") as load:
            for opt,hist in ((("a",),True),(("a","b","c"),False)):
                with self.assertRaises(ValueError):
                    render_catalog(d,include_historical=hist,
                                   haddadin_perturbation_evidence=opt)
            load.assert_not_called()
            with patch.object(prior,"load_haddadin_fig6_momentum_projection"), patch.object(
                prior,"render_local_haddadin_fig6_momentum",
                return_value="<section>old-haddadin</section>"
            ), patch.object(e,"render_local_haddadin_perturbation",
                             return_value=f"<section {MARKER}>new</section>"):
                joined=render_catalog(d,include_historical=True,
                                      haddadin_fig6_momentum_evidence=("a","b","c"),
                                      haddadin_perturbation_evidence=("a","b","c"))
                self.assertEqual(joined.count(MARKER),1)
                self.assertEqual(joined.count("old-haddadin"),1)
                self.assertLess(joined.index("old-haddadin"),joined.index(MARKER))
                load.assert_called_once_with("a","b","c",h)
        self.assertEqual(old,render_catalog(d,include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_HADDADIN_PERTURBATION_RESULT") and
                         os.getenv("OEAL_HADDADIN_PERTURBATION_ARCHIVE"),
                         "exact private source/result")
    def test_actual(self):
        p=Path(os.environ["OEAL_HADDADIN_PERTURBATION_RESULT"])
        source=Path(os.environ["OEAL_HADDADIN_PERTURBATION_ARCHIVE"])
        orig=tuple(hashlib.sha256(q.read_bytes()).hexdigest() for q in (p,source))
        args=(p,e.RESULT_SHA,source,row())
        with patch("benchmarks.classic_haddadin_perturbation.run",
                   side_effect=AssertionError("no science replay")):
            html=e.render_local_haddadin_perturbation(e.load_haddadin_perturbation_projection(*args))
            for token in ("3.612…4.093","5.503…6.145","0.208…0.380",
                          "不是有符号最大值","虚线中心线","不恰为图中标记",
                          "不直接等同Fig7","不晋升科学状态"):
                self.assertIn(token,html)
            for token in (str(p),str(source),"file://","<img","<script"):
                self.assertNotIn(token,html)
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                cat=root/"catalog.json"
                cat.write_text(json.dumps(catalog()),encoding="utf-8")
                output=root/"out.html"
                self.assertEqual(main([
                    "--catalog",str(cat),"--output",str(output),"--include-historical",
                    "--frontier-evidence-index","--local-haddadin-perturbation",
                    str(p),e.RESULT_SHA,str(source)
                ]),0)
                html=output.read_text()
                self.assertEqual(html.count(MARKER),1)
                self.assertEqual(html.count('data-frontier-scoped="1"'),0)
                for i,actual in ((0,p),(2,source)):
                    alias=root/f"alias{i}"
                    alias.symlink_to(actual)
                    bad=root/f"bad{i}"
                    b=bytearray(actual.read_bytes())
                    b[10]^=1
                    bad.write_bytes(b)
                    for invalid in (alias,bad):
                        changed=list(args)
                        changed[i]=invalid
                        with self.assertRaises(ValueError):
                            e.load_haddadin_perturbation_projection(*changed)
        self.assertEqual(orig,tuple(hashlib.sha256(q.read_bytes()).hexdigest()
                                    for q in (p,source)))
