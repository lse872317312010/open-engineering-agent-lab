"""Table7/Fig15 private source evidence preserves historic workbench scopes."""

import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import FIXTURES
from oeal.paper_experiments import catalog, load_manifest
from oeal.paper_queue import build_queue, load_batches
from tools.workbench import paper_experiments as w
from tools.workbench import paper_tulupov_table7_firmware_evidence as v

SOURCE = os.getenv("OEAL_TULUPOV_TABLE7_SOURCE")
RESULT = os.getenv("OEAL_TULUPOV_TABLE7_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
TOKEN = '<section class="local-paper-evidence" data-local-evidence="tulupov-table7-firmware">'
ROOT = Path(__file__).resolve().parents[1]


class TulupovTable7FirmwarePanel(unittest.TestCase):
    def test_default_and_invalid(self):
        doc = catalog()
        with patch.object(v, "load_tulupov_table7_firmware_projection", side_effect=AssertionError):
            result = w.render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", result), w.render_catalog(doc, include_historical=True))
        self.assertEqual(result.count('data-frontier-unknown="1"'), 546)
        for opt in (("a",), ("a", "b", "c"), ("a", v.RESULT_SHA, "")):
            with self.assertRaises(ValueError):
                w.render_catalog(doc, tulupov_table7_firmware_evidence=opt)
        row = next(x for x in doc["entries"] if x["doi"] == v.DOI)
        raw = next(x for x in load_manifest()["entries"] if x["doi"] == v.DOI)
        forged = dict(row, remaining_gate="fabricated")
        with self.assertRaisesRegex(ValueError, "canonical"):
            v.load_tulupov_table7_firmware_projection(
                "missing", v.RESULT_SHA, "missing", forged, raw
            )
        with self.assertRaises(ValueError):
            w.render_catalog(
                catalog(doi="10.3390/en17112649"),
                tulupov_table7_firmware_evidence=("a", v.RESULT_SHA, "b"),
            )

    @unittest.skipUnless(SOURCE and RESULT, "exact source and frozen result")
    def test_actual_joined_prior_append(self):
        doc = catalog(queue=build_queue(load_batches([*FIXTURES, *w.frontier_fixture_paths(ROOT)])))
        old_source = "prior-panel-witness"
        with (
            patch("benchmarks.tulupov_table7_firmware.report", side_effect=AssertionError),
            patch("benchmarks.tulupov_table7_firmware.table7", side_effect=AssertionError),
            patch("benchmarks.tulupov_table7_firmware.firmware", side_effect=AssertionError),
            patch(
                "tools.workbench.paper_tulupov_cross_machine_evidence."
                "load_tulupov_cross_machine_projection",
                return_value={},
            ),
            patch(
                "tools.workbench.paper_tulupov_cross_machine_evidence."
                "render_local_tulupov_cross_machine",
                return_value=old_source,
            ),
        ):
            old = dict(
                tulupov_cross_machine_evidence=("prior", "sha", "source"), include_historical=True
            )
            before = w.render_catalog(doc, **old)
            opts = dict(
                tulupov_table7_firmware_evidence=(RESULT, v.RESULT_SHA, SOURCE),
                include_historical=True,
            )
            after = w.render_catalog(
                doc,
                **old,
                tulupov_table7_firmware_evidence=opts["tulupov_table7_firmware_evidence"],
            )
            page = w.render_catalog(doc, frontier_evidence_index=True, **opts)
        a = after.index(TOKEN)
        z = after.index("</section>", a) + len("</section>")
        self.assertEqual(after[:a] + after[z:], before)
        self.assertIn(old_source + TOKEN, after)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertIn("34/35", page)
        self.assertIn("6/6", page)
        self.assertIn("0.000001963590", page)
        self.assertNotIn(SOURCE, page)
        self.assertNotIn(RESULT, page)
