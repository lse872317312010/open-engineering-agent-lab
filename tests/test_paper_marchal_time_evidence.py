"""Marchal operator-local aggregate; canonical binding and old card unchanged."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_marchal_time_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class MarchalTimePanelTests(unittest.TestCase):
    def test_canonical(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_marchal_time_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_marchal_time_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("marchal-time-alignment", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_MARCHAL_TIME_RESULT") and os.getenv("OEAL_MARCHAL_SOURCE"),
        "exact private aggregate and author source root absent",
    )
    def test_actual_binding_and_prior(self):
        result = Path(os.environ["OEAL_MARCHAL_TIME_RESULT"]).absolute()
        source = Path(os.environ["OEAL_MARCHAL_SOURCE"]).absolute()
        p = panel.load_marchal_time_projection(result, panel.RESULT_SHA, source, *rows())
        self.assertEqual(len(p["experiments"]), 8)
        s = panel.render_local_marchal_time(p)
        for phrase in (
            "79,999",
            "816",
            "159,998",
            "24,733",
            "78,686",
            "464,422",
            "152,212",
            "499",
            "1.946998",
            "22.771088",
            "5.092785",
            "8.209941",
            "0.054621",
            "16个不同",
            "NRMSE",
            "许可未明确",
        ):
            self.assertIn(phrase, s)
        for phrase in (
            str(result),
            str(source),
            panel.ANALYSIS,
            "data_file_",
            "<img",
            "<svg",
            "<script",
        ):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = dict(marchal_time_evidence=(result, panel.RESULT_SHA, source))
        self.assertIn(s, render_catalog(doc, **opts))
        index = render_catalog(doc, frontier_evidence_index=True, **opts)
        self.assertIn('data-frontier-index-doi="' + panel.DOI + '"', index)
        i = index.index('data-frontier-index-doi="' + panel.DOI + '"')
        row = index[i : index.index("</tr>", i)]
        self.assertIn("464422次编译", row)
        self.assertIn("22.771088Nm", row)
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
        old = os.getenv("OEAL_MARCHAL_PRIOR_RESULT")
        if old:
            oldopts = dict(
                marchal_evidence=(
                    Path(old),
                    "347a267b824ff319e1388b875176de054bab7bc7e0bba899f2887d73bc217a4d",
                    source,
                )
            )
            both = render_catalog(doc, **opts, **oldopts)
            self.assertEqual(both.count("marchal-time-alignment"), 1)
            self.assertEqual(both.replace(s, ""), render_catalog(doc, **oldopts))
        for key in (
            "original_scientific_acceptance",
            "hardware_acceptance",
            "source_analysis_wrapper_verified",
        ):
            changed = json.loads(result.read_bytes())
            changed[key] = True
            with self.assertRaises(ValueError):
                panel._aggregate(changed)
        changed = json.loads(result.read_bytes())
        changed["summary"]["paired_future_joint_queries"] = 0
        with self.assertRaises(ValueError):
            panel._aggregate(changed)

    @unittest.skipUnless(
        os.getenv("OEAL_MARCHAL_TIME_RESULT") and os.getenv("OEAL_MARCHAL_SOURCE"),
        "exact private aggregate and author source root absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_MARCHAL_TIME_RESULT"]).absolute()
        source = Path(os.environ["OEAL_MARCHAL_SOURCE"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            changed = root / "changed.json"
            changed.write_bytes(result.read_bytes() + b" ")
            link = root / "linked-source"
            link.symlink_to(source, target_is_directory=True)
            bad = root / "bad-source"
            f = bad / next(iter(panel.ASSETS))
            f.parent.mkdir(parents=True)
            f.write_bytes(b"changed")
            for r, p in (
                (changed, source),
                (result, link),
                (result, bad),
                (result, root / "missing"),
            ):
                with self.assertRaises(ValueError):
                    panel.load_marchal_time_projection(r, panel.RESULT_SHA, p, *rows())
