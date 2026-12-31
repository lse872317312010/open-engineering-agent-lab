"""Wohlleben source-only Table2 local evidence and typed diagnostic route."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wohlleben_table2_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class WohllebenTable2PanelTests(unittest.TestCase):
    def test_canonical(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, forged=True)),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_wohlleben_table2_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_wohlleben_table2_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("wohlleben-table2", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_WOHLLEBEN_TABLE2_RESULT") and os.getenv("OEAL_WOHLLEBEN_ROOT"),
        "private exact source and aggregate absent",
    )
    def test_actual_and_typed_index(self):
        result = Path(os.environ["OEAL_WOHLLEBEN_TABLE2_RESULT"]).absolute()
        source = Path(os.environ["OEAL_WOHLLEBEN_ROOT"]).absolute()
        p = panel.load_wohlleben_table2_projection(result, panel.RESULT_SHA, source, *rows())
        s = panel.render_local_wohlleben_table2(p)
        for phrase in (
            "149,963行",
            "0.000283rad",
            "0.3236",
            "0.3237",
            "0.999586",
            "0.889751",
            "0.0863 vs 0.3978rad",
            "0.7191 vs 0.7515rad",
            "0.1–39.9s",
            "0.1–59.7s",
            "错误未解包",
            "不改变既有目录",
        ):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(source), "output_honey", "<img", "<svg", "<script"):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        orig = copy.deepcopy(doc)
        opts = dict(wohlleben_table2_evidence=(result, panel.RESULT_SHA, source))
        self.assertIn(s, render_catalog(doc, **opts))
        index = render_catalog(doc, frontier_evidence_index=True, **opts)
        i = index.index('data-frontier-index-doi="' + panel.DOI + '"')
        row = index[i : index.index("</tr>", i)]
        self.assertIn("149,963行", row)
        self.assertIn("0.000283rad", row)
        for dimension in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(
                f'data-frontier-dimension="{dimension}"><span data-frontier-unknown="1">', row
            )
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2024, evidence_level="metadata_only"
            ),
        )
        self.assertIn(s, render_catalog(joined, **opts))
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        self.assertEqual(doc, orig)
        old = os.getenv("OEAL_WOHLLEBEN_PRIOR_RESULT")
        if old:
            oldopts = dict(
                wohlleben_evidence=(
                    Path(old),
                    "7651d8b56587797d7fd672691d7f51043b187c0ad69121bd73daff505928f7e2",
                    source,
                )
            )
            both = render_catalog(doc, **opts, **oldopts)
            self.assertEqual(both.replace(s, ""), render_catalog(doc, **oldopts))
        for k in (
            "source_sample_clock_verified",
            "original_GPR_verified",
            "source_membership_verified",
            "original_scientific_acceptance",
            "hardware_acceptance",
        ):
            a = json.loads(result.read_bytes())
            a[k] = True
            with self.assertRaises(ValueError):
                panel._aggregate(a)
        a = json.loads(result.read_bytes())
        a["cases"][2]["source_display"]["Table2_in_display_intervals"][0]["pooled"] = True
        with self.assertRaises(ValueError):
            panel._aggregate(a)

    @unittest.skipUnless(
        os.getenv("OEAL_WOHLLEBEN_TABLE2_RESULT") and os.getenv("OEAL_WOHLLEBEN_ROOT"),
        "private exact source and aggregate absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_WOHLLEBEN_TABLE2_RESULT"]).absolute()
        source = Path(os.environ["OEAL_WOHLLEBEN_ROOT"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            altered = root / "altered.json"
            altered.write_bytes(result.read_bytes() + b" ")
            link = root / "link"
            link.symlink_to(source, target_is_directory=True)
            for r, p in ((altered, source), (result, link), (result, root)):
                with self.assertRaises(ValueError):
                    panel.load_wohlleben_table2_projection(r, panel.RESULT_SHA, p, *rows())
