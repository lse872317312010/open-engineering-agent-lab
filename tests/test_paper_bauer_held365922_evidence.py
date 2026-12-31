"""Bauer private held trial panel source-bound, no replay."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_bauer_held365922_evidence as evidence
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_BAUER_HELD_ROOT")
FROZEN = os.getenv("OEAL_BAUER_HELD_FROZEN")
RESULT = os.getenv("OEAL_BAUER_HELD_RESULT")
MARKER = 'data-local-evidence="bauer-held365922"'


class BauerHeldPanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog(doi=evidence.DOI)
        self.row = self.doc["entries"][0]
        self.manifest = next(r for r in load_manifest()["entries"] if r["doi"] == evidence.DOI)

    def test_default_and_bad_binding(self):
        self.assertNotIn(MARKER, render_catalog(self.doc))
        for row, raw in [
            (dict(self.row, title="bad"), self.manifest),
            (self.row, dict(self.manifest, title="bad")),
        ]:
            with self.assertRaisesRegex(ValueError, "canonical Bauer"):
                evidence.load_bauer_held_projection(
                    "missing", "bad", "missing", "missing", row, raw
                )
        with self.assertRaisesRegex(ValueError, "requires result"):
            render_catalog(self.doc, bauer_held365922_evidence=("missing",))
        with self.assertRaisesRegex(ValueError, "exact reviewed Bauer"):
            render_catalog(
                self.doc, bauer_held365922_evidence=("missing", "bad", "missing", "missing")
            )

    @unittest.skipUnless(SOURCE and FROZEN and RESULT, "optional exact private artifacts")
    def test_opt_in_and_join(self):
        r = evidence.load_bauer_held_projection(
            RESULT, evidence.RESULT_SHA, SOURCE, FROZEN, self.row, self.manifest
        )
        section = evidence.render_local_bauer_held(r)
        for value in ("零", "0个合格原生输出", "13", "276", "预测偏置与实测均值", "时间冻结"):
            if value == "零":
                continue
            self.assertIn(value, section)
        self.assertNotIn(SOURCE, section)
        args = {"bauer_held365922_evidence": (RESULT, evidence.RESULT_SHA, SOURCE, FROZEN)}
        self.assertIn(section, render_catalog(self.doc, **args))
        joined = copy.deepcopy(self.doc)
        joined["queue_sha256"] = "1" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata={
                "doi": evidence.DOI,
                "title": "Metadata only",
                "year": 2025,
                "evidence_level": "metadata_only",
            },
        )
        self.assertIn(section, render_catalog(joined, **args))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "changed.json"
            p.write_bytes(Path(FROZEN).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "temporal frozen"):
                evidence.load_bauer_held_projection(
                    RESULT, evidence.RESULT_SHA, SOURCE, p, self.row, self.manifest
                )
