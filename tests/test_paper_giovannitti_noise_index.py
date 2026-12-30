"""Only authenticated author noise-family evidence contributes to the index."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_giovannitti_noise_evidence as witness
from tools.workbench.paper_experiments import render_catalog

UNKNOWN = "本次未加载相应核验凭证"
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.environ.get("OEAL_GIOV_NOISY_SOURCE")
RESULT = os.environ.get("OEAL_GIOV_NOISY_RESULT")
QUEUE = os.environ.get("OEAL_GIOV_NOISY_QUEUE")


def cell(page, dimension):
    row = re.search(rf'<tr data-frontier-index-doi="{re.escape(witness.DOI)}">(.*?)</tr>', page)
    if row is None:
        raise AssertionError("missing exact frontier row")
    match = re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>', row.group(1))
    if match is None:
        raise AssertionError("missing exact frontier dimension")
    return match.group(1)


class GiovannittiNoiseIndex(unittest.TestCase):
    def test_no_source_no_upgrade(self):
        with patch.object(witness, "load_giovannitti_noise_projection",
                          side_effect=AssertionError("no IO")):
            doc = catalog()
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
            baseline = render_catalog(doc, include_historical=True)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(re.sub(INDEX, "", page), baseline)

    def test_wrong_identity_and_partial(self):
        doc = catalog()
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opts = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, giovannitti_noise_evidence=("a", "b", "c"), **opts)
        with self.assertRaises(ValueError):
            render_catalog(doc, giovannitti_noise_evidence=("a",), **opts)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, giovannitti_noise_evidence=("a", "0" * 64, "c"), **opts)
        other = next(r["doi"] for r in doc["entries"] if r["doi"] != witness.DOI)
        with self.assertRaisesRegex(ValueError, "canonical"):
            render_catalog(catalog(doi=other), giovannitti_noise_evidence=("a", "b", "c"), **opts)

    @unittest.skipUnless(SOURCE and RESULT, "exact existing author bytes and aggregate required")
    def test_actual_source_static_scope(self):
        docs = [catalog()]
        if QUEUE:
            docs.append(json.loads(Path(QUEUE).read_text()))
        opts = {"giovannitti_noise_evidence": (RESULT, witness.RESULT_SHA, SOURCE)}
        with (
            patch("benchmarks.giovannitti_noisy_families.noise_values",
                  side_effect=AssertionError("decode prohibited")),
            patch("benchmarks.giovannitti_noisy_families.run",
                  side_effect=AssertionError("replay prohibited")),
            patch("benchmarks.frontier_giovannitti_backlash.model",
                  side_effect=AssertionError("DAG forbidden")),
        ):
            for doc in docs:
                before = render_catalog(doc, include_historical=True, **opts)
                page = render_catalog(
                    doc, include_historical=True, frontier_evidence_index=True, **opts
                )
                self.assertEqual(re.sub(INDEX, "", page), before)
                self.assertEqual(page.count('data-frontier-index-doi="'), 91)
                self.assertEqual(page.count('data-historical-gate="'), 240)
                self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
                self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
                for gate in ("algorithm", "native", "publication", "hardware"):
                    self.assertIn(UNKNOWN, cell(page, gate))
                self.assertIn("EUPL-1.2", cell(page, "source"))
                self.assertIn(witness.RESULT_SHA, cell(page, "source"))
                self.assertIn("14 份不同残差", cell(page, "diagnostic"))
                self.assertIn("13 个正比例族", cell(page, "diagnostic"))
                self.assertIn("450/450", cell(page, "diagnostic"))
                self.assertNotIn(SOURCE, page)
                self.assertNotIn(RESULT, page)
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(ValueError):
            render_catalog(docs[0], frontier_evidence_index=True,
                           giovannitti_noise_evidence=(RESULT, witness.RESULT_SHA, temp))
