import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import liu_mdz_moving_epoch as b
from tools.workbench.paper_liu_mdz_moving_epoch_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_liu_mdz_moving_epoch_projection,
    render_local_liu_mdz_moving_epoch,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        source_status="exact_source_pdf_and_data_required",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=ENTRY_SHA, module="benchmarks.frontier_liu_mdz"),
    )


class LiuMovingPanelUnit(unittest.TestCase):
    def test_identity(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "reviewed Liu moving-epoch result"):
            load_liu_mdz_moving_epoch_projection("missing", "0" * 64, "missing", row())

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
                load_liu_mdz_moving_epoch_projection("missing", RESULT_SHA, "missing", r)
        for key, value in (("sha256", "0" * 64), ("path", "wrong"), ("module", "wrong")):
            r = row()
            r["entrypoint"][key] = value
            with self.assertRaisesRegex(ValueError, "canonical entrypoint"):
                load_liu_mdz_moving_epoch_projection("missing", RESULT_SHA, "missing", r)
        with patch.dict(b.CORE, {"src/oeal/transforms.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "core identity"):
                load_liu_mdz_moving_epoch_projection("missing", RESULT_SHA, "missing", row())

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
    os.getenv("OEAL_LIU_MOVING_RESULT") and os.getenv("OEAL_LIU_MOVING_PDF"),
    "reviewed operator-local PDF/result required",
)
class LiuMovingPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_LIU_MOVING_RESULT"]).resolve()
        cls.pdf = Path(os.environ["OEAL_LIU_MOVING_PDF"]).resolve()

    def load(self):
        return load_liu_mdz_moving_epoch_projection(self.result, RESULT_SHA, self.pdf, row())

    def test_render(self):
        out = render_local_liu_mdz_moving_epoch(self.load())
        self.assertEqual(out, render_local_liu_mdz_moving_epoch(self.load()))
        for term in (
            "12000",
            "168000",
            "19308",
            "2346",
            "672000",
            "孔径间隔",
            "不等于实际采样孔径",
            "不是原作者算法",
            "oracle 不可部署",
            ".02556 pu",
            ".14355/.07304 A",
            ".06775/.34557 A",
            "48 V/1000 rpm",
            ".25772 A",
            "原作者 Table4/5",
            "不同统计端口",
            "原始硬件",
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
        parser.feed('<article id="liu-moving">' + out + "</article>")
        self.assertEqual(parser.panels, ["liu-moving"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        r = json.loads(self.result.read_bytes())
        r["independent_hardware"] = True
        raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate identity"):
                load_liu_mdz_moving_epoch_projection(p, RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Liu moving-epoch result"):
                load_liu_mdz_moving_epoch_projection(p, b.sha(raw), self.pdf, row())
            link = Path(tmp) / "linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_liu_mdz_moving_epoch_projection(link, RESULT_SHA, self.pdf, row())

    def test_wrong_linked_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "PDF path/size"):
                load_liu_mdz_moving_epoch_projection(self.result, RESULT_SHA, p, row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(b.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "PDF identity"):
                load_liu_mdz_moving_epoch_projection(self.result, RESULT_SHA, p, row())
            link = Path(tmp) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "PDF path/size"):
                load_liu_mdz_moving_epoch_projection(self.result, RESULT_SHA, link, row())
