"""Strict reviewed local Sun source metrics panel checks."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_sun_source_metrics_evidence as p


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


LOCAL = bool(os.getenv("OEAL_SUN_PDF") and os.getenv("OEAL_SUN_METRIC_RESULT"))


class SunMetricPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_sun_metric_projection("missing", "0" * 64, "missing", h, c)
        h["group"] = "E"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "reviewed operator-local source/result absent")
    def test_display_and_scope_negatives(self):
        h, c = rows()
        src = Path(os.environ["OEAL_SUN_PDF"]).absolute()
        res = Path(os.environ["OEAL_SUN_METRIC_RESULT"]).absolute()
        v = p.load_sun_metric_projection(res, p.RESULT_SHA, src, h, c)
        text = p.render_local_sun_metric(v)
        self.assertEqual(text, p.render_local_sun_metric(v))
        for s in (
            "20组",
            "0.0687",
            "0.0113",
            "0.0848",
            "既有16路径审计的独立佐证",
            "不代表实际实验或原始测量重复",
            "Fig.11=200% Ldq、Fig.12=50% Ldq",
            "再依次给出50%、200%，对应关系有歧义",
            "不推断实际操作或参数设置",
            "0.1179",
            "0.0179",
            "0.2390",
            "0.0091",
            "WCET",
            "34.4",
            p.RESULT_SHA,
        ):
            self.assertIn(s, text)
        for s in (str(src), str(res), "<script", "file://", "data:image", "translation_pt"):
            self.assertNotIn(s, text)
        for k, val in (
            ("author_fft_replay", True),
            ("hardware_acceptance", True),
            ("full_paper_acceptance", True),
            ("source_harmonic_mag_units_known", True),
            ("source_fig7_fig8_independent_acquisitions_established", True),
        ):
            r = copy.deepcopy(v["report"])
            r[k] = val
            with self.subTest(key=k), self.assertRaises(ValueError):
                p._validate(r)
        r = copy.deepcopy(v["report"])
        r["source_harmonic_labels"][0]["source_thd_percent"] = "15.00"
        with self.assertRaises(ValueError):
            p._validate(r)
        r = copy.deepcopy(v["report"])
        r["source_fig7_fig8_phase_path_pairs"][0]["max_coordinate_gap_pt"] = 0.01
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed operator-local source/result absent")
    def test_links_and_tamper(self):
        h, c = rows()
        src = Path(os.environ["OEAL_SUN_PDF"]).absolute()
        res = Path(os.environ["OEAL_SUN_METRIC_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            q = root / "result.json"
            q.write_bytes(res.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.load_sun_metric_projection(q, p.RESULT_SHA, src, h, c)
            q.write_bytes(res.read_bytes())
            bad = root / "bad.pdf"
            raw = src.read_bytes()
            bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            for wrong in (bad, root / "missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_sun_metric_projection(q, p.RESULT_SHA, wrong, h, c)
            for link, target in ((root / "linked.pdf", src), (root / "linked.json", q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_sun_metric_projection(q, p.RESULT_SHA, root / "linked.pdf", h, c)
            with self.assertRaises(ValueError):
                p.load_sun_metric_projection(root / "linked.json", p.RESULT_SHA, src, h, c)
