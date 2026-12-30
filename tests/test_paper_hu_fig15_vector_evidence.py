"""Exact canonical/source/archive/result binding for private Hu aggregate."""

import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench import paper_hu_fig15_vector_evidence as e


class HuFig15Panel(unittest.TestCase):
    def test_bad_hash_and_row(self):
        with self.assertRaisesRegex(ValueError, "reviewed Hu Fig15"):
            e.load_hu_fig15_vector_projection("/missing", "0" * 64, "/missing", "/missing", {})
        with self.assertRaisesRegex(ValueError, "canonical Hu"):
            e.load_hu_fig15_vector_projection("/missing", e.RESULT_SHA, "/missing", "/missing", {})

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_HU_FIG15_PDF", "OEAL_HU_FIG15_ARCHIVE", "OEAL_HU_FIG15_RESULT")
        ),
        "private source/archive/result",
    )
    def test_actual(self):
        pdf = Path(os.environ["OEAL_HU_FIG15_PDF"]).resolve()
        root = Path(os.environ["OEAL_HU_FIG15_ARCHIVE"]).resolve()
        result = Path(os.environ["OEAL_HU_FIG15_RESULT"]).resolve()
        row = next(x for x in load_manifest()["entries"] if x["doi"] == e.DOI)
        args = [result, e.RESULT_SHA, pdf, root, row]
        r = e.load_hu_fig15_vector_projection(*args)
        h = e.render_local_hu_fig15_vector(r)
        for token in (
            "42个可读",
            "6/42",
            "19/42",
            "23个宽区间",
            "3/8",
            "8/8",
            "未重跑物理模型",
            "未恢复整个原始账本",
        ):
            self.assertIn(token, h)
        for token in (
            "<script",
            "<img",
            "<svg",
            "base64",
            str(root),
            str(pdf),
            str(result),
            "selected_frequency_comparisons",
        ):
            self.assertNotIn(token, h)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad"
            for index, src in ((0, result), (2, pdf)):
                raw = bytearray(src.read_bytes())
                raw[100] ^= 1
                p.write_bytes(raw)
                copied = args.copy()
                copied[index] = p
                with self.assertRaisesRegex(ValueError, "digest"):
                    e.load_hu_fig15_vector_projection(*copied)
                p.unlink()
            bad = args.copy()
            bad[3] = Path(tmp)
            with self.assertRaisesRegex(ValueError, "exact unlinked"):
                e.load_hu_fig15_vector_projection(*bad)
