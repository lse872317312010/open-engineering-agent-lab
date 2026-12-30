"""Canonical/source pin and private rendering safeguards."""

import os
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench import paper_bauer_direction_transfer_evidence as e


class BauerDirectionPanel(unittest.TestCase):
    def test_bad_hash_and_row(self):
        with self.assertRaisesRegex(ValueError, "reviewed Bauer transfer"):
            e.load_bauer_direction_transfer_projection("/missing", "0" * 64, "/missing", {})
        with self.assertRaisesRegex(ValueError, "canonical Bauer"):
            e.load_bauer_direction_transfer_projection("/missing", e.RESULT_SHA, "/missing", {})

    @unittest.skipUnless(
        os.getenv("OEAL_BAUER_DIRECTION_ROOT") and os.getenv("OEAL_BAUER_DIRECTION_RESULT"),
        "operator-local source/results required",
    )
    def test_actual(self):
        row = next(q for q in load_manifest()["entries"] if q["doi"] == e.DOI)
        result = Path(os.environ["OEAL_BAUER_DIRECTION_RESULT"]).resolve()
        root = Path(os.environ["OEAL_BAUER_DIRECTION_ROOT"]).resolve()
        r = e.load_bauer_direction_transfer_projection(result, e.RESULT_SHA, root, row)
        h = e.render_local_bauer_direction_transfer(r)
        self.assertIn("0.304814", h)
        self.assertIn("0.039712", h)
        self.assertIn("原文§II-C明确对正反转分别估计参数集", h)
        self.assertIn("失配不评价原作者方向专用模型", h)
        for t in ("<script", "base64", "<img", str(root), str(result)):
            self.assertNotIn(t, h)
