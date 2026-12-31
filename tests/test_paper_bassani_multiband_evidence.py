"""Bassani exact private aggregate, prior card and static-only typed index."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_bassani_multiband_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class BassaniMultibandPanelTests(unittest.TestCase):
    def test_canonical(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_bassani_multiband_projection(
                    "missing", panel.RESULT_SHA, "missing", a, b
                )
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_bassani_multiband_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("bassani-multiband", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_BASSANI_MULTIBAND_RESULT") and os.getenv("OEAL_BASSANI_SOURCE"),
        "private exact source and multiband aggregate absent",
    )
    def test_actual_binding_and_prior(self):
        result = Path(os.environ["OEAL_BASSANI_MULTIBAND_RESULT"]).absolute()
        source = Path(os.environ["OEAL_BASSANI_SOURCE"]).absolute()
        p = panel.load_bassani_multiband_projection(result, panel.RESULT_SHA, source, *rows())
        s = panel.render_local_bassani_multiband(p)
        for phrase in (
            "25组参数网格配对",
            "75个处理单元",
            "最小最坏频带39",
            "5,775次",
            "-2.390130",
            "-1.826858",
            "-9.927",
            "-28.470",
            "-13.793",
            "0.339062",
            "0.543596",
            "非物理动力学仿真",
            "不判论文错误",
        ):
            self.assertIn(phrase, s)
        for phrase in (
            str(result),
            str(source),
            "Data_analysis_650-rpm.xlsx",
            "paper.pdf",
            "<img",
            "<svg",
            "<script",
            "derived_grid",
        ):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = dict(bassani_multiband_evidence=(result, panel.RESULT_SHA, source))
        self.assertIn(s, render_catalog(doc, **opts))
        index = render_catalog(doc, frontier_evidence_index=True, **opts)
        i = index.index('data-frontier-index-doi="' + panel.DOI + '"')
        row = index[i : index.index("</tr>", i)]
        self.assertIn("5,775次原生静态算术", row)
        self.assertIn("固定off峰频率区间包含", row)
        for dimension in ("native", "publication", "hardware"):
            self.assertIn(
                f'data-frontier-dimension="{dimension}"><span data-frontier-unknown="1">', row
            )
        orig = copy.deepcopy(doc)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2024, evidence_level="metadata_only"
            ),
        )
        self.assertIn("Metadata only", render_catalog(joined, **opts))
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        self.assertEqual(doc, orig)
        old = os.getenv("OEAL_BASSANI_PRIOR_RESULT")
        if old:
            oldopts = dict(
                bassani_avc_evidence=(
                    Path(old),
                    "7434d033cd842237209b896cd2b2ea7bf3ab156f746a0ff32a49c7968abd9fb8",
                )
            )
            both = render_catalog(doc, **opts, **oldopts)
            self.assertEqual(both.count("bassani-multiband"), 1)
            self.assertEqual(both.replace(s, ""), render_catalog(doc, **oldopts))
        for key in (
            "original_scientific_acceptance",
            "hardware_acceptance",
            "source_same_recording_sideband_ids_verified",
        ):
            altered = json.loads(result.read_bytes())
            altered[key] = True
            with self.assertRaises(ValueError):
                panel._aggregate(altered)
        altered = json.loads(result.read_bytes())
        altered["multiband_selection"]["possible_worsening_with_margin"] = 0
        with self.assertRaises(ValueError):
            panel._aggregate(altered)

    @unittest.skipUnless(
        os.getenv("OEAL_BASSANI_MULTIBAND_RESULT") and os.getenv("OEAL_BASSANI_SOURCE"),
        "private exact source and multiband aggregate absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_BASSANI_MULTIBAND_RESULT"]).absolute()
        source = Path(os.environ["OEAL_BASSANI_SOURCE"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            altered = root / "altered.json"
            altered.write_bytes(result.read_bytes() + b" ")
            link = root / "link"
            link.symlink_to(source, target_is_directory=True)
            bad = root / "bad-source"
            bad.mkdir()
            (bad / "paper.pdf").write_bytes((source / "paper.pdf").read_bytes())
            (bad / "Data_analysis_650-rpm.xlsx").write_bytes(b"changed")
            for r, p in (
                (altered, source),
                (result, link),
                (result, bad),
                (result, root / "missing"),
            ):
                with self.assertRaises(ValueError):
                    panel.load_bassani_multiband_projection(r, panel.RESULT_SHA, p, *rows())
