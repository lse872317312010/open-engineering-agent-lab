import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wensing_fig4_evidence as prior
from tools.workbench import paper_wensing_imf_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="wensing-imf-fig10"'


def rows():
    c, m = (next(r for r in d["entries"] if r["doi"] == e.DOI)
            for d in (catalog(), load_manifest()))
    return c, m, next(r for r in classic_inventory()[0] if r["id"] == "8.2")


class Contract(unittest.TestCase):
    def test_identity_route(self):
        c, m, h = rows()
        for a, b, z, s in (
            (dict(c, remaining_gate="forged"), m, h, e.RESULT_SHA),
            (c, dict(m, remaining_gate="forged"), h, e.RESULT_SHA),
            (c, m, dict(h, hardware_gate="forged"), e.RESULT_SHA),
            (c, m, h, "0"*64), (c, m, h, e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_wensing_imf_projection("/missing", s, "/missing", a, b, z)
        d = catalog()
        old = render_catalog(d, include_historical=True)
        self.assertNotIn(MARKER, old)
        with patch.object(e, "load_wensing_imf_projection") as load:
            for opt, hist in ((("a",), True), (("a","b","c"), False)):
                with self.assertRaises(ValueError):
                    render_catalog(d, include_historical=hist, wensing_imf_evidence=opt)
            load.assert_not_called()
            with patch.object(prior, "load_wensing_fig4_projection"), patch.object(
                prior, "render_local_wensing_fig4", return_value="<section>old-wensing</section>"
            ), patch.object(e, "render_local_wensing_imf",
                           return_value=f"<section {MARKER}>new</section>"):
                joined = render_catalog(d, include_historical=True,
                                        wensing_fig4_evidence=("a","b","c"),
                                        wensing_imf_evidence=("a","b","c"))
                self.assertEqual(joined.count(MARKER), 1)
                self.assertEqual(joined.count("old-wensing"), 1)
                self.assertLess(joined.index("old-wensing"), joined.index(MARKER))
                load.assert_called_once_with("a","b","c",c,m,h)
        self.assertEqual(old, render_catalog(d, include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_WENSING_IMF_RESULT") and
                         os.getenv("OEAL_WENSING_IMF_ARCHIVE"), "exact private source/result")
    def test_actual(self):
        p = Path(os.environ["OEAL_WENSING_IMF_RESULT"])
        source = Path(os.environ["OEAL_WENSING_IMF_ARCHIVE"])
        orig = tuple(hashlib.sha256(q.read_bytes()).hexdigest() for q in (p, source))
        args = (p,e.RESULT_SHA,source,*rows())
        with patch("benchmarks.classic_wensing_imf_fig10.run",
                   side_effect=AssertionError("no scientific replay")):
            html = e.render_local_wensing_imf(e.load_wensing_imf_projection(*args))
            for token in ("102区间明确有序","3重叠未辨","9区间分离",
                          "矩阵对均可交换","不同时对角","权重/支持集未知"):
                self.assertIn(token, html)
            for token in (str(p),str(source),"file://","<img","<script"):
                self.assertNotIn(token, html)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                cat = root/"catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                output = root/"out.html"
                self.assertEqual(main([
                    "--catalog",str(cat),"--output",str(output),"--include-historical",
                    "--frontier-evidence-index","--local-wensing-imf",str(p),e.RESULT_SHA,str(source)
                ]),0)
                html = output.read_text()
                self.assertEqual(html.count(MARKER),1)
                self.assertEqual(html.count('data-frontier-scoped="1"'),0)
                for i, actual in ((0,p),(2,source)):
                    alias = root/f"alias{i}"
                    alias.symlink_to(actual)
                    bad = root/f"bad{i}"
                    b = bytearray(actual.read_bytes())
                    b[10] ^= 1
                    bad.write_bytes(b)
                    for invalid in (alias,bad):
                        changed = list(args)
                        changed[i] = invalid
                        with self.assertRaises(ValueError):
                            e.load_wensing_imf_projection(*changed)
        self.assertEqual(orig,tuple(hashlib.sha256(q.read_bytes()).hexdigest()
                                    for q in (p,source)))
