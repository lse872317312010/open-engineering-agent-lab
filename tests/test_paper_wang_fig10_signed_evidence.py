import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wang_fig10_signed_evidence as p
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in inventory()[0] if r["doi"] == p.DOI),
        catalog(doi=p.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == p.DOI),
    )


class WangFig10Panel(unittest.TestCase):
    def test_identity_and_disabled(self):
        for i in range(3):
            r = list(rows())
            r[i] = dict(r[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                p.load_wang_fig10_signed_projection("missing", p.RESULT_SHA, "missing", *r)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            p.load_wang_fig10_signed_projection("missing", "0" * 64, "missing", *rows())
        d = catalog()
        self.assertNotIn("wang-fig10-signed", render_catalog(d))
        with self.assertRaisesRegex(ValueError, "historical"):
            render_catalog(d, wang_fig10_signed_evidence=("missing", "0" * 64, "missing"))
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(
                d,
                include_historical=True,
                wang_fig10_signed_evidence=("missing", "0" * 64, "missing"),
            )

    @unittest.skipUnless(os.getenv("OEAL_WANG_FIG10_RESULT"), "private aggregate absent")
    def test_actual_projection(self):
        result = Path(os.environ["OEAL_WANG_FIG10_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_WANG_FIG10_PDF"]).absolute()
        with patch("builtins.__import__", wraps=__import__) as imported:
            r = p.load_wang_fig10_signed_projection(result, p.RESULT_SHA, pdf, *rows())
            h = p.render_local_wang_fig10_signed(r)
            self.assertFalse(any(c.args and c.args[0] == "fitz" for c in imported.call_args_list))
        for v in (
            "49/54",
            "52/54",
            "3.88703",
            "轴顶截断",
            "虚线缺失",
            "非统计置信区间",
            "不能证明峰高或峰位精确吻合",
            "一项数值超出",
            p.PDF_SHA,
            p.RESULT_SHA,
            p.CODE_SHA,
        ):
            self.assertIn(v, h)
        for v in (str(result), str(pdf), "<img", "<svg", "<script"):
            self.assertNotIn(v, h)
        d = catalog()
        old = copy.deepcopy(d)
        before = render_catalog(d, include_historical=True)
        opts = dict(wang_fig10_signed_evidence=(result, p.RESULT_SHA, pdf))
        after = render_catalog(d, include_historical=True, **opts)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(
            re.findall(article, before, re.S), re.findall(article, after.replace(h, ""), re.S)
        )
        self.assertEqual(d, old)
        self.assertEqual(after.count("wang-fig10-signed"), 1)
        joined = copy.deepcopy(d)
        joined["queue_sha256"] = "a" * 64
        for row in joined["entries"]:
            row["queue_match"] = "not_in_queue"
        row = next(x for x in joined["entries"] if x["doi"] == p.DOI)
        row.update(
            queue_match="matched",
            queue_metadata=dict(
                doi=p.DOI, title="metadata only", year=2018, evidence_level="metadata_only"
            ),
        )
        self.assertIn(h, render_catalog(joined, include_historical=True, **opts))
        row["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, include_historical=True, **opts)
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td).resolve()
            altered = temp / "result.json"
            altered.write_bytes(result.read_bytes() + b" ")
            linked = temp / "source.pdf"
            linked.symlink_to(pdf)
            bad = temp / "bad.pdf"
            bad.write_bytes(pdf.read_bytes()[:-1] + b"x")
            for a, b in (
                (altered, pdf),
                (result, linked),
                (result, bad),
                (result, temp / "missing"),
            ):
                with self.assertRaises(ValueError):
                    p.load_wang_fig10_signed_projection(a, p.RESULT_SHA, b, *rows())


if __name__ == "__main__":
    unittest.main()
