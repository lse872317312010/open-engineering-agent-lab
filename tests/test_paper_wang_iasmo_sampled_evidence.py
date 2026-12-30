"""Standalone private numerical panel exact source, result and negative cases."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import wang_iasmo_sampled as b
from tools.workbench.paper_wang_iasmo_sampled_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_wang_iasmo_sampled_projection,
    render_local_wang_iasmo_sampled,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        source_status="exact_source_pdf_required",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=ENTRY_SHA, module="benchmarks.frontier_wang_fps"),
    )


class WangIASMOPanelUnit(unittest.TestCase):
    def test_identity(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "reviewed Wang IASMO result"):
            load_wang_iasmo_sampled_projection("missing", "0" * 64, "missing", row())

    def test_wrong_catalog_and_core(self):
        for key, value in (
            ("doi", "wrong"),
            ("input_policy", "bundled"),
            ("source_status", "wrong"),
            ("intake_cohort", "fixed"),
        ):
            r = row()
            r[key] = value
            with self.assertRaisesRegex(ValueError, "catalog identity"):
                load_wang_iasmo_sampled_projection("missing", RESULT_SHA, "missing", r)
        for key, value in (("sha256", "0" * 64), ("path", "wrong"), ("module", "wrong")):
            r = row()
            r["entrypoint"][key] = value
            with self.assertRaisesRegex(ValueError, "canonical entrypoint"):
                load_wang_iasmo_sampled_projection("missing", RESULT_SHA, "missing", r)
        with patch.dict(b.CORE, {"src/oeal/transforms.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "core identity"):
                load_wang_iasmo_sampled_projection("missing", RESULT_SHA, "missing", row())

    def test_publication_parent_race(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            sub = d / "sub"
            sub.mkdir()
            old = d / "old"

            def change(_):
                sub.rename(old)
                sub.mkdir()
                return {"x": 1}

            with patch.object(b, "run", side_effect=change):
                with self.assertRaisesRegex(ValueError, "parent changed"):
                    b.publish(d / "source", sub / "out.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(
    os.getenv("OEAL_WANG_IASMO_RESULT") and os.getenv("OEAL_WANG_IASMO_PDF"),
    "operator-local exact source and result required",
)
class WangIASMOPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_WANG_IASMO_RESULT"]).resolve()
        cls.pdf = Path(os.environ["OEAL_WANG_IASMO_PDF"]).resolve()

    def load(self):
        return load_wang_iasmo_sampled_projection(self.result, RESULT_SHA, self.pdf, row())

    def test_actual_render(self):
        out = render_local_wang_iasmo_sampled(self.load())
        self.assertEqual(out, render_local_wang_iasmo_sampled(self.load()))
        for term in (
            "7912",
            "126592",
            "6500",
            "86/26",
            "1.17204/1.09961",
            "3.52e−9",
            ".01533/.36794/.04626",
            ".28589 V",
            ".60362 V",
            "1.08958 rad",
            "3.13285 rad",
            "原作者 Table1",
            "非源 IF 启动",
            "不可部署",
            "科学验收",
        ):
            self.assertIn(term, out)
        for term in (
            str(self.pdf),
            str(self.result),
            "<img",
            "<svg",
            "base64",
            "<script",
            "file://",
        ):
            self.assertNotIn(term, out)
        parser = PanelParser()
        parser.feed('<article id="wang-iasmo">' + out + "</article>")
        self.assertEqual(parser.panels, ["wang-iasmo"])
        self.assertFalse(parser.active)

    def test_wrong_and_linked_result(self):
        before = b.sha(self.result.read_bytes())
        r = json.loads(self.result.read_bytes())
        r["independent_hardware"] = True
        raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate identity"):
                load_wang_iasmo_sampled_projection(p, RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Wang IASMO result"):
                load_wang_iasmo_sampled_projection(p, b.sha(raw), self.pdf, row())
            link = Path(tmp) / "linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_wang_iasmo_sampled_projection(link, RESULT_SHA, self.pdf, row())
        self.assertEqual(b.sha(self.result.read_bytes()), before)

    def test_wrong_and_linked_source(self):
        before = b.sha(self.pdf.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "PDF identity"):
                load_wang_iasmo_sampled_projection(self.result, RESULT_SHA, p, row())
            body = bytearray(self.pdf.read_bytes())
            body[-10] ^= 1
            p.write_bytes(body)
            with self.assertRaisesRegex(ValueError, "PDF identity"):
                load_wang_iasmo_sampled_projection(self.result, RESULT_SHA, p, row())
            link = Path(tmp) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_wang_iasmo_sampled_projection(self.result, RESULT_SHA, link, row())
        self.assertEqual(b.sha(self.pdf.read_bytes()), before)
