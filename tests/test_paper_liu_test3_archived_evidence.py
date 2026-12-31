import copy
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_liu_test3_archived_evidence as w
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_LIU_TEST3_RESULT")
TRACK = os.getenv("OEAL_LIU_TEST3_TRACK")
SOURCE = os.getenv("OEAL_LIU_TEST3_SOURCE")
DISPLAY = os.getenv("OEAL_LIU_TEST3_DISPLAY")
TOKEN = '<section class="local-paper-evidence" data-local-evidence="liu-test3-archived">'


class TestLiuArchivePanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_liu_test3_archived_projection", side_effect=AssertionError):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", w.RESULT_SHA), ("a", "b", "c", "d", "e")):
            with self.assertRaises(ValueError):
                render_catalog(c, include_historical=True, liu_test3_archived_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["remaining_gate"] = "forged"
        with self.assertRaises(ValueError):
            render_catalog(
                forged, include_historical=True,
                liu_test3_archived_evidence=("a", w.RESULT_SHA, "b", "c", "d"),
            )

    @unittest.skipUnless(RESULT and TRACK and SOURCE and DISPLAY, "exact three archives")
    def test_actual(self):
        c = catalog()
        opts = dict(include_historical=True, frontier_evidence_index=True)
        args = (RESULT, w.RESULT_SHA, TRACK, SOURCE, DISPLAY)
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(SOURCE) as z:
                pdf = Path(d) / "source.pdf"
                pdf.write_bytes(z.read("source.pdf"))
            with zipfile.ZipFile(DISPLAY) as z:
                old_result = Path(d) / "old.json"
                old_receipt = Path(d) / "receipt.json"
                old_result.write_bytes(z.read("liu-test234-reviewed-1.json"))
                old_receipt.write_bytes(z.read("liu-test234-reviewed-1.receipt.json"))
            old = dict(liu_cta_test234_evidence=(old_result, old_receipt, pdf, w.b.DISPLAY_RESULT))
            prior = render_catalog(c, **opts, **old)
            with patch.object(w.b, "run", side_effect=AssertionError):
                after = render_catalog(c, liu_test3_archived_evidence=args, **opts, **old)
        a = after.index(TOKEN)
        z = after.index("</section>", a) + len("</section>")
        self.assertEqual(after[:a] + after[z:], prior)
        self.assertEqual(after.count('data-historical-gate="'), 240)
        self.assertEqual(after.count('data-frontier-unknown="1"'), 546)
        for label in ("0/6", "1/6", "宽4/6", "未重新计算", "新增原生步数0", "1214"):
            self.assertIn(label, after[a:z])
        for name in (RESULT, TRACK, SOURCE, DISPLAY, "file://", "<img", "<svg"):
            self.assertNotIn(name, after[a:z])
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "bad"
            fake.write_bytes(b"bad")
            for i in (0, 2, 3, 4):
                bad = list(args)
                bad[i] = fake
                with self.assertRaises(ValueError):
                    render_catalog(c, liu_test3_archived_evidence=bad, **opts)
            fake.unlink()
            fake.symlink_to(Path(TRACK))
            with self.assertRaises(ValueError):
                render_catalog(c, liu_test3_archived_evidence=(
                    RESULT, w.RESULT_SHA, fake, SOURCE, DISPLAY), **opts)
