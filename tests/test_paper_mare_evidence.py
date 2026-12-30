"""Private aggregate frequency panel: exact source, benchmark and result; no fake curves."""

import copy
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_mare_evidence as p


def row():
    return {
        "doi": p.DOI,
        "input_policy": "operator_local",
        "entrypoint": {"path": p.ENTRY, "sha256": p.ENTRY_SHA},
    }


class ContractTests(unittest.TestCase):
    def test_missing_trusted_result_and_bad_catalog_fail_before_read(self):
        with self.assertRaisesRegex(ValueError, "trusted Maré result"):
            p.load_mare_projection("/missing", "bad", "/missing", row())
        for key, value in (
            ("doi", "10.3390/en13061458"),
            ("input_policy", "bundled"),
            ("entrypoint", None),
        ):
            bad = row()
            bad[key] = value
            with self.assertRaisesRegex(ValueError, "catalog does not bind"):
                p.load_mare_projection("/missing", "0" * 64, "/missing", bad)
        for key, value in (("sha256", "0" * 64), ("path", "benchmarks/other.py")):
            bad = row()
            bad["entrypoint"][key] = value
            with self.assertRaisesRegex(ValueError, "catalog does not bind"):
                p.load_mare_projection("/missing", "0" * 64, "/missing", bad)

    def test_benchmark_path_must_be_the_reviewed_module(self):
        with patch.object(p.m, "__file__", "/missing"):
            with self.assertRaisesRegex(ValueError, "benchmark bytes differ"):
                p.load_mare_projection("/missing", "0" * 64, "/missing", row())


@unittest.skipUnless(os.getenv("OEAL_MARE_PANEL_RESULT"), "actual private source/result required")
class ActualPanelTests(unittest.TestCase):
    def setUp(self):
        self.result = Path(os.environ["OEAL_MARE_PANEL_RESULT"])
        self.sha = os.environ["OEAL_MARE_PANEL_SHA256"]
        self.pdf = Path(os.environ["OEAL_MARE_PANEL_PDF"])

    def test_actual_four_cases_seven_lag_rows_and_deterministic_panel(self):
        a = p.load_mare_projection(self.result, self.sha, self.pdf, row())
        b = p.load_mare_projection(self.result, self.sha, self.pdf, row())
        html = p.render_local_mare(a)
        self.assertEqual(html, p.render_local_mare(b))
        self.assertEqual(len(a["cases"]), 4)
        self.assertEqual(len(a["sample_lag"]["rows"]), 7)
        for text in (
            "闭环 −45°",
            "闭环 −3.0103 dB",
            "开环 0 dB",
            "0.093733",
            "0.160345",
            "0.112412",
            "-1.100879",
            "34.061956",
            "17.02",
            "68.08",
            "不是 Hz",
            "没有原作者虚拟样机",
            "未记录实际频率扫频曲线",
        ):
            self.assertIn(text, html)
        for forbidden in (
            "<script",
            "<svg",
            "<canvas",
            "<iframe",
            "<img",
            str(self.result),
            str(self.pdf),
            str(self.result.parent),
        ):
            self.assertNotIn(forbidden, html)
        self.assertIn(self.sha, html)
        self.assertIn(p.m.PDF_SHA, html)
        self.assertEqual(html.count("<tbody>"), 2)

    def test_actual_wrong_receipt_source_alias_and_rehashed_result(self):
        with self.assertRaisesRegex(ValueError, "result identity"):
            p.load_mare_projection(self.result, "0" * 64, self.pdf, row())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            alias = root / "alias.json"
            alias.symlink_to(self.result)
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_mare_projection(alias, self.sha, self.pdf, row())
            wrong = root / "source.pdf"
            data = bytearray(self.pdf.read_bytes())
            data[-20] ^= 1
            wrong.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "source hash differs"):
                p.load_mare_projection(self.result, self.sha, wrong, row())
            original = json.loads(self.result.read_bytes())
            for mode in ("hz", "lag", "duplicate", "nonfinite", "gate"):
                bad = copy.deepcopy(original)
                if mode == "hz":
                    bad["crossings"]["ip_1p3_chart_ratio"]["physical_frequency_hz"] = 1000
                elif mode == "lag":
                    bad["sample_lag"]["rows"][2]["printed_eq10_within_10deg"] = True
                elif mode == "gate":
                    bad["native_closed_loop"] = True
                elif mode == "nonfinite":
                    bad["crossings"]["ip_1p3_chart_ratio"]["tracking_phase_45_omega_bar"] = float(
                        "nan"
                    )
                raw = (json.dumps(bad, sort_keys=True, indent=2) + "\n").encode()
                if mode == "duplicate":
                    raw = raw.replace(b'"doi":', b'"doi": "wrong",\n  "doi":', 1)
                path = root / (mode + ".json")
                path.write_bytes(raw)
                sha = hashlib.sha256(raw).hexdigest()
                with self.assertRaisesRegex(ValueError, "exact source analytic"):
                    p.load_mare_projection(path, sha, self.pdf, row())
