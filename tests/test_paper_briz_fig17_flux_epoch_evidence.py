import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_briz_fig17_flux_epoch_evidence as w
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_BRIZ_FIG17_EPOCH_RESULT")
ARCHIVE = os.getenv("OEAL_BRIZ_FIG17_ARCHIVE")
TOKEN = '<section class="local-paper-evidence" data-local-evidence="briz-fig17-flux-epoch">'


class BrizHistoricalPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_briz_fig17_flux_epoch_projection", side_effect=AssertionError):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", w.RESULT_SHA), ("a", "b", "c")):
            with self.assertRaises(ValueError):
                render_catalog(c, briz_fig17_flux_epoch_evidence=opt)
        with self.assertRaises(ValueError):
            render_catalog(
                c, include_historical=True, briz_fig17_flux_epoch_evidence=("a", w.RESULT_SHA, "b")
            )

    @unittest.skipUnless(RESULT and ARCHIVE, "exact reviewed archive/result")
    def test_actual_preserves_old_panel(self):
        c = catalog()
        opts = dict(include_historical=True, frontier_evidence_index=True)
        marker = "<section>historic Briz Fig21 marker</section>"
        with (
            patch(
                "tools.workbench.paper_briz_induction_fig21_evidence."
                "load_briz_induction_fig21_projection",
                return_value={},
            ),
            patch(
                "tools.workbench.paper_briz_induction_fig21_evidence."
                "render_local_briz_induction_fig21",
                return_value=marker,
            ),
            patch.object(w.b, "trajectory", side_effect=AssertionError),
            patch.object(w.b, "run", side_effect=AssertionError),
        ):
            old = render_catalog(c, briz_fig21_evidence=("a", "b", "c"), **opts)
            both = render_catalog(
                c, briz_fig21_evidence=("a", "b", "c"),
                briz_fig17_flux_epoch_evidence=(RESULT, w.RESULT_SHA, ARCHIVE), **opts,
            )
        a = both.index(TOKEN)
        z = both.index("</section>", a) + len("</section>")
        self.assertEqual(both[:a] + both[z:], old)
        self.assertEqual(both.count('data-historical-gate="'), 240)
        self.assertEqual(both.count('data-frontier-unknown="1"'), 546)
        for t in ("没有重新读取原PDF", "仅改变补偿通道年龄", "全部12条件", "0.103514A"):
            self.assertIn(t, both[a:z])
        for p in (RESULT, ARCHIVE, "file://", "data:image"):
            self.assertNotIn(p, both[a:z])
        hist = next(r for r in classic_inventory()[0] if r["id"] == "5.1")
        for changed in (dict(hist, next_gate="fabricated"),):
            with self.assertRaises(ValueError):
                w.load_briz_fig17_flux_epoch_projection(RESULT, w.RESULT_SHA, ARCHIVE, changed)
        with self.assertRaises(ValueError):
            w.load_briz_fig17_flux_epoch_projection(RESULT, "0" * 64, ARCHIVE, hist)
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "result.json"
            q.write_bytes(Path(RESULT).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w.load_briz_fig17_flux_epoch_projection(q, w.RESULT_SHA, ARCHIVE, hist)
            q.unlink()
            q.symlink_to(Path(RESULT))
            with self.assertRaises(ValueError):
                w.load_briz_fig17_flux_epoch_projection(q, w.RESULT_SHA, ARCHIVE, hist)
            a = Path(d) / "wrong.zip"
            a.write_bytes(Path(ARCHIVE).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w.load_briz_fig17_flux_epoch_projection(RESULT, w.RESULT_SHA, a, hist)
            a.unlink()
            a.symlink_to(Path(ARCHIVE))
            with self.assertRaises(ValueError):
                w.load_briz_fig17_flux_epoch_projection(RESULT, w.RESULT_SHA, a, hist)
