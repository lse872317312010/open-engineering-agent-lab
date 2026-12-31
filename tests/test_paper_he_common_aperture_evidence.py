import copy
import os
import re
import unittest
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_he_common_aperture_evidence as w
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_HE_COMMON_APERTURE_RESULT")
TOKEN = '<section class="local-paper-evidence" data-local-evidence="he-common-aperture">'


class HeCommonAperturePanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_he_common_aperture_projection", side_effect=AssertionError):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", w.RESULT_SHA), ("a", "b", "c")):
            with self.assertRaises(ValueError):
                render_catalog(c, he_common_aperture_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["remaining_gate"] = "fabricated"
        with self.assertRaises(ValueError):
            render_catalog(
                forged, include_historical=True, he_common_aperture_evidence=("a", w.RESULT_SHA)
            )
        hist = [r for r in inventory()[0] if r["doi"] == w.DOI][0]
        row = catalog(doi=w.DOI)["entries"][0]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == w.DOI][0]
        for h, c, m in (
            (dict(hist, next_gate="forged"), row, raw),
            (hist, dict(row, remaining_gate="forged"), raw),
            (hist, row, dict(raw, remaining_gate="forged")),
        ):
            with self.assertRaises(ValueError):
                w.load_he_common_aperture_projection("unused", w.RESULT_SHA, h, c, m)

    @unittest.skipUnless(RESULT, "exact reviewed aggregate")
    def test_actual_join_preserves_old_card(self):
        c = catalog()
        joined = copy.deepcopy(c)
        joined["queue_sha256"] = "1" * 64
        for r in joined["entries"]:
            r["queue_match"] = "not_in_queue"
        opts = dict(include_historical=True, frontier_evidence_index=True)
        old_opt = dict(he_table4_evidence="unused", **opts)
        old_marker = "<section>historical He Table4 marker</section>"
        with (
            patch(
                "tools.workbench.paper_he_table4_excitation_evidence."
                "load_he_table4_excitation_projection",
                return_value={},
            ),
            patch(
                "tools.workbench.paper_he_table4_excitation_evidence."
                "render_local_he_table4_excitation",
                return_value=old_marker,
            ),
            patch("benchmarks.he_common_aperture.run", side_effect=AssertionError),
        ):
            old = render_catalog(joined, **old_opt)
            both = render_catalog(
                joined, **old_opt, he_common_aperture_evidence=(RESULT, w.RESULT_SHA)
            )
        a = both.index(TOKEN)
        z = both.index("</section>", a) + len("</section>")
        self.assertEqual(both[:a] + both[z:], old)
        self.assertEqual(both.count('data-historical-gate="'), 240)
        self.assertEqual(both.count('data-frontier-unknown="1"'), 546)
        self.assertIn("本轮原版PDF字节未重新核验", both)
        self.assertIn("拒绝外推", both)
        self.assertIn("未来样本", both)
        self.assertNotIn(RESULT, both)
        self.assertEqual(
            re.findall(r"<article .*?</article>", old, re.S)[9],
            re.findall(r"<article .*?</article>", both[:a] + both[z:], re.S)[9],
        )
