"""Exact reviewed local whole-family evidence."""

import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_wohlleben_stair_family_evidence import (
    DOI,
    RESULT_SHA,
    load_wohlleben_stair_family_projection,
    render_local_wohlleben_stair_family,
)


def row():
    return next(x for x in load_manifest()["entries"] if x["doi"] == DOI)


class Panel(unittest.TestCase):
    def test_wrong_pin(self):
        with self.assertRaises(ValueError):
            load_wohlleben_stair_family_projection(
                "missing", "0" * 64, "missing", "missing", row()
            )
        with self.assertRaises(ValueError):
            load_wohlleben_stair_family_projection(
                "missing", RESULT_SHA, "missing", "missing", {}
            )

    @unittest.skipUnless(
        os.environ.get("OEAL_WOHLL_FAMILY_RESULT"), "actual local source required"
    )
    def test_actual_and_tamper(self):
        src = os.environ["OEAL_WOHLLEBEN_ROOT"]
        old = os.environ["OEAL_WOHLLEBEN_PRIOR"]
        result = Path(os.environ["OEAL_WOHLL_FAMILY_RESULT"])
        r = load_wohlleben_stair_family_projection(result, RESULT_SHA, src, old, row())
        h = render_local_wohlleben_stair_family(r)
        self.assertEqual(len(r["groups"]), 54)
        self.assertEqual(h.count("<tr>"), 55)
        for token in (
            "92994",
            "36990",
            "7428",
            "未独立硬件验证",
            "原始未解码",
            "Stair1",
        ):
            self.assertIn(token, h)
        for token in ("<img", "<script", "<polyline", "/workspace/", "output_honey-"):
            self.assertNotIn(token, h)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "mutated.json"
            p.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                load_wohlleben_stair_family_projection(p, RESULT_SHA, src, old, row())
            link = Path(d) / "linked.json"
            link.symlink_to(result.absolute())
            with self.assertRaises(ValueError):
                load_wohlleben_stair_family_projection(
                    link, RESULT_SHA, src, old, row()
                )
