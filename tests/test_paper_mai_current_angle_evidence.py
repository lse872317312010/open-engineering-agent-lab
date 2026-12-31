"""Opt-in Mai exact private aggregate and unchanged historical panel."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_mai_current_angle_evidence as evidence
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_MAI_CURRENT_ANGLE_RESULT")
SOURCE = os.getenv("OEAL_MAI_SOURCE_ROOT")
OLD = os.getenv("OEAL_MAI_MIXED_RESULT")
MARKER = 'data-local-evidence="mai-current-angle-holdout"'


class MaiCurrentAnglePanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog(doi=evidence.DOI)
        self.row = self.doc["entries"][0]
        self.manifest = next(r for r in load_manifest()["entries"] if r["doi"] == evidence.DOI)

    def test_default_and_rejected_bindings(self):
        self.assertNotIn(MARKER, render_catalog(self.doc))
        for row, raw in [
            (dict(self.row, title="bad"), self.manifest),
            (self.row, dict(self.manifest, title="bad")),
        ]:
            with self.assertRaisesRegex(ValueError, "canonical Mai holdout"):
                evidence.load_mai_current_angle_projection("missing", "bad", "missing", row, raw)
        with self.assertRaisesRegex(ValueError, "exact reviewed Mai"):
            render_catalog(self.doc, mai_current_angle_evidence=("missing", "bad", "missing"))
        with self.assertRaisesRegex(ValueError, "requires result"):
            render_catalog(self.doc, mai_current_angle_evidence=("missing",))

    @unittest.skipUnless(RESULT and SOURCE, "optional exact private files")
    def test_real_opt_in_and_join(self):
        p = evidence.load_mai_current_angle_projection(
            RESULT, evidence.RESULT_SHA, SOURCE, self.row, self.manifest
        )
        section = evidence.render_local_mai_current_angle(p)
        self.assertIn("342", section)
        self.assertIn("324", section)
        self.assertIn("9180", section)
        self.assertIn("212 / 94 / 0", section)
        self.assertNotIn(str(SOURCE), section)
        args = {"mai_current_angle_evidence": (RESULT, evidence.RESULT_SHA, SOURCE)}
        joined = copy.deepcopy(self.doc)
        joined["queue_sha256"] = "1" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata={
                "doi": evidence.DOI,
                "title": "Metadata only",
                "year": 2023,
                "evidence_level": "metadata_only",
            },
        )
        self.assertIn(section, render_catalog(joined, **args))
        self.assertIn(section, render_catalog(self.doc, **args))
        self.assertNotIn(MARKER, render_catalog(self.doc))
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "tamper.json"
            bad.write_bytes(Path(RESULT).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "reviewed Mai holdout aggregate differs"):
                evidence.load_mai_current_angle_projection(
                    bad, evidence.RESULT_SHA, SOURCE, self.row, self.manifest
                )

    @unittest.skipUnless(RESULT and SOURCE and OLD, "optional exact prior and new private files")
    def test_preserve_old_panel(self):
        from tools.workbench.paper_mai_mixed_holonomy_evidence import RESULT_SHA

        old = {"mai_mixed_holonomy_evidence": (OLD, RESULT_SHA, SOURCE)}
        before = render_catalog(self.doc, **old)
        after = render_catalog(
            self.doc, **old, mai_current_angle_evidence=(RESULT, evidence.RESULT_SHA, SOURCE)
        )
        pat = (
            r'<section class="local-paper-evidence" '
            r'data-local-evidence="mai-current-angle-holdout">.*?</section>'
        )
        self.assertEqual(re.sub(pat, "", after, flags=re.S), before)
