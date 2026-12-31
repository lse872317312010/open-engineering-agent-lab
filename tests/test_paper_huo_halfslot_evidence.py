import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_huo_halfslot_evidence as w
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_HUO_HALFSLOT_RESULT")
TOKEN = '<section class="local-paper-evidence" data-local-evidence="huo-halfslot">'


class HuoHalfslotPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_huo_halfslot_projection", side_effect=AssertionError):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", w.RESULT_SHA), ("a", "b", "c")):
            with self.assertRaises(ValueError):
                render_catalog(c, huo_halfslot_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["remaining_gate"] = "forged"
        with self.assertRaises(ValueError):
            render_catalog(
                forged, include_historical=True, huo_halfslot_evidence=("a", w.RESULT_SHA)
            )

    @unittest.skipUnless(RESULT, "exact reviewed aggregate")
    def test_actual_preserves_old_card(self):
        c = catalog()
        opts = dict(include_historical=True, frontier_evidence_index=True)
        old_marker = "<section>historical Huo Bode marker</section>"
        with (
            patch(
                "tools.workbench.paper_huo_source_sim_bode_evidence.load_huo_bode_projection",
                return_value={},
            ),
            patch(
                "tools.workbench.paper_huo_source_sim_bode_evidence.render_local_huo_bode",
                return_value=old_marker,
            ),
        ):
            old = render_catalog(c, huo_bode_evidence=("a", "b", "c"), **opts)
            both = render_catalog(
                c, huo_bode_evidence=("a", "b", "c"),
                huo_halfslot_evidence=(RESULT, w.RESULT_SHA), **opts,
            )
        a = both.index(TOKEN)
        z = both.index("</section>", a) + len("</section>")
        self.assertEqual(both[:a] + both[z:], old)
        self.assertEqual(both.count('data-historical-gate="'), 240)
        self.assertEqual(both.count('data-frontier-unknown="1"'), 546)
        for label in ("原版PDF本次未读取或核验", "不是实际范围", "合成理想超前", "-16.875"):
            self.assertIn(label, both)
        self.assertNotIn(RESULT, both)
        hist = next(r for r in inventory()[0] if r["doi"] == w.DOI)
        row = catalog(doi=w.DOI)["entries"][0]
        raw = next(r for r in load_manifest()["entries"] if r["doi"] == w.DOI)
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "tampered.json"
            q.write_bytes(Path(RESULT).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w.load_huo_halfslot_projection(q, w.RESULT_SHA, hist, row, raw)
            q.unlink()
            q.symlink_to(Path(RESULT).absolute())
            with self.assertRaises(ValueError):
                w.load_huo_halfslot_projection(q, w.RESULT_SHA, hist, row, raw)
        with self.assertRaises(ValueError):
            w.load_huo_halfslot_projection(RESULT, "0" * 64, hist, row, raw)
        for h, c, m in (
            (dict(hist, next_gate="forged"), row, raw),
            (hist, dict(row, remaining_gate="forged"), raw),
            (hist, row, dict(raw, remaining_gate="forged")),
        ):
            with self.assertRaises(ValueError):
                w.load_huo_halfslot_projection(RESULT, w.RESULT_SHA, h, c, m)
