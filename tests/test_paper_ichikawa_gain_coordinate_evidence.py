import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_ichikawa_gain_coordinate_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER='data-local-evidence="ichikawa-gain-coordinate"'


def rows():
    a,b=(next(r for r in d["entries"] if r["doi"]==e.DOI) for d in (catalog(),load_manifest()))
    c=next(r for r in classic_inventory()[0] if r["id"]=="3.3")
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
                e.load_ichikawa_gain_coordinate_projection("/missing",s,"/missing",a,b,z)
        d=catalog()
        old=render_catalog(d,include_historical=True)
        self.assertNotIn(MARKER,old)
        with patch.object(e,"load_ichikawa_gain_coordinate_projection") as load:
            for opt,hist in ((("a",),True),(("a","b","c"),False)):
                with self.assertRaises(ValueError):
                    render_catalog(d,include_historical=hist,ichikawa_gain_coordinate_evidence=opt)
            load.assert_not_called()
            from tools.workbench import paper_ichikawa_fig5_delay_evidence as prior
            with patch.object(prior,"load_ichikawa_fig5_projection"), patch.object(
                prior,"render_local_ichikawa_fig5",return_value="<section>old-ichikawa</section>"
            ), patch.object(
                e,"render_local_ichikawa_gain_coordinate",
                return_value=f"<section {MARKER}>new</section>"
            ):
                joined=render_catalog(
                    d,include_historical=True,ichikawa_fig5_evidence=("a","b","c"),
                    ichikawa_gain_coordinate_evidence=("a","b","c")
                )
                self.assertEqual(joined.count(MARKER),1)
                self.assertEqual(joined.count("old-ichikawa"),1)
                self.assertLess(joined.index("old-ichikawa"),joined.index(MARKER))
                load.assert_called_once_with("a","b","c",c,m,h)
        self.assertEqual(old,render_catalog(d,include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_ICHIKAWA_GAIN_RESULT")
                         and os.getenv("OEAL_ICHIKAWA_PDF"),"exact private inputs")
    def test_actual(self):
        p=Path(os.environ["OEAL_ICHIKAWA_GAIN_RESULT"])
        pdf=Path(os.environ["OEAL_ICHIKAWA_PDF"])
        original=(hashlib.sha256(p.read_bytes()).hexdigest(),
                  hashlib.sha256(pdf.read_bytes()).hexdigest())
        args=(p,e.RESULT_SHA,pdf,*rows())
        with patch("benchmarks.classic_ichikawa_gain_coordinate.run",
                   side_effect=AssertionError("no replay")):
            h=e.render_local_ichikawa_gain_coordinate(e.load_ichikawa_gain_coordinate_projection(
                *args
            ))
            for token in ("180,000","10,000","Gdot","0.498815","−νω","非真实离散观测器"):
                self.assertIn(token,h)
            for token in (str(p),str(pdf),"file://","<img","<script"):
                self.assertNotIn(token,h)
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                cat=root/"catalog.json"
                cat.write_text(json.dumps(catalog()),encoding="utf-8")
                output=root/"out.html"
                self.assertEqual(main([
                    "--catalog",str(cat),"--output",str(output),"--include-historical",
                    "--frontier-evidence-index","--local-ichikawa-gain-coordinate",
                    str(p),e.RESULT_SHA,str(pdf)
                ]),0)
                h=output.read_text()
                self.assertEqual(h.count(MARKER),1)
                self.assertEqual(h.count('data-frontier-scoped="1"'),0)
                alias=root/"alias"
                alias.symlink_to(pdf)
                with self.assertRaises(ValueError):
                    e.load_ichikawa_gain_coordinate_projection(p,e.RESULT_SHA,alias,*rows())
                bad=root/"bad.pdf"
                b=bytearray(pdf.read_bytes())
                b[10]^=1
                bad.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_ichikawa_gain_coordinate_projection(p,e.RESULT_SHA,bad,*rows())
                bad_result=root/"bad.json"
                b=bytearray(p.read_bytes())
                b[10]^=1
                bad_result.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_ichikawa_gain_coordinate_projection(bad_result,e.RESULT_SHA,pdf,*rows())
        self.assertEqual(original,(hashlib.sha256(p.read_bytes()).hexdigest(),
                                   hashlib.sha256(pdf.read_bytes()).hexdigest()))
