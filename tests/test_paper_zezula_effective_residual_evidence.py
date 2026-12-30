"""Exact local source and aggregate panel; no science rerun."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zezula_effective_residual_evidence as e
from tools.workbench.paper_experiments import render_catalog


def row():
    return next(q for q in load_manifest()["entries"] if q["doi"] == e.DOI)


class Contract(unittest.TestCase):
    def test_wrong_row_and_result_before_read(self):
        for r in (
            {},
            dict(row(), doi="10.1109/tie.2025.3591680"),
            catalog(doi=e.DOI)["entries"][0],
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                e.load_zezula_effective_residual_projection("/missing", e.RESULT_SHA, "/missing", r)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            e.load_zezula_effective_residual_projection("/missing", "0" * 64, "/missing", row())
        with self.assertRaises(ValueError):
            render_catalog(
                catalog(), zezula_effective_residual_evidence=("/missing", "0" * 64, "/missing")
            )


@unittest.skipUnless(
    os.getenv("OEAL_ZEZULA_EFFECTIVE_SOURCE") and os.getenv("OEAL_ZEZULA_EFFECTIVE_RESULT"),
    "exact local source required",
)
class Actual(unittest.TestCase):
    def test_exact_panel_and_negatives(self):
        root = Path(os.environ["OEAL_ZEZULA_EFFECTIVE_SOURCE"])
        result = Path(os.environ["OEAL_ZEZULA_EFFECTIVE_RESULT"])
        args = (result, e.RESULT_SHA, root, row())
        with (
            patch.object(e.m, "run", side_effect=AssertionError("no fit")),
            patch.object(e.z, "decode", side_effect=AssertionError("no decoder")),
        ):
            r = e.load_zezula_effective_residual_projection(*args)
            html = e.render_local_zezula_effective_residual(r)
            self.assertEqual(html, e.render_local_zezula_effective_residual(r))
            for token in (
                "0.354753",
                "0.361226",
                "3.855891",
                "劣于持久性",
                "实际Rsc",
                "未中心化",
                "不等于外部软件包密码学锁定",
                "差1",
            ):
                self.assertIn(token, html)
            for token in (str(root), str(result), "<script", "<img", "<svg", "base64"):
                self.assertNotIn(token, html)
            with tempfile.TemporaryDirectory() as tmp:
                d = Path(tmp)
                alias = d / "source"
                alias.symlink_to(root, target_is_directory=True)
                with self.assertRaises(ValueError):
                    e.load_zezula_effective_residual_projection(result, e.RESULT_SHA, alias, row())
                with self.assertRaises(ValueError):
                    e.load_zezula_effective_residual_projection(result, e.RESULT_SHA, d, row())
                bad = d / "bad.json"
                raw = bytearray(result.read_bytes())
                raw[100] ^= 1
                bad.write_bytes(raw)
                with self.assertRaises(ValueError):
                    e.load_zezula_effective_residual_projection(bad, e.RESULT_SHA, root, row())
