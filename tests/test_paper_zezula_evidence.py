"""Private aggregate projection of exact Zezula original author logs."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_zezula_fault as z
from tools.workbench.paper_zezula_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_zezula_projection,
    render_local_zezula,
)


def catalog_row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=z.sha(Path(z.__file__).read_bytes())),
    )


class ZezulaEvidenceUnitTests(unittest.TestCase):
    def test_duplicate_result_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_resealed_unknown_result_is_rejected_before_file_access(self):
        with self.assertRaisesRegex(ValueError, "reviewed Zezula result identity"):
            load_zezula_projection("no-such-file", "0" * 64, "no-such-root", catalog_row())


@unittest.skipUnless(
    os.getenv("OEAL_ZEZULA_EVIDENCE_RESULT") and os.getenv("OEAL_ZEZULA_EVIDENCE_SOURCE"),
    "actual Zezula result and local source bytes required",
)
class ZezulaEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_ZEZULA_EVIDENCE_RESULT"]).resolve()
        cls.source = Path(os.environ["OEAL_ZEZULA_EVIDENCE_SOURCE"]).resolve()

    def load(self):
        return load_zezula_projection(self.result, REVIEWED_RESULT_SHA, self.source, catalog_row())

    def test_actual_private_evidence(self):
        data = self.load()
        self.assertEqual(data["model"]["ticks"], 640)
        self.assertAlmostEqual(data["comparison"]["reduction_percent"]["Pin"], 22.28360624915502)
        self.assertAlmostEqual(data["comparison"]["reduction_percent"]["Pseg"], 18.288361123690034)
        page = render_local_zezula(data)
        self.assertEqual(page, render_local_zezula(self.load()))
        self.assertIn("22.284%", page)
        self.assertIn("18.288%", page)
        self.assertIn("50 ms", page)
        self.assertIn("100 µs", page)
        self.assertIn("0.699224 A", page)
        self.assertIn("0.068137/0.055736 A", page)
        self.assertIn("交换正弦/余弦（负对照）", page)
        self.assertIn("独立硬件门槛仍未通过", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn("<img", page)
        self.assertNotIn(str(self.source), page)
        parser = PanelParser()
        parser.feed('<article id="zezula">' + page + "</article>")
        self.assertEqual(parser.panels, ["zezula"])
        self.assertFalse(parser.active)

    def test_wrong_entrypoint_and_malformed_result(self):
        row = catalog_row()
        row["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_zezula_projection(self.result, REVIEWED_RESULT_SHA, self.source, row)
        with tempfile.TemporaryDirectory() as d:
            result = Path(d) / "result.json"
            changed = json.loads(self.result.read_bytes())
            changed["hardware_acceptance"] = True
            raw = (json.dumps(changed, sort_keys=True, allow_nan=False) + "\n").encode()
            result.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_zezula_projection(result, REVIEWED_RESULT_SHA, self.source, catalog_row())
            with self.assertRaisesRegex(ValueError, "reviewed Zezula result identity"):
                load_zezula_projection(result, z.sha(raw), self.source, catalog_row())

    def test_wrong_source_directory(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                load_zezula_projection(self.result, REVIEWED_RESULT_SHA, Path(d), catalog_row())
