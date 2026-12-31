"""Xiang Fig13 exact source aggregate at ordinary workbench entrypoint."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_xiang_dual_encoder_evidence as prior
from tools.workbench import paper_xiang_step_evidence as panel
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_XIANG_STEP_PANEL_PDF")
RESULT = os.getenv("OEAL_XIANG_STEP_PANEL_RESULT")
OLD = os.getenv("OEAL_XIANG_STEP_PANEL_OLD")
QUEUE = os.getenv("OEAL_XIANG_STEP_PANEL_QUEUE")
FRAGMENT = (r'<section class="local-paper-evidence" '
            r'data-local-evidence="xiang-fig13-step">.*?</section>')


def rows():
    return (catalog(doi=panel.DOI)["entries"][0],
            next(x for x in load_manifest()["entries"] if x["doi"] == panel.DOI))


class XiangStepPanel(unittest.TestCase):
    def test_reject_identity_and_partial(self):
        row, raw = rows()
        for a,b in ((dict(row, input_policy="bundled"), raw), (row, dict(raw, doi="other"))):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_xiang_step_projection("/missing", panel.RESULT_SHA, "/missing", a,b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_xiang_step_projection("/missing", "0"*64, "/missing", row, raw)
        doc = catalog()
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == panel.DOI)["gates"]["native"] = "pass"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, xiang_step_evidence=("a","b","c"))
        with self.assertRaises(ValueError):
            render_catalog(doc, xiang_step_evidence=("a",))
        other = next(r["doi"] for r in doc["entries"] if r["doi"] != panel.DOI)
        with self.assertRaisesRegex(ValueError, "canonical"):
            render_catalog(catalog(doi=other), xiang_step_evidence=("a","b","c"))

    @unittest.skipUnless(SOURCE and RESULT, "exact operator-local PDF and aggregate required")
    def test_actual_source_and_preserve_old(self):
        docs = [catalog()]
        if QUEUE:
            docs.append(json.loads(Path(QUEUE).read_text()))
        prior_opts = {"xiang_dual_evidence": (OLD, prior.RESULT_SHA, SOURCE)} if OLD else {}
        with (
            patch("benchmarks.xiang_dual_encoder_step.source_vectors",
                  side_effect=AssertionError("no vector parse")),
            patch("benchmarks.xiang_dual_encoder_step.run",
                  side_effect=AssertionError("no replay")),
        ):
            for doc in docs:
                before = render_catalog(doc, include_historical=True, **prior_opts)
                after = render_catalog(doc, include_historical=True,
                                       xiang_step_evidence=(RESULT,panel.RESULT_SHA,SOURCE),
                                       **prior_opts)
                self.assertEqual(re.sub(FRAGMENT, "", after), before)
                fragment = re.search(FRAGMENT, after).group(0)
                self.assertEqual(fragment.count('data-xiang-fig13-condition="1"'), 40)
                for token in ("33连续不稳定", "2仅极点", "5条件初段", "375000",
                              "6/24", "100µs", "首50ms", "独立3s", "0.591370", "0.720609",
                              "0.078127", "0.133820", "不是已知源积分步"):
                    self.assertIn(token, fragment)
                self.assertNotIn("<svg", fragment)
                self.assertNotIn(SOURCE, after)
                self.assertNotIn(RESULT, after)
                self.assertEqual(after.count('data-historical-gate="'), 240)
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "changed.json"
            bad.write_bytes(Path(RESULT).read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError, "aggregate differs"):
                panel.load_xiang_step_projection(bad,panel.RESULT_SHA,SOURCE,*rows())
            bad_pdf = Path(temp) / "changed.pdf"
            bad_pdf.write_bytes(b"%PDF-")
            with self.assertRaises(ValueError):
                panel.load_xiang_step_projection(RESULT,panel.RESULT_SHA,bad_pdf,*rows())
            linked = Path(temp) / "linked.pdf"
            linked.symlink_to(SOURCE)
            with self.assertRaises(ValueError):
                panel.load_xiang_step_projection(RESULT,panel.RESULT_SHA,linked,*rows())
