"""Exact archived evidence and additive historic route without replay."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zmood_historic_audits_evidence as evidence
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_ZMOOD_ARCHIVE_ROOT")
MARKER = 'data-local-evidence="zmood-fig9-11-16-archive"'


class ZmoodHistoricAudit(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(r for r in self.doc["entries"] if r["doi"] == evidence.DOI)
        self.raw = next(r for r in load_manifest()["entries"] if r["doi"] == evidence.DOI)
        self.hist = next(r for r in classic_inventory()[0] if r["id"] == "4.2")

    def test_default_and_bad_binding(self):
        self.assertNotIn(MARKER, render_catalog(self.doc, include_historical=True))
        wrong = dict(self.hist, hardware_gate="verified")
        with self.assertRaisesRegex(ValueError, "canonical Zmood"):
            evidence.load_zmood_historic_audits_projection(
                "missing", "missing", "missing", self.row, self.raw, wrong
            )
        with self.assertRaisesRegex(ValueError, "requires historical"):
            render_catalog(self.doc, zmood_historic_audits_evidence=("a", "b", "c"))

    @unittest.skipUnless(SOURCE, "optional authorized exact local archives")
    def test_real_and_additive(self):
        root = Path(SOURCE)
        args = (
            root / "OEAL-Zmood-bode-audit.zip",
            root / "OEAL-wave27-zmood-switched-rl-evidence.zip",
            root / "Zmood-Holmes-2003-PR.pdf",
        )
        projection = evidence.load_zmood_historic_audits_projection(
            *args, self.row, self.raw, self.hist
        )
        section = evidence.render_local_zmood_historic_audits(projection)
        for token in ("1/14", "14/14", "2/14", "994", "6.31478", "20.4884", "214290", "Fig17"):
            self.assertIn(token, section)
        self.assertNotIn(SOURCE, section)
        self.assertNotIn("<img", section)
        # Direct renderer cannot be fed a fabricated aggregate.
        corrupt = copy.deepcopy(projection)
        corrupt[1]["cases"][0]["waveform_rms_error_a"] = 0
        with self.assertRaisesRegex(ValueError, "canonical aggregate"):
            evidence.render_local_zmood_historic_audits(corrupt)
        before = render_catalog(self.doc, include_historical=True)
        after = render_catalog(
            self.doc, include_historical=True, zmood_historic_audits_evidence=args
        )
        pattern = r'<section class="paper-local-evidence" ' + MARKER + r">.*?</section>"

        # Global local-evidence notice can legitimately differ; article content can not.
        def articles(page):
            return re.findall(r"<article\b.*?</article>", page, re.S)

        self.assertEqual(articles(before), articles(re.sub(pattern, "", after, flags=re.S)))
        self.assertIn(section, after)
        # Prior Fig12 route remains additive, without requiring unavailable old result bytes.
        from tools.workbench import paper_zmood_fig12_detune_evidence as prior

        with (
            patch.object(prior, "load_zmood_fig12_detune_projection", return_value={}),
            patch.object(
                prior,
                "render_local_zmood_fig12_detune",
                return_value="<section>PRIOR FIG12 FIXTURE</section>",
            ),
        ):
            old = render_catalog(
                self.doc, include_historical=True, zmood_fig12_evidence=("a", "b", "c")
            )
            both = render_catalog(
                self.doc,
                include_historical=True,
                zmood_fig12_evidence=("a", "b", "c"),
                zmood_historic_audits_evidence=args,
            )
            self.assertEqual(old, re.sub(pattern, "", both, flags=re.S))
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.zip"
            bad.write_bytes(args[0].read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "exact unlinked Zmood archive"):
                evidence.load_zmood_historic_audits_projection(
                    bad, *args[1:], self.row, self.raw, self.hist
                )
