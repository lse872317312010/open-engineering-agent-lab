import copy
import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench.paper_bam_reversal_evidence import DOI, RESULT_SHA
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.environ.get("OEAL_BAM_REVERSAL_SOURCE")
RESULT = os.environ.get("OEAL_BAM_REVERSAL_RESULT")
QUEUE = os.environ.get("OEAL_BAM_REVERSAL_QUEUE")
PRIOR = os.environ.get("OEAL_BAM_EROB_PRIOR_RESULT")
PRIOR_SHA = "bf72f75d8dcf28c883cfef369f89cd07a0ec8af65a859fdd0e0fce1d4d22bd71"


def articles(html):
    return {
        m.group(2): m.group(1)
        for m in re.finditer(r'(<article\b[^>]*\bid="([^"]+)"[^>]*>.*?</article>)', html, re.S)
    }


class BamReversalRouteTest(unittest.TestCase):
    def test_wrong_route(self):
        doc = catalog()
        evidence = ("/missing", "0" * 64, "/missing")
        with self.assertRaisesRegex(ValueError, "reviewed BAM reversal"):
            render_catalog(doc, include_historical=True, bam_reversal_evidence=evidence)
        wrong = next(row["doi"] for row in doc["entries"] if row["doi"] != DOI)
        with self.assertRaisesRegex(ValueError, "canonical source paper"):
            render_catalog(catalog(doi=wrong), bam_reversal_evidence=evidence)
        bad = copy.deepcopy(doc)
        next(r for r in bad["entries"] if r["doi"] == DOI)["source_url"] = "https://example.com/"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(bad, bam_reversal_evidence=evidence)
        with self.assertRaises(ValueError):
            render_catalog(doc, bam_reversal_evidence=("/missing",))

    @unittest.skipUnless(RESULT and SOURCE, "operator-local exact source/result required")
    def test_append_and_no_decode(self):
        docs = [catalog()]
        if QUEUE:
            docs.append(json.loads(Path(QUEUE).read_text()))
        kwargs = {"bam_erob_evidence": (PRIOR, PRIOR_SHA, SOURCE)} if PRIOR else {}
        with (
            patch(
                "benchmarks.frontier_bam_erob.parse_logs",
                side_effect=AssertionError("decode prohibited"),
            ),
            patch(
                "benchmarks.bam_erob_reversal_local.run",
                side_effect=AssertionError("replay prohibited"),
            ),
        ):
            for doc in docs:
                before = render_catalog(doc, include_historical=True, **kwargs)
                after = render_catalog(
                    doc,
                    include_historical=True,
                    bam_reversal_evidence=(RESULT, RESULT_SHA, SOURCE),
                    **kwargs,
                )
                a, b = articles(before), articles(after)
                self.assertEqual(len(a), 151)
                self.assertEqual(list(a), list(b))
                changed = [key for key in a if a[key] != b[key]]
                self.assertEqual(len(changed), 1)
                fragment = b[changed[0]]
                start = fragment.index(
                    '<section class="paper-local-evidence" '
                    'data-local-evidence="selected-artifact-binding"><h4>BAM eRob 实测换向'
                )
                end = fragment.index("</section>", start) + len("</section>")
                self.assertEqual(fragment[:start] + fragment[end:], a[changed[0]])
                self.assertIn("0/49", fragment[start:end])
                self.assertNotIn(SOURCE, after)
                self.assertNotIn(RESULT, after)


if __name__ == "__main__":
    unittest.main()
