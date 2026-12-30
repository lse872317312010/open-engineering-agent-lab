"""Exact checkpoint author-data aggregate-only private evidence panel tests."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_jakobeit_mrl as j
from tools.workbench.paper_jakobeit_mrl_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_jakobeit_mrl_projection,
    render_local_jakobeit_mrl,
)


def catalog_row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=j.sha(Path(j.__file__).read_bytes())),
    )


class JakobeitMRLEvidenceUnitTests(unittest.TestCase):
    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"actor":1,"actor":2}')

    def test_wrong_reviewed_result_before_files(self):
        with self.assertRaisesRegex(ValueError, "reviewed Jakobeit result identity"):
            load_jakobeit_mrl_projection("missing", "0" * 64, "missing", catalog_row())


@unittest.skipUnless(
    os.getenv("OEAL_JAKOBEIT_EVIDENCE_RESULT") and os.getenv("OEAL_JAKOBEIT_EVIDENCE_SOURCE"),
    "exact source and aggregate result required",
)
class JakobeitMRLEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_JAKOBEIT_EVIDENCE_RESULT"]).resolve()
        cls.source = Path(os.environ["OEAL_JAKOBEIT_EVIDENCE_SOURCE"]).resolve()

    def load(self):
        return load_jakobeit_mrl_projection(
            self.result, REVIEWED_RESULT_SHA, self.source, catalog_row()
        )

    def test_actual_aggregate_only_private_panel(self):
        p = self.load()
        self.assertEqual(p["context"]["actual_saved_values"], 400)
        self.assertEqual([v["violations"] for _, v in p["policy"]], [9, 32, 94, 191])
        self.assertNotIn("records", p)
        page = render_local_jakobeit_mrl(p)
        self.assertEqual(page, render_local_jakobeit_mrl(self.load()))
        for snippet in (
            "24 个核对",
            "GPL-3.0",
            "50000 次",
            "400 个",
            "1250 个",
            "1.7881393e-06",
            "0.51647447",
            "9/200",
            "32/200",
            "94/200",
            "191/200",
            "0.091793",
            "0.176839",
            "0.0817",
            "未独立硬件验证",
            "未重新编译",
        ):
            self.assertIn(snippet, page)
        self.assertEqual(page.count("<tr>"), 8)
        self.assertEqual(page.count("<tr>"), page.count("</tr>"))
        self.assertNotIn("<polyline", page)
        self.assertNotIn("<img", page)
        self.assertNotIn(str(self.source), page)
        parser = PanelParser()
        parser.feed('<article id="jakobeit">' + page + "</article>")
        self.assertEqual(parser.panels, ["jakobeit"])
        self.assertFalse(parser.active)

    def test_wrong_code_and_resealed_result_reject(self):
        row = catalog_row()
        row["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_jakobeit_mrl_projection(self.result, REVIEWED_RESULT_SHA, self.source, row)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.json"
            report = json.loads(self.result.read_bytes())
            report["independent_hardware_acceptance"] = True
            raw = (json.dumps(report, sort_keys=True, allow_nan=False) + "\n").encode()
            bad.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_jakobeit_mrl_projection(bad, REVIEWED_RESULT_SHA, self.source, catalog_row())
            with self.assertRaisesRegex(ValueError, "reviewed Jakobeit result identity"):
                load_jakobeit_mrl_projection(bad, j.sha(raw), self.source, catalog_row())

    def test_wrong_or_linked_source_root(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                load_jakobeit_mrl_projection(self.result, REVIEWED_RESULT_SHA, root, catalog_row())
            link = root / "linked"
            link.symlink_to(self.source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked or invalid Jakobeit source root"):
                load_jakobeit_mrl_projection(self.result, REVIEWED_RESULT_SHA, link, catalog_row())
