"""Private recorded Hinkkanen design panels: ledger, confirms, clock and timing negatives."""

import importlib.util
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_hinkkanen_evidence as p


def row():
    return dict(
        doi=p.DOI, input_policy="bundled", entrypoint=dict(path=p.ENTRY, sha256=p.ENTRY_SHA)
    )


class ContractTests(unittest.TestCase):
    def test_wrong_digest_design_and_catalog_before_read(self):
        with self.assertRaisesRegex(ValueError, "trusted lowercase"):
            p.load_hinkkanen_projection("/missing", "bad", "design4", row())
        with self.assertRaisesRegex(ValueError, "unknown Hinkkanen"):
            p.load_hinkkanen_projection("/missing", "0" * 64, "design3", row())
        for key, value in (
            ("doi", "10.3390/en13061458"),
            ("input_policy", "operator_local"),
            ("entrypoint", None),
        ):
            bad = row()
            bad[key] = value
            with self.assertRaisesRegex(ValueError, "catalog does not bind"):
                p.load_hinkkanen_projection("/missing", "0" * 64, "design4", bad)
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "catalog does not bind"):
            p.load_hinkkanen_projection("/missing", "0" * 64, "design4", bad)

    @unittest.skipIf(importlib.util.find_spec("scipy"), "minimal dependency environment only")
    def test_explicit_existing_review_dependency(self):
        with self.assertRaisesRegex(ValueError, "review dependencies required"):
            p.load_hinkkanen_projection("/missing", "0" * 64, "design4", row())


@unittest.skipUnless(
    os.getenv("OEAL_HINKKANEN_PANEL_D4_ROOT"), "actual two local archives required"
)
@unittest.skipUnless(importlib.util.find_spec("scipy"), "existing review requires SciPy")
class ActualTests(unittest.TestCase):
    def setUp(self):
        self.d4 = Path(os.environ["OEAL_HINKKANEN_PANEL_D4_ROOT"])
        self.d2 = Path(os.environ["OEAL_HINKKANEN_PANEL_D2_ROOT"])
        self.sha4 = os.environ["OEAL_HINKKANEN_PANEL_D4_SHA256"]
        self.sha2 = os.environ["OEAL_HINKKANEN_PANEL_D2_SHA256"]

    def test_actual_two_designs_no_native_rerun_repeat_and_derived_geometry(self):
        from benchmarks import reproduce_hinkkanen as bench

        with (
            patch.object(bench, "run", side_effect=AssertionError("no new run")),
            patch.object(
                bench, "simulate", side_effect=AssertionError("no new native integration")
            ),
        ):
            a = p.load_hinkkanen_projection(self.d4, self.sha4, "design4", row())
            b = p.load_hinkkanen_projection(self.d2, self.sha2, "design2", row())
            d4, d2 = p.render_local_hinkkanen(a), p.render_local_hinkkanen(b)
            self.assertEqual(
                d4,
                p.render_local_hinkkanen(
                    p.load_hinkkanen_projection(self.d4, self.sha4, "design4", row())
                ),
            )
        self.assertEqual(a["summary"]["native_interval_count"], 1280)
        self.assertEqual(b["summary"]["native_interval_count"], 640)
        self.assertEqual(a["summary"]["failed_checks"], [])
        self.assertEqual(b["summary"]["failed_checks"], ["appendix_b"])
        self.assertEqual(len(a["traces"]["half"]), 321)
        self.assertEqual(len(a["traces"]["double"]), 321)
        self.assertEqual(len(a["timing_negatives"]["no_delay"]), 45)
        self.assertEqual(len(a["timing_negatives"]["old_angle"]), 45)
        self.assertEqual(a["traces"]["nominal"][-1]["time_s"], 0.16)
        self.assertAlmostEqual(a["timing_negatives"]["old_angle"][-1]["time_s"], 0.022)
        self.assertEqual(d4.count("<svg"), 4)
        self.assertEqual(d2.count("<svg"), 2)
        points = re.findall(r'<polyline points="([^"]+)"', d4)
        self.assertEqual([len(x.split()) for x in points], [321] * 10 + [45] * 8)
        for text in (
            "7.569187",
            "1.693817",
            "45 行",
            "Lq ×0.5",
            "Lq ×2",
            "0.160 s",
            "确认账本",
            "100 Hz 为设计带宽",
        ):
            self.assertIn(text, d4)
        self.assertIn("1.258216987", d2)
        self.assertIn("保留失败", d2)
        self.assertNotIn("负例 · 45 行", d2)
        for html, digest in ((d4, self.sha4), (d2, self.sha2)):
            self.assertIn(digest, html)
            self.assertIn("无真实母线限幅", html)
            for bad in (
                "<script",
                "<iframe",
                "<foreignObject",
                "href=",
                str(self.d4),
                str(self.d2),
                "source.pdf",
            ):
                self.assertNotIn(bad, html)

    def test_ledger_wrong_design_alias_confirmation_and_trace_tamper(self):
        with self.assertRaisesRegex(ValueError, "ledger identity"):
            p.load_hinkkanen_projection(self.d4, self.sha2, "design4", row())
        with self.assertRaises(ValueError):
            p.load_hinkkanen_projection(self.d4, self.sha4, "design2", row())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            alias = root / "link"
            alias.symlink_to(self.d4, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_hinkkanen_projection(alias, self.sha4, "design4", row())
            copy = root / "copy"
            shutil.copytree(self.d4, copy)
            m = copy / "d4/confirmation/confirmation.json"
            original = m.read_bytes()
            v = json.loads(original)
            v["model_confirmation"] = "full_scientific_acceptance"
            m.write_text(json.dumps(v))
            with self.assertRaises(ValueError):
                p.load_hinkkanen_projection(copy, self.sha4, "design4", row())
            m.write_bytes(original)
            trace = copy / "d4/streams/old_angle.csv"
            data = trace.read_bytes()
            trace.write_bytes(data + b"\n")
            with self.assertRaisesRegex(ValueError, "altered raw CSV"):
                p.load_hinkkanen_projection(copy, self.sha4, "design4", row())
