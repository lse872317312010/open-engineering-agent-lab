import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_lizarraga_validation_labels_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_LIZARRAGA_VALIDATION_SOURCE")
RESULT = os.getenv("OEAL_LIZARRAGA_VALIDATION_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
TOKEN = '<section class="local-paper-evidence" data-local-evidence="lizarraga-validation-labels">'


class LizarragaValidationPanel(unittest.TestCase):
    def test_default_invalid(self):
        c = catalog()
        with patch.object(
            w, "load_lizarraga_validation_labels_projection", side_effect=AssertionError
        ):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", "b", "c"), ("a", w.RESULT_SHA, "")):
            with self.assertRaises(ValueError):
                render_catalog(c, lizarraga_validation_labels_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["remaining_gate"] = "fabricated"
        with self.assertRaises(ValueError):
            render_catalog(forged, lizarraga_validation_labels_evidence=("a", w.RESULT_SHA, "b"))
        row = catalog(doi=w.DOI)["entries"][0]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == w.DOI][0]
        with self.assertRaises(ValueError):
            w.load_lizarraga_validation_labels_projection(
                "unused", w.RESULT_SHA, "unused", dict(row, remaining_gate="forged"), raw
            )

    @unittest.skipUnless(SOURCE and RESULT, "exact reviewed aggregate and private source")
    def test_actual_scope_and_join(self):
        c = catalog()
        c["queue_sha256"] = "1" * 64
        for r in c["entries"]:
            r["queue_match"] = "not_in_queue"
        opt = dict(
            lizarraga_validation_labels_evidence=(RESULT, w.RESULT_SHA, SOURCE),
            include_historical=True,
        )
        with (
            patch("benchmarks.lizarraga_validation_labels.run", side_effect=AssertionError),
            patch("benchmarks.lizarraga_validation_labels.inspect", side_effect=AssertionError),
        ):
            page = render_catalog(c, frontier_evidence_index=True, **opt)
            noindex = render_catalog(c, **opt)
        self.assertEqual(re.sub(INDEX, "", page), noindex)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        for gate in ("algorithm", "native", "publication", "hardware"):
            row = re.search(
                rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">.*?</tr>', page, re.S
            )[0]
            self.assertIn(
                f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">', row
            )
        self.assertIn("真实验证配置未恢复", page)
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        # Existing firmware archive unavailable; exercise old-card route with explicit sentinel.
        with (
            patch(
                "tools.workbench.paper_lizarraga_firmware_evidence."
                "load_lizarraga_firmware_projection",
                return_value={"source_tree_sha256": "1" * 64, "runner_sha256": "2" * 64},
            ),
            patch(
                "tools.workbench.paper_lizarraga_firmware_evidence.render_local_lizarraga_firmware",
                return_value="<section>old marker</section>",
            ),
        ):
            old = render_catalog(
                c, lizarraga_firmware_evidence=("a", "b", "c"), include_historical=True
            )
            both = render_catalog(c, lizarraga_firmware_evidence=("a", "b", "c"), **opt)
        a = both.index(TOKEN)
        z = both.index("</section>", a) + len("</section>")
        self.assertEqual(both[:a] + both[z:], old)
