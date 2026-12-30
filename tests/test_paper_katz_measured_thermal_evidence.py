import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_katz_measured_thermal_evidence as k

R = Path(__file__).resolve().parents[1]
INVENTORY = json.loads((R / "docs/classic-paper-roster.json").read_text())
ROW = next(row for row in INVENTORY["rows"] if row["id"] == "8.3")


class KatzMeasuredThermalPanelTests(unittest.TestCase):
    def test_wrong_historical_identity(self):
        for key, value in (
            ("id", "8.4"),
            ("title", "Other"),
            ("source_pointer", "about:blank"),
            ("source_artifact_sha256", "0" * 64),
        ):
            row = copy.deepcopy(ROW)
            row[key] = value
            with self.assertRaises(ValueError):
                k.load_katz_measured_thermal_projection("/missing", k.RESULT_SHA, row)

    def test_wrong_hash_and_result_bytes(self):
        with self.assertRaises(ValueError):
            k.load_katz_measured_thermal_projection("/missing", "0" * 64, ROW)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "false.json"
            p.write_text("{}")
            with self.assertRaises(ValueError):
                k.load_katz_measured_thermal_projection(p, k.RESULT_SHA, ROW)

    @unittest.skipUnless(os.getenv("OEAL_KATZ_THERMAL_RESULT"), "local reviewed aggregate absent")
    def test_render_actual_aggregate(self):
        p = k.load_katz_measured_thermal_projection(
            os.environ["OEAL_KATZ_THERMAL_RESULT"], k.RESULT_SHA, ROW
        )
        html = k.render_local_katz_measured_thermal(p)
        for expected in (
            "459400",
            "67320",
            "33589",
            "25684",
            "4458",
            "210.955",
            "255.748",
            "114.683",
            "48.021",
            "22.000",
            "24.981",
            "未重新读取",
            "未通过",
        ):
            self.assertIn(expected, html)
        self.assertNotIn(os.environ["OEAL_KATZ_THERMAL_RESULT"], html)
        self.assertFalse(p["local_author_checked"])

    @unittest.skipUnless(
        os.getenv("OEAL_KATZ_THERMAL_RESULT") and os.getenv("OEAL_KATZ_AUTHOR_REPO"),
        "local source absent",
    )
    def test_local_author_verified(self):
        p = k.load_katz_measured_thermal_projection(
            os.environ["OEAL_KATZ_THERMAL_RESULT"],
            k.RESULT_SHA,
            ROW,
            os.environ["OEAL_KATZ_AUTHOR_REPO"],
        )
        html = k.render_local_katz_measured_thermal(p)
        self.assertTrue(p["local_author_checked"])
        self.assertIn("已核对本地作者", html)
        self.assertNotIn(os.environ["OEAL_KATZ_AUTHOR_REPO"], html)
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            k.load_katz_measured_thermal_projection(
                os.environ["OEAL_KATZ_THERMAL_RESULT"], k.RESULT_SHA, ROW, d
            )
