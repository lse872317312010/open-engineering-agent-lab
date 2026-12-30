"""No native run: exact archived P3 baseline view and negative identity checks."""

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.foc import FOCConfig
from oeal.ir import motor_from_spec
from tools.workbench import catalog
from tools.workbench import p3_native_view as p


class P3View(unittest.TestCase):
    def test_both_actual_cases(self):
        with patch("oeal.foc.simulate_foc", side_effect=AssertionError("no physical run")):
            views = {k: p.project_case(p.ARCHIVE, k, v["ledger"]) for k, v in p.CASES.items()}
        for case, view in views.items():
            pin = p.CASES[case]
            self.assertEqual(view["gate"]["passed"], pin["passed"])
            self.assertEqual(len(view["samples"]["rows"]), 401)
            self.assertEqual(len(view["signals"]), 23)
            self.assertEqual(sum(s["status"] == "recorded" for s in view["signals"]), 13)
            end = view["samples"]["row_meta"][-1]
            self.assertFalse(end["command_is_new"])
            self.assertEqual((end["plant_epoch"], end["applied_epoch"]), (400, 399))
            self.assertEqual(view["samples"]["rows"][-1][0], 0.02)
            self.assertEqual(view["provenance"]["ledger_sha256"], pin["ledger"])
            self.assertEqual(
                sum(v["identical"] for v in view["provenance"]["historical_blobs"].values()), 5
            )
            page = p.render_case(view)
            self.assertIn(f"p3-native-{case}.json", page)
            self.assertIn(f"{pin['ledger']}.csv", page)
            self.assertIn("p3-native-pass-2000.html", page)
            self.assertIn("p3-native-fail-50.html", page)
            self.assertNotIn("native/config.json", page)
            self.assertNotIn(str(p.ARCHIVE), page)
        passed = views["pass-2000"]["gate"]
        self.assertEqual(passed["metrics"]["settling_time_s"], 0.0019000000000000002)
        self.assertEqual(passed["current_compatibility_metrics"]["settling_time_s"], 0.0019)
        self.assertIsNone(views["fail-50"]["gate"]["metrics"]["settling_time_s"])

    def test_bad_case_hash_source_and_epoch(self):
        for case, digest in (("not-a-case", "0" * 64), ("pass-2000", p.CASES["fail-50"]["ledger"])):
            with self.assertRaisesRegex(ValueError, "case and ledger"):
                p.project_case("missing", case, digest)
        h = p.HISTORY["foc.py"]
        with patch.dict(p.HISTORY, {"foc.py": (h[0], h[1], "0" * 64)}):
            with self.assertRaisesRegex(ValueError, "byte identity"):
                p.project_case(p.ARCHIVE, "pass-2000", p.CASES["pass-2000"]["ledger"])
        pin = p.CASES["pass-2000"]
        obj = p.ledger(p.ARCHIVE, pin["ledger"], pin["bytes"])
        motor = motor_from_spec(obj["experiment"]["model"])
        c = FOCConfig(**obj["experiment"]["settings"])
        for ix, col, val in ((5, 0, 0.001), (0, 5, 1.0), (400, 5, 1.0), (3, 12, 2)):
            r = copy.deepcopy(obj["result"])
            r["samples"][ix][col] = val
            with self.assertRaises(ValueError):
                p.rows_and_gate(r, motor, c, True)

    def test_exact_pair_catalog_and_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            here, out = root / "here", root / "out"
            here.mkdir()
            (here / "sources.json").write_text("{}")
            with (
                patch.object(catalog, "HERE", here),
                patch.object(catalog, "OUT", out),
                patch.object(catalog, "inputs", return_value=iter(())),
            ):
                catalog.build()
            entries = json.loads((here / "catalog.json").read_text())
            self.assertEqual([r["key"] for r in entries], ["current-loop", "host-pulses"])
            self.assertEqual(entries[0]["html"], "p3-native-pass-2000.html")
            self.assertEqual(entries[1]["html"], "")
            folder = out / "current-loop"
            for rel in ("p3-native-pass-2000.html", "p3-native-fail-50.html"):
                self.assertIn(rel, entries[0]["files"])
                self.assertTrue((folder / rel).is_file())
            self.assertEqual(len(entries[0]["series"]), 2)
            p.render_pair(p.ARCHIVE, folder)
            conflict = folder / "p3-native-pass-2000.html"
            conflict.write_text("do not overwrite")
            with self.assertRaisesRegex(ValueError, "conflicting"):
                p.render_pair(p.ARCHIVE, folder)
            self.assertEqual(conflict.read_text(), "do not overwrite")

    def test_counterpart_tamper_before_any_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            local = root / "archive"
            shutil.copytree(p.ARCHIVE, local)
            corrupt = local / f"p3/ledger/{p.CASES['fail-50']['ledger']}.json"
            self.assertFalse(corrupt.is_symlink())
            corrupt.write_bytes(corrupt.read_bytes() + b"\n")
            out = root / "not-created"
            with self.assertRaisesRegex(ValueError, "byte identity"):
                p.main(
                    [
                        "--evidence-root",
                        str(local),
                        "--case",
                        "pass-2000",
                        "--ledger",
                        p.CASES["pass-2000"]["ledger"],
                        "--output",
                        str(out),
                    ]
                )
            self.assertFalse(out.exists())
