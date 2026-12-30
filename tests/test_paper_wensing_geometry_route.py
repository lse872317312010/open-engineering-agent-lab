import copy
import json
import os
import re
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_wensing_geometry_evidence import DOI, RESULT_SHA

SOURCE = os.environ.get("OEAL_WENSING_PDF")
RESULT = os.environ.get("OEAL_WENSING_GEOMETRY_RESULT")
QUEUE = os.environ.get("OEAL_WENSING_QUEUE_CATALOG")


def articles(html):
    return {
        match.group(2): match.group(1)
        for match in re.finditer(r'(<article\b[^>]*\bid="([^"]+)"[^>]*>.*?</article>)', html, re.S)
    }


class WensingGeometryRouteTest(unittest.TestCase):
    def test_bad_route(self):
        doc = catalog()
        evidence = ("/missing", "0" * 64, "/missing")
        with self.assertRaisesRegex(ValueError, "historical inventory"):
            render_catalog(doc, wensing_geometry_evidence=evidence)
        with self.assertRaisesRegex(ValueError, "reviewed Wensing"):
            render_catalog(doc, include_historical=True, wensing_geometry_evidence=evidence)
        altered = copy.deepcopy(doc)
        row = next(r for r in altered["entries"] if r["doi"] == DOI.lower())
        row["source_url"] = "https://example.com/"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(altered, include_historical=True, wensing_geometry_evidence=evidence)

    @unittest.skipUnless(SOURCE and RESULT, "private exact inputs required")
    def test_append_only(self):
        for doc in (catalog(), json.loads(Path(QUEUE).read_text()) if QUEUE else catalog()):
            before = render_catalog(doc, include_historical=True)
            after = render_catalog(
                doc, include_historical=True, wensing_geometry_evidence=(RESULT, RESULT_SHA, SOURCE)
            )
            a, b = articles(before), articles(after)
            self.assertEqual(len(a), 151)
            self.assertEqual(list(a), list(b))
            changed = [key for key in a if a[key] != b[key]]
            self.assertEqual(len(changed), 1)
            self.assertIn("Wensing Fig.5", b[changed[0]])
            self.assertNotIn("Wensing Fig.5", a[changed[0]])
            self.assertIn("0.720353", b[changed[0]])
            self.assertIn("5/6", b[changed[0]])
            # Exact insertion in one article, not substitution.
            start = b[changed[0]].index(
                '<section class="paper-local-evidence" '
                'data-local-evidence="selected-artifact-binding"><h4>Wensing Fig.5'
            )
            stop = b[changed[0]].index("</section>", start) + len("</section>")
            self.assertEqual(b[changed[0]][:start] + b[changed[0]][stop:], a[changed[0]])
            self.assertNotIn(SOURCE, after)
            self.assertNotIn(RESULT, after)


if __name__ == "__main__":
    unittest.main()
