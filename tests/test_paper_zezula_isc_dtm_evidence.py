"""Private Zezula DTM source-bound aggregate projection tests."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_zezula_isc_dtm as z
from tools.workbench.paper_zezula_isc_dtm_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_zezula_isc_dtm_projection,
    render_local_zezula_isc_dtm,
)


def catalog_row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=z.sha(Path(z.__file__).read_bytes())),
    )


class ZezulaDTMEvidenceUnitTests(unittest.TestCase):
    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_wrong_reviewed_result_before_files(self):
        with self.assertRaisesRegex(ValueError, "reviewed Zezula DTM result identity"):
            load_zezula_isc_dtm_projection("missing", "0" * 64, "missing", catalog_row())


@unittest.skipUnless(
    os.getenv("OEAL_ZEZULA_DTM_EVIDENCE_RESULT") and os.getenv("OEAL_ZEZULA_DTM_EVIDENCE_SOURCE"),
    "exact source and aggregate result required",
)
class ZezulaDTMEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_ZEZULA_DTM_EVIDENCE_RESULT"]).resolve()
        cls.source = Path(os.environ["OEAL_ZEZULA_DTM_EVIDENCE_SOURCE"]).resolve()

    def load(self):
        return load_zezula_isc_dtm_projection(
            self.result, REVIEWED_RESULT_SHA, self.source, catalog_row()
        )

    def test_actual_aggregate_only_private_panel(self):
        p = self.load()
        self.assertEqual(p["samples"], 250001)
        self.assertEqual(p["compiler"]["points"], 1000)
        page = render_local_zezula_isc_dtm(p)
        self.assertEqual(page, render_local_zezula_isc_dtm(self.load()))
        for snippet in (
            "3 个核对",
            "CC BY 4.0",
            "250001 样本",
            "16.572 s",
            "1400.050832",
            "0.048628",
            "0.055887",
            "0.531696",
            "1.021774",
            "0.204929",
            "0.002636",
            "0.068798",
            "0.302417",
            "5.64704e-10",
            "5.29981e-08",
            "未独立硬件验证",
            "未重新编译",
        ):
            self.assertIn(snippet, page)
        self.assertEqual(page.count("<tr>"), 23)
        self.assertEqual(page.count("<tr>"), page.count("</tr>"))
        self.assertNotIn("<polyline", page)
        self.assertNotIn("<img", page)
        self.assertNotIn(str(self.source), page)
        parser = PanelParser()
        parser.feed('<article id="zezula-dtm">' + page + "</article>")
        self.assertEqual(parser.panels, ["zezula-dtm"])
        self.assertFalse(parser.active)

    def test_wrong_code_and_resealed_result_reject(self):
        row = catalog_row()
        row["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_zezula_isc_dtm_projection(self.result, REVIEWED_RESULT_SHA, self.source, row)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.json"
            report = json.loads(self.result.read_bytes())
            report["independent_hardware_acceptance"] = True
            raw = (json.dumps(report, sort_keys=True, allow_nan=False) + "\n").encode()
            bad.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_zezula_isc_dtm_projection(bad, REVIEWED_RESULT_SHA, self.source, catalog_row())
            with self.assertRaisesRegex(ValueError, "reviewed Zezula DTM result identity"):
                load_zezula_isc_dtm_projection(bad, z.sha(raw), self.source, catalog_row())

    def test_wrong_or_linked_source_root(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                load_zezula_isc_dtm_projection(
                    self.result, REVIEWED_RESULT_SHA, root, catalog_row()
                )
            link = root / "linked"
            link.symlink_to(self.source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked or invalid Zezula DTM source root"):
                load_zezula_isc_dtm_projection(
                    self.result, REVIEWED_RESULT_SHA, link, catalog_row()
                )
