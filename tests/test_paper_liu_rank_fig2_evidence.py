import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_liu_fig10_cooling_evidence as cooling
from tools.workbench import paper_liu_rank_fig2_evidence as m
from tools.workbench import paper_liu_series_resistor_evidence as series


def row():
    return catalog(doi=m.DOI)["entries"][0]


class LiuRankFig2Panel(unittest.TestCase):
    def test_wrong_row(self):
        bad = copy.deepcopy(row())
        bad["gates"]["hardware"] = "verified"
        for alt in (bad, dict(row(), label="invented"), {"id": "3.2"}):
            with self.assertRaisesRegex(ValueError, "identity"):
                m.load_liu_rank_fig2_projection("/missing", m.RESULT_SHA, "/missing", alt)

    def test_wrong_or_draft_result(self):
        for sha in ("0" * 64, m.DRAFT_SHA):
            with self.assertRaisesRegex(ValueError, "aggregate"):
                m.load_liu_rank_fig2_projection("/missing", sha, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_LIU_RANK_FIG2_RESULT") and os.getenv("OEAL_LIU_RANK_FIG2_PDF"),
        "exact source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_LIU_RANK_FIG2_RESULT"]
        pdf = os.environ["OEAL_LIU_RANK_FIG2_PDF"]
        p = m.load_liu_rank_fig2_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_liu_rank_fig2(p)
        self.assertEqual(h, m.render_local_liu_rank_fig2(p))
        self.assertEqual(h.count("<tr>"), 18)
        for v in (
            "0.8953",
            "0.06704",
            "0.002433",
            "0.02021826536",
            "3/3",
            "4/4",
            "0/7",
            "负R拒绝",
            "6,750",
            "0.934096",
            "0.631107",
            "1.363625",
            "-0.402585",
            "0.614161",
            "1.327009",
            "旧提取草稿",
            "非作者运行点",
            "不是作者实际电流/速度",
            "Fig.10温变冷却",
        ):
            self.assertIn(v, h)
        for v in (result, pdf, "<img", "<svg", "<script"):
            self.assertNotIn(v, h)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.pdf"
            bad.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_liu_rank_fig2_projection(result, m.RESULT_SHA, bad, row())
            linked = Path(td) / "alias.pdf"
            linked.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_liu_rank_fig2_projection(result, m.RESULT_SHA, linked, row())
            bad = Path(td) / "bad.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_liu_rank_fig2_projection(bad, m.RESULT_SHA, pdf, row())
            linked = Path(td) / "alias.json"
            linked.symlink_to(Path(result).resolve())
            with self.assertRaises(ValueError):
                m.load_liu_rank_fig2_projection(linked, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_LIU_FIG10_RESULT")
        and os.getenv("OEAL_LIU_SERIES_RESULT")
        and os.getenv("OEAL_LIU_RANK_FIG2_PDF"),
        "exact prior source aggregates absent",
    )
    def test_prior_preserved(self):
        pdf = os.environ["OEAL_LIU_RANK_FIG2_PDF"]
        hist = next(a for a in classic_inventory()[0] if a["id"] == "3.2")
        a = cooling.render_local_liu_fig10_cooling(
            cooling.load_liu_fig10_cooling_projection(
                os.environ["OEAL_LIU_FIG10_RESULT"], cooling.RESULT_SHA, pdf, hist
            )
        )
        b = series.render_local_liu_series_resistor(
            series.load_liu_series_resistor_projection(
                os.environ["OEAL_LIU_SERIES_RESULT"], series.RESULT_SHA, pdf, row()
            )
        )
        self.assertTrue(a)
        self.assertTrue(b)
        for h in (a, b):
            self.assertNotIn("Fig.2 Scheme III 秩亏与激励补充", h)
