"""Reviewed Gao local aggregate verification, no optional PDF parser needed."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_gao_metrics_evidence as p


def rows():
    h = next(
        v
        for v in json.loads((p.ROOT / "docs/classic-paper-roster.json").read_text())["rows"]
        if v["id"] == "6.2"
    )
    c = next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI)
    return h, c


LOCAL = bool(os.getenv("OEAL_GAO_PDF") and os.getenv("OEAL_GAO_METRIC_RESULT"))


class GaoPanelTests(unittest.TestCase):
    def test_raw_manifest_binding(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_gao_metric_projection("missing", "0" * 64, "missing", h, c)
        h["id"] = "6.1"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "reviewed operator-local source/result absent")
    def test_display_and_scope_negatives(self):
        h, c = rows()
        src = Path(os.environ["OEAL_GAO_PDF"]).absolute()
        res = Path(os.environ["OEAL_GAO_METRIC_RESULT"]).absolute()
        v = p.load_gao_metric_projection(res, p.RESULT_SHA, src, h, c)
        text = p.render_local_gao_metric(v)
        self.assertEqual(text, p.render_local_gao_metric(v))
        for s in (
            "Fig.2",
            "6/6",
            "6.207566",
            "6.177782",
            "6.237400",
            "333.58668",
            "57.4282",
            "不是实测效率",
            "0行作者原始记录",
            p.RESULT_SHA,
        ):
            self.assertIn(s, text)
        for s in (str(src), str(res), "<script", "file://", "data:image"):
            self.assertNotIn(s, text)
        for k, val in (
            ("full_paper_acceptance", True),
            ("hardware_acceptance", True),
            ("author_model_statistics_recomputed_from_raw", True),
            ("source_raw_data_rows", 1),
            ("standard_shared_dataset_compatible", True),
        ):
            r = copy.deepcopy(v["report"])
            r[k] = val
            with self.subTest(key=k), self.assertRaises(ValueError):
                p._validate(r)
        r = copy.deepcopy(v["report"])
        r["fig7"][0]["compatible"] = False
        with self.assertRaises(ValueError):
            p._validate(r)
        r = copy.deepcopy(v["report"])
        r["source_condition"]["conditional_efficiency_percent"] = 70
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed operator-local source/result absent")
    def test_tamper_links_and_missing(self):
        h, c = rows()
        src = Path(os.environ["OEAL_GAO_PDF"]).absolute()
        res = Path(os.environ["OEAL_GAO_METRIC_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            q = root / "result.json"
            q.write_bytes(res.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.load_gao_metric_projection(q, p.RESULT_SHA, src, h, c)
            q.write_bytes(res.read_bytes())
            bad = root / "bad.pdf"
            raw = src.read_bytes()
            bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            for wrong in (bad, root / "missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_gao_metric_projection(q, p.RESULT_SHA, wrong, h, c)
            for link, target in ((root / "linked.pdf", src), (root / "linked.json", q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_gao_metric_projection(q, p.RESULT_SHA, root / "linked.pdf", h, c)
            with self.assertRaises(ValueError):
                p.load_gao_metric_projection(root / "linked.json", p.RESULT_SHA, src, h, c)
