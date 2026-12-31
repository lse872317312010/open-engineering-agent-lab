"""Private Jiang AB7 archive-only panel with historical identity checks."""
import copy
import os
import re
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_jiang_ab7_archived_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in inventory()[0] if r["doi"] == panel.DOI),
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class JiangAb7PanelTests(unittest.TestCase):
    def test_scope_guards(self):
        for i in range(3):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_jiang_ab7_archived_projection("missing", panel.RESULT_SHA, "missing", *a)
        doc = catalog()
        self.assertNotIn("jiang-ab7-archived", render_catalog(doc))
        options = {"jiang_ab7_archived_evidence": ("missing", "0"*64, "missing")}
        with self.assertRaisesRegex(ValueError, "historical inventory"):
            render_catalog(doc, **options)
        with self.assertRaisesRegex(ValueError, "reviewed Jiang"):
            render_catalog(doc, include_historical=True, **options)
        with self.assertRaisesRegex(ValueError, "reviewed JSON"):
            render_catalog(doc, include_historical=True, jiang_ab7_archived_evidence=("x",))

    @unittest.skipUnless(os.getenv("OEAL_JIANG_AB7_ARCHIVE") and os.getenv("OEAL_JIANG_AB7_RESULT"),
                         "private exact archive/aggregate absent")
    def test_actual_append_and_rejection(self):
        result = Path(os.environ["OEAL_JIANG_AB7_RESULT"]).resolve()
        archive = Path(os.environ["OEAL_JIANG_AB7_ARCHIVE"]).resolve()
        projection = panel.load_jiang_ab7_archived_projection(
            result, panel.RESULT_SHA, archive, *rows()
        )
        fragment = panel.render_local_jiang_ab7_archived(projection)
        self.assertEqual(fragment.count("无完整窗口统计"), 2)
        for v in ("54,070", "12.014140", "12.517986", "13.309353", "3.799905",
                  "1.011823", "9.693794", "12.84A", "12.85A", "未重新核验原PDF",
                  "给定", "历史四门槛"):
            self.assertIn(v, fragment)
        for v in (str(result), str(archive), "<svg", "<img", "<script", "<iframe"):
            self.assertNotIn(v, fragment)
        doc = catalog()
        original = copy.deepcopy(doc)
        options = {"jiang_ab7_archived_evidence": (result, panel.RESULT_SHA, archive)}
        before = render_catalog(doc, include_historical=True)
        after = render_catalog(doc, include_historical=True, **options)
        self.assertEqual(after.count('data-local-evidence="jiang-ab7-archived"'), 1)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article, after.replace(fragment, ""), re.S),
                         re.findall(article, before, re.S))
        self.assertEqual(doc, original)
        # Direct source-byte and link guards, copies only.
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp)/"fake.zip"
            b = bytearray(archive.read_bytes())
            b[-1] ^= 1
            fake.write_bytes(b)
            with self.assertRaisesRegex(ValueError, "archive identity"):
                panel.load_jiang_ab7_archived_projection(result, panel.RESULT_SHA, fake, *rows())
            link = Path(tmp)/"link.zip"
            link.symlink_to(archive)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                panel.load_jiang_ab7_archived_projection(result, panel.RESULT_SHA, link, *rows())
            fake_result = Path(tmp)/"fake.json"
            fake_result.write_bytes(result.read_bytes().replace(b"54070", b"54071"))
            with self.assertRaisesRegex(ValueError, "aggregate differs"):
                panel.load_jiang_ab7_archived_projection(
                    fake_result, panel.RESULT_SHA, archive, *rows()
                )


if __name__ == "__main__":
    unittest.main()
