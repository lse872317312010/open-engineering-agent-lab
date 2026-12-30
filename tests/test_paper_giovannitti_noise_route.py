import copy
import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_giovannitti_noise_evidence import DOI, RESULT_SHA

SOURCE = os.environ.get("OEAL_GIOV_NOISY_SOURCE")
RESULT = os.environ.get("OEAL_GIOV_NOISY_RESULT")
QUEUE = os.environ.get("OEAL_GIOV_NOISY_QUEUE")
PRIOR = os.environ.get("OEAL_GIOV_PRIOR_RESULT")
PRIOR_SHA = "2048e222c0788947703321f708485a8190ff3f6df118c5fb334da3c696ee6591"


def articles(html):
    return {
        m.group(2): m.group(1)
        for m in re.finditer(r'(<article\b[^>]*\bid="([^"]+)"[^>]*>.*?</article>)', html, re.S)
    }


class GiovannittiNoiseRouteTest(unittest.TestCase):
    def test_wrong_route(self):
        doc = catalog()
        evidence = ("/missing", "0" * 64, "/missing")
        with self.assertRaisesRegex(ValueError, "reviewed Giovannitti"):
            render_catalog(doc, include_historical=True, giovannitti_noise_evidence=evidence)
        wrong = next(r["doi"] for r in doc["entries"] if r["doi"] != DOI)
        with self.assertRaisesRegex(ValueError, "canonical source paper"):
            render_catalog(catalog(doi=wrong), giovannitti_noise_evidence=evidence)
        bad = copy.deepcopy(doc)
        next(r for r in bad["entries"] if r["doi"] == DOI)["source_url"] = "https://example.com/"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(bad, giovannitti_noise_evidence=evidence)
        with self.assertRaises(ValueError):
            render_catalog(doc, giovannitti_noise_evidence=("/missing",))

    @unittest.skipUnless(SOURCE and RESULT, "operator-local exact source/result required")
    def test_append_prior_no_replay(self):
        docs = [catalog()]
        if QUEUE:
            docs.append(json.loads(Path(QUEUE).read_text()))
        kwargs = {"giovannitti_evidence": (PRIOR, PRIOR_SHA, SOURCE)} if PRIOR else {}
        with (
            patch(
                "benchmarks.giovannitti_noisy_families.noise_values",
                side_effect=AssertionError("decode prohibited"),
            ),
            patch(
                "benchmarks.giovannitti_noisy_families.run",
                side_effect=AssertionError("replay prohibited"),
            ),
            patch(
                "benchmarks.frontier_giovannitti_backlash.model",
                side_effect=AssertionError("DAG forbidden"),
            ),
        ):
            for doc in docs:
                before = render_catalog(doc, include_historical=True, **kwargs)
                after = render_catalog(
                    doc,
                    include_historical=True,
                    giovannitti_noise_evidence=(RESULT, RESULT_SHA, SOURCE),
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
                    'data-local-evidence="selected-artifact-binding"><h4>Giovannitti 背隙虚拟传感器'
                )
                end = fragment.index("</section>", start) + len("</section>")
                self.assertEqual(fragment[:start] + fragment[end:], a[changed[0]])
                self.assertIn("450/450", fragment[start:end])
                self.assertNotIn(RESULT, after)
                self.assertNotIn(SOURCE, after)


if __name__ == "__main__":
    unittest.main()
