import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wang_vfs_ripple_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="wang-vfs-ripple-equation"'


def rows():
    return tuple(next(r for r in d if r["doi"]==e.DOI) for d in (
        catalog()["entries"],load_manifest()["entries"],inventory()[0]
    ))


class Contract(unittest.TestCase):
    def test_identity_and_route(self):
        c,m,h=rows()
        for a,b,z,s in (
            (dict(c,remaining_gate="forged"),m,h,e.RESULT_SHA),
            (c,dict(m,remaining_gate="forged"),h,e.RESULT_SHA),
            (c,m,dict(h,hardware="forged"),e.RESULT_SHA),
            (c,m,h,"0"*64),(c,m,h,e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_wang_vfs_ripple_projection("/missing",s,a,b,z)
        d=catalog()
        original=render_catalog(d,include_historical=True)
        self.assertNotIn(MARKER,original)
        with patch.object(e,"load_wang_vfs_ripple_projection") as load:
            for opt,hist in ((("a",),True),(("a","b"),False)):
                with self.assertRaises(ValueError):
                    render_catalog(d,include_historical=hist,wang_vfs_ripple_evidence=opt)
            load.assert_not_called()
            from tools.workbench import paper_wang_vfs_fig13_evidence as old
            with patch.object(old,"load_wang_vfs_fig13_projection"), patch.object(
                old,"render_local_wang_vfs_fig13",return_value="<section>old-wang</section>"
            ), patch.object(
                e,"render_local_wang_vfs_ripple",return_value=f"<section {MARKER}>new</section>"
            ):
                joined=render_catalog(
                    d,include_historical=True,wang_vfs_fig13_evidence=("a","b","c","d","e"),
                    wang_vfs_ripple_evidence=("a","b")
                )
                self.assertEqual(joined.count(MARKER),1)
                self.assertEqual(joined.count("old-wang"),1)
                self.assertLess(joined.index("old-wang"),joined.index(MARKER))
                load.assert_called_once_with("a","b",c,m,h)
        self.assertEqual(original,render_catalog(d,include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_WANG_VFS_RIPPLE_RESULT"),"exact private aggregate")
    def test_actual(self):
        p=Path(os.environ["OEAL_WANG_VFS_RIPPLE_RESULT"])
        original=hashlib.sha256(p.read_bytes()).hexdigest()
        args=(p,e.RESULT_SHA,*rows())
        with patch(
            "benchmarks.wang_vfs_ripple_equation.run",side_effect=AssertionError("no replay")
        ):
            h=e.render_local_wang_vfs_ripple(e.load_wang_vfs_ripple_projection(*args))
            for token in (
                "102通过","42保留","13056","0.022795","A3/A4未定义","24个共同","未加载原始PDF",
                "六个边界＋六个中点","局部前缀按该半段起点归零",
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
                    "--frontier-evidence-index","--local-wang-vfs-ripple",str(p),e.RESULT_SHA
                ]),0)
                h=output.read_text()
                self.assertEqual(h.count(MARKER),1)
                self.assertEqual(h.count('data-frontier-scoped="1"'),0)
                alias=root/"alias"
                alias.symlink_to(p)
                with self.assertRaises(ValueError):
                    e.load_wang_vfs_ripple_projection(alias,*args[1:])
                bad=root/"bad"
                b=bytearray(p.read_bytes())
                b[10]^=1
                bad.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_wang_vfs_ripple_projection(bad,*args[1:])
        self.assertEqual(original,hashlib.sha256(p.read_bytes()).hexdigest())
