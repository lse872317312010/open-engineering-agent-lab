import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_wang_vfs_fig13_evidence import (
    DOI,
    PRIOR,
    PRIOR_SHA,
    RESULT,
    load_wang_vfs_fig13_projection,
    render_local_wang_vfs_fig13,
)


def row():
    return dict(
        doi=DOI,
        intake_cohort="fixed24",
        input_policy="operator_local",
        entrypoint=dict(path=PRIOR, sha256=PRIOR_SHA),
    )


class WangPanelIdentity(unittest.TestCase):
    def test_wrong_prior(self):
        with self.assertRaisesRegex(ValueError, "reviewed Wang"):
            load_wang_vfs_fig13_projection("x", "y", "z", "q", "0" * 64, row())
        r = row()
        r["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "canonical prior"):
            load_wang_vfs_fig13_projection("x", "y", "z", "q", RESULT, r)


VARS = (
    "OEAL_WANG_VFS_FIG13_PDF",
    "OEAL_WANG_VFS_FIG13_PAGES",
    "OEAL_WANG_VFS_FIG13_RESULT",
    "OEAL_WANG_VFS_FIG13_RECEIPT",
)


@unittest.skipUnless(all(os.getenv(k) for k in VARS), "exact source and reviewed artifacts absent")
class WangPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf, cls.pages, cls.result, cls.receipt = [Path(os.environ[k]).resolve() for k in VARS]

    def load(self, result=None, receipt=None, pages=None):
        return load_wang_vfs_fig13_projection(
            result or self.result,
            receipt or self.receipt,
            self.pdf,
            pages or self.pages,
            RESULT,
            row(),
        )

    def test_exact_panel(self):
        p = self.load()
        page = render_local_wang_vfs_fig13(p)
        self.assertEqual(page, render_local_wang_vfs_fig13(self.load()))
        for s in (
            "150011",
            "600044",
            "1.4925e-07",
            "2,500,001",
            "1,250,001",
            "0.335103",
            "量纲不一致",
            "300 V",
            "5.22556",
            "-8.17388",
            "4.4232",
            "3.99822",
            "1/1.4 A",
            "6/6",
            "未比较",
        ):
            self.assertIn(s, page)
        for v in (self.pdf, self.pages, self.result, self.receipt):
            self.assertNotIn(str(v), page)
        for token in ("<img", "<svg", "<script", "<polyline"):
            self.assertNotIn(token, page)
        self.assertEqual(page.count("<tr>"), 33)

    def test_tamper_and_link(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(self.result.read_bytes().replace(b"150011", b"150012", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(result=p)
            p.write_bytes(self.receipt.read_bytes().replace(b"10.3390", b"10.3391", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(receipt=p)
            q = Path(d) / "pages"
            q.mkdir()
            (q / "page-3.rgb").symlink_to(self.pages / "page-3.rgb")
            with self.assertRaisesRegex(ValueError, "linked or missing"):
                self.load(pages=q)
