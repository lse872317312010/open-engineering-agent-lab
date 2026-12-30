import copy
import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench.paper_chen_table3_evidence import DOI, RESULT_SHA
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.environ.get("OEAL_CHEN_TABLE3_PDF")
RESULT = os.environ.get("OEAL_CHEN_TABLE3_RESULT")
QUEUE = os.environ.get("OEAL_CHEN_TABLE3_QUEUE")
PRIOR = os.environ.get("OEAL_CHEN_IDV_RESULT")
PRIOR_SHA = "bb623ebd0dddfafb31406e5b2638ea91c1438943559a689ae6e316e81d9ee8ee"


def articles(html):
    return {
        m.group(2): m.group(1)
        for m in re.finditer(r'(<article\b[^>]*\bid="([^"]+)"[^>]*>.*?</article>)', html, re.S)
    }


class ChenTable3RouteTest(unittest.TestCase):
    def test_wrong_route(self):
        doc = catalog()
        evidence = ("/missing", "0" * 64, "/missing")
        with self.assertRaisesRegex(ValueError, "reviewed Chen Table3"):
            render_catalog(doc, include_historical=True, chen_table3_evidence=evidence)
        wrong = next(row["doi"] for row in doc["entries"] if row["doi"] != DOI)
        with self.assertRaisesRegex(ValueError, "canonical source paper"):
            render_catalog(catalog(doi=wrong), chen_table3_evidence=evidence)
        changed = copy.deepcopy(doc)
        next(row for row in changed["entries"] if row["doi"] == DOI)["source_url"] = (
            "https://example.com/"
        )
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(changed, chen_table3_evidence=evidence)
        with self.assertRaises(ValueError):
            render_catalog(doc, chen_table3_evidence=("/missing",))

    @unittest.skipUnless(SOURCE and RESULT, "private source/result required")
    def test_append_only_and_no_replay(self):
        docs = [catalog()]
        if QUEUE:
            docs.append(json.loads(Path(QUEUE).read_text()))
        kwargs = {"chen_idv_evidence": (PRIOR, PRIOR_SHA, SOURCE)} if PRIOR else {}
        with (
            patch(
                "benchmarks.chen_table3_cost_identity.build",
                side_effect=AssertionError("replay prohibited"),
            ),
            patch(
                "benchmarks.chen_idv_affrls_loop.integrate",
                side_effect=AssertionError("native replay prohibited"),
            ),
        ):
            for doc in docs:
                before = render_catalog(doc, include_historical=True, **kwargs)
                after = render_catalog(
                    doc,
                    include_historical=True,
                    chen_table3_evidence=(RESULT, RESULT_SHA, SOURCE),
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
                    'data-local-evidence="selected-artifact-binding"><h4>Chen Table3'
                )
                end = fragment.index("</section>", start) + len("</section>")
                self.assertEqual(fragment[:start] + fragment[end:], a[changed[0]])
                self.assertIn("0/8", fragment[start:end])
                self.assertNotIn(SOURCE, after)
                self.assertNotIn(RESULT, after)


if __name__ == "__main__":
    unittest.main()
