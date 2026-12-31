"""Exact Cui private aggregate and opt-in typed observation contracts."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_cui_inverter_evidence as p
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
RESULT = os.getenv("OEAL_CUI_INVERTER_RESULT")
PDF = os.getenv("OEAL_CUI_INVERTER_PDF")
OLD = os.getenv("OEAL_CUI_INVERTER_OLD")


def rows():
    return (
        catalog(doi=p.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == p.DOI),
    )


class CuiInverterPanel(unittest.TestCase):
    def test_default_and_forged(self):
        d = catalog()
        no = render_catalog(d, include_historical=True)
        with patch.object(p, "load_cui_inverter_projection", side_effect=AssertionError("no IO")):
            ix = render_catalog(d, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", ix), no)
        self.assertEqual(ix.count('data-frontier-unknown="1"'), 546)
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="forged"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="forged")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                p.load_cui_inverter_projection("missing", p.RESULT_SHA, "missing", a, b)
        for opt in (("a",), ("a", "0" * 64, "c")):
            with self.assertRaises(ValueError):
                render_catalog(d, cui_inverter_evidence=opt, frontier_evidence_index=True)

    @unittest.skipUnless(RESULT and PDF, "exact source and reviewed aggregate required")
    def test_actual_index_and_join(self):
        d = catalog()
        opts = {"cui_inverter_evidence": (RESULT, p.RESULT_SHA, PDF)}
        with (
            patch(
                "benchmarks.cui_inverter_harmonics.replay", side_effect=AssertionError("no replay")
            ),
            patch(
                "benchmarks.cui_inverter_harmonics.case", side_effect=AssertionError("no native")
            ),
        ):
            no = render_catalog(d, include_historical=True, **opts)
            page = render_catalog(d, include_historical=True, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), no)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 4)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 542)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-local-evidence="cui-inverter-harmonics"'), 1)
        for t in (
            "112000",
            "448000",
            "3995",
            "4245",
            "0.850075%",
            "25Hz",
            "Parseval",
            p.RESULT_SHA,
        ):
            self.assertIn(t, page)
        for t in (RESULT, PDF, "file://", "data:image"):
            self.assertNotIn(t, no)
        joined = catalog(doi=p.DOI)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=p.DOI, title="Metadata only", year=2026, evidence_level="metadata_only"
            ),
        )
        self.assertIn("Metadata only", render_catalog(joined, **opts))
        joined["entries"][0]["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        r = p.load_cui_inverter_projection(RESULT, p.RESULT_SHA, PDF, *rows())
        bad = copy.deepcopy(r)
        bad["rows"][0]["windows"]["after"]["current"]["coherent"] = False
        with self.assertRaises(ValueError):
            p.validate(bad)
        bad = copy.deepcopy(r)
        bad["independent_hardware"] = True
        with self.assertRaises(ValueError):
            p.validate(bad)

    @unittest.skipUnless(RESULT and PDF, "exact source and reviewed aggregate required")
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            q = Path(d).resolve()
            bad = q / "bad.json"
            bad.write_bytes(Path(RESULT).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.load_cui_inverter_projection(bad, p.RESULT_SHA, PDF, *rows())
            link = q / "link.pdf"
            link.symlink_to(PDF)
            with self.assertRaises(ValueError):
                p.load_cui_inverter_projection(RESULT, p.RESULT_SHA, link, *rows())
            with self.assertRaises(ValueError):
                p.load_cui_inverter_projection(RESULT, p.RESULT_SHA, q / "missing", *rows())

    @unittest.skipUnless(RESULT and PDF and OLD, "exact historical Cui aggregate required")
    def test_prior_append(self):
        d = catalog(doi=p.DOI)
        old = dict(
            cui_harmonics_evidence=(
                OLD,
                "89066d27d0e890b37013a1c4af3f8a66339f95509837ac401991bdad06629bbc",
                PDF,
            )
        )
        before = render_catalog(d, **old)
        new = render_catalog(d, **old, cui_inverter_evidence=(RESULT, p.RESULT_SHA, PDF))
        sec = p.render_local_cui_inverter(
            p.load_cui_inverter_projection(RESULT, p.RESULT_SHA, PDF, *rows())
        )
        self.assertEqual(new.replace(sec, "", 1), before)
