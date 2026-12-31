import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_yu_hao_calibration_display_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_YU_HAO_DISPLAY_SOURCE")
RESULT = os.getenv("OEAL_YU_HAO_DISPLAY_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
TOKEN = '<section class="local-paper-evidence" data-local-evidence="yu-hao-calibration-display">'


class YuHaoDisplayPanel(unittest.TestCase):
    def test_default_invalid(self):
        c = catalog()
        with patch.object(
            w, "load_yu_hao_calibration_display_projection", side_effect=AssertionError
        ):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", "b", "c"), ("a", w.RESULT_SHA, "")):
            with self.assertRaises(ValueError):
                render_catalog(c, yu_hao_calibration_display_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["remaining_gate"] = "fabricated"
        with self.assertRaises(ValueError):
            render_catalog(forged, yu_hao_calibration_display_evidence=("a", w.RESULT_SHA, "b"))
        row = catalog(doi=w.DOI)["entries"][0]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == w.DOI][0]
        with self.assertRaises(ValueError):
            w.load_yu_hao_calibration_display_projection(
                "unused", w.RESULT_SHA, "unused", dict(row, remaining_gate="forged"), raw
            )

    @unittest.skipUnless(SOURCE and RESULT, "exact reviewed aggregate and private source")
    def test_actual_scope_and_join(self):
        c = catalog()
        c["queue_sha256"] = "1" * 64
        for r in c["entries"]:
            r["queue_match"] = "not_in_queue"
        opt = dict(
            yu_hao_calibration_display_evidence=(RESULT, w.RESULT_SHA, SOURCE),
            include_historical=True,
        )
        with (
            patch("benchmarks.yu_hao_calibration_display.run", side_effect=AssertionError),
            patch("benchmarks.yu_hao_calibration_display.decode", side_effect=AssertionError),
        ):
            page = render_catalog(c, frontier_evidence_index=True, **opt)
            noindex = render_catalog(c, **opt)
        self.assertEqual(re.sub(INDEX, "", page), noindex)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">.*?</tr>', page, re.S)[
            0
        ]
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(
                f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">', row
            )
        self.assertIn("不能据此认定真实原始超标", page)
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        # Existing archived old result absent, sentinel tests unchanged original route.
        with (
            patch(
                "tools.workbench.paper_yu_hao_rv_evidence.load_yu_hao_rv_projection",
                return_value={},
            ),
            patch(
                "tools.workbench.paper_yu_hao_rv_evidence.render_local_yu_hao_rv",
                return_value="<section>old marker</section>",
            ),
        ):
            old = render_catalog(c, yu_hao_rv_evidence=("a", "b"), include_historical=True)
            both = render_catalog(c, yu_hao_rv_evidence=("a", "b"), **opt)
        a = both.index(TOKEN)
        z = both.index("</section>", a) + len("</section>")
        self.assertEqual(both[:a] + both[z:], old)
