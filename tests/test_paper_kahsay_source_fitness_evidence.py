"""Strict Kahsay private fitness projection, no optional plot parser."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_kahsay_source_fitness_evidence as p


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


LOCAL = bool(os.getenv("OEAL_KAHSAY_PDF") and os.getenv("OEAL_KAHSAY_FITNESS_RESULT"))


class KahsayPanelTests(unittest.TestCase):
    def test_raw_binding(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_kahsay_fitness_projection("missing", "0" * 64, "missing", h, c)
        h["group"] = "A"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "reviewed operator-local result/source absent")
    def test_display_and_scope_negatives(self):
        h, c = rows()
        src = Path(os.environ["OEAL_KAHSAY_PDF"]).absolute()
        res = Path(os.environ["OEAL_KAHSAY_FITNESS_RESULT"]).absolute()
        v = p.load_kahsay_fitness_projection(res, p.RESULT_SHA, src, h, c)
        text = p.render_local_kahsay_fitness(v)
        self.assertEqual(text, p.render_local_kahsay_fitness(v))
        for s in (
            "30行120项",
            "Fig.9/10",
            "Fig.12",
            "Eq25",
            "f5/f7/f8",
            "Eq17（f3）",
            "不等于方差为零",
            "0次原始优化记录",
            "WCET",
            p.RESULT_SHA,
        ):
            self.assertIn(s, text)
        for s in (
            str(src),
            str(res),
            "<script",
            "file://",
            "data:image",
            "red_threshold_y_pixel_bands",
        ):
            self.assertNotIn(s, text)
        for k, val in (
            ("full_paper_acceptance", True),
            ("hardware_acceptance", True),
            ("author_optimizer_replay", True),
            ("source_plot_stroke_is_run_variance", True),
            ("source_raw_optimizer_runs_recovered", 10),
            ("worst_case_front", [5, 7]),
        ):
            r = copy.deepcopy(v["report"])
            r[k] = val
            with self.subTest(key=k), self.assertRaises(ValueError):
                p._validate(r)
        r = copy.deepcopy(v["report"])
        r["source_rows"][0]["source_errors_1e4"][0] = 30
        with self.assertRaises(ValueError):
            p._validate(r)
        r = copy.deepcopy(v["report"])
        r["source_Fig7_boxplots"][0]["visible_stroke_max_height_px"] = 1
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed operator-local result/source absent")
    def test_tamper_links_missing(self):
        h, c = rows()
        src = Path(os.environ["OEAL_KAHSAY_PDF"]).absolute()
        res = Path(os.environ["OEAL_KAHSAY_FITNESS_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            q = root / "result.json"
            q.write_bytes(res.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.load_kahsay_fitness_projection(q, p.RESULT_SHA, src, h, c)
            q.write_bytes(res.read_bytes())
            bad = root / "bad.pdf"
            raw = src.read_bytes()
            bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            for wrong in (bad, root / "missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_kahsay_fitness_projection(q, p.RESULT_SHA, wrong, h, c)
            for link, target in ((root / "linked.pdf", src), (root / "linked.json", q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_kahsay_fitness_projection(q, p.RESULT_SHA, root / "linked.pdf", h, c)
            with self.assertRaises(ValueError):
                p.load_kahsay_fitness_projection(root / "linked.json", p.RESULT_SHA, src, h, c)
