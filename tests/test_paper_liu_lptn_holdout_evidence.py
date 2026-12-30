import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_liu_lptn_holdout_evidence import (
    DOI,
    RESULT_SHA,
    load_liu_lptn_holdout_projection,
    render_local_liu_lptn_holdout,
)


def row():
    return next(x for x in load_manifest()["entries"] if x["doi"] == DOI)


class Panel(unittest.TestCase):
    def test_wrong_pins(self):
        with self.assertRaises(ValueError):
            load_liu_lptn_holdout_projection(
                "missing", "0" * 64, "missing", "missing", row()
            )
        with self.assertRaises(ValueError):
            load_liu_lptn_holdout_projection(
                "missing", RESULT_SHA, "missing", "missing", {}
            )

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_LPTN_HOLDOUT_RESULT"), "operator-local source required"
    )
    def test_actual_and_tamper(self):
        src = os.environ["OEAL_LIU_LPTN_ROOT"]
        old = os.environ["OEAL_LIU_LPTN_PRIOR"]
        result = Path(os.environ["OEAL_LIU_LPTN_HOLDOUT_RESULT"])
        p = load_liu_lptn_holdout_projection(result, RESULT_SHA, src, old, row())
        html = render_local_liu_lptn_holdout(p)
        for s in (
            "81149",
            "1348",
            "25035",
            "留出6三节点均变差",
            "留出15均改善",
            "14.160",
            "未独立硬件验证",
        ):
            self.assertIn(s, html)
        for s in ("<img", "<script", "<svg", "/workspace/", "id_6.csv"):
            self.assertNotIn(s, html)
        self.assertEqual(html.count("<tr>"), 7)
        with tempfile.TemporaryDirectory() as tmp:
            q = Path(tmp) / "changed.json"
            q.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                load_liu_lptn_holdout_projection(q, RESULT_SHA, src, old, row())
            lnk = Path(tmp) / "linked.json"
            lnk.symlink_to(result.absolute())
            with self.assertRaises(ValueError):
                load_liu_lptn_holdout_projection(lnk, RESULT_SHA, src, old, row())
