"""Tulupov opt-in exact aggregate; no source code execution or replay."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_tulupov_cross_machine_evidence as evidence
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_TULUPOV_CROSS_SOURCE")
RESULT = os.getenv("OEAL_TULUPOV_CROSS_RESULT")
MARKER = 'data-local-evidence="tulupov-cross-machine"'


class TulupovPanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog(doi=evidence.DOI)
        self.row = self.doc["entries"][0]
        self.manifest = next(r for r in load_manifest()["entries"] if r["doi"] == evidence.DOI)

    def test_default_and_bad_bindings(self):
        self.assertNotIn(MARKER, render_catalog(self.doc))
        for row, raw in [
            (dict(self.row, title="bad"), self.manifest),
            (self.row, dict(self.manifest, title="bad")),
        ]:
            with self.assertRaisesRegex(ValueError, "canonical Tulupov"):
                evidence.load_tulupov_cross_machine_projection(
                    "missing", "bad", "missing", row, raw
                )
        with self.assertRaisesRegex(ValueError, "exact reviewed Tulupov"):
            render_catalog(self.doc, tulupov_cross_machine_evidence=("missing", "bad", "missing"))
        with self.assertRaisesRegex(ValueError, "requires result"):
            render_catalog(self.doc, tulupov_cross_machine_evidence=("missing",))

    @unittest.skipUnless(SOURCE and RESULT, "optional exact private files")
    def test_real_opt_in_and_queue_join(self):
        r = evidence.load_tulupov_cross_machine_projection(
            RESULT, evidence.RESULT_SHA, SOURCE, self.row, self.manifest
        )
        section = evidence.render_local_tulupov_cross_machine(r)
        for value in ("0.697441", "0.696", "62个", "937", "WCET", "15/15", "372行"):
            self.assertIn(value, section)
        self.assertNotIn(SOURCE, section)
        args = {"tulupov_cross_machine_evidence": (RESULT, evidence.RESULT_SHA, SOURCE)}
        self.assertIn(section, render_catalog(self.doc, **args))
        joined = copy.deepcopy(self.doc)
        joined["queue_sha256"] = "1" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata={
                "doi": evidence.DOI,
                "title": "Metadata only",
                "year": 2026,
                "evidence_level": "metadata_only",
            },
        )
        self.assertIn(section, render_catalog(joined, **args))
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_bytes(Path(RESULT).read_bytes() + b" ")
            with self.assertRaisesRegex(
                ValueError, "reviewed Tulupov cross-machine aggregate differs"
            ):
                evidence.load_tulupov_cross_machine_projection(
                    bad, evidence.RESULT_SHA, SOURCE, self.row, self.manifest
                )
