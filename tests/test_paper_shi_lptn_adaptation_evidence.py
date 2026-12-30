"""Strict private source panel tests use the reviewed file, not regenerated BLAS bytes."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_shi_lptn_adaptation_evidence as panel


def row():
    return dict(
        doi=panel.DOI, source_status="exact_source_pdf_required",
        input_policy="operator_local", intake_cohort="frontier_dec30", cohort_ref=None,
        entrypoint=dict(path=panel.ENTRY, module=panel.MODULE, sha256=panel.CODE_SHA),
    )


LOCAL = bool(os.getenv("OEAL_SHI_EVIDENCE_RESULT") and os.getenv("OEAL_SHI_PDF"))


class ShiPanelTests(unittest.TestCase):
    def test_wrong_identity_before_file_read(self):
        m = row()
        m["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            panel.load_shi_projection("missing", panel.RESULT_SHA, "missing", m)
        with self.assertRaises(ValueError):
            panel.load_shi_projection("missing", "0" * 64, "missing", row())

    def test_exact_source_size_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve() / "source.pdf"
            for n in (panel.PDF_SIZE - 1, panel.PDF_SIZE, panel.PDF_SIZE + 1):
                with self.subTest(size=n):
                    with p.open("wb") as f:
                        f.truncate(n)
                    with self.assertRaises(ValueError):
                        panel._source(p)

    @unittest.skipUnless(LOCAL, "reviewed local inputs absent")
    def test_exact_source_render_and_negatives(self):
        source = Path(os.environ["OEAL_SHI_PDF"]).absolute()
        result = Path(os.environ["OEAL_SHI_EVIDENCE_RESULT"]).absolute()
        v = panel.load_shi_projection(result, panel.RESULT_SHA, source, row())
        html = panel.render_local_shi(v)
        self.assertEqual(html, panel.render_local_shi(v))
        for s in ("107", "459", "1.6", "7.6", "2.3/11.9", "2,520", "8.678376",
                  "六个非方形", "铜损", "稳态容量不可辨识", "未报告优化成功",
                  "不宣称39节点", panel.RESULT_SHA):
            self.assertIn(s, html)
        for s in (str(source), str(result), "energies-19-01031.pdf",
                  "<script", "file://", "data:image", "sensitivity_cases"):
            self.assertNotIn(s, html)
        for key, bad in (("hardware_acceptance", True), ("source_raw_measurement_rows", 1),
                         ("source_full_SQP_rerun", True), ("source_network_nodes", 3)):
            r = copy.deepcopy(v["report"])
            r[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                panel._validate(r)
        for key, bad in (("literal_eq34_left_weight_rejected", False),
                         ("omitted_loss_feedback_chain_max_difference", 0)):
            r = copy.deepcopy(v["report"])
            r["sensitivity_cases"][5][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                panel._validate(r)
        r = copy.deepcopy(v["report"])
        r["representative_single_R_schedules"][1]["within_0p05_K_per_W"] = True
        with self.assertRaises(ValueError):
            panel._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed local inputs absent")
    def test_tamper_missing_and_links(self):
        source = Path(os.environ["OEAL_SHI_PDF"]).absolute()
        original = Path(os.environ["OEAL_SHI_EVIDENCE_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            p = root / "result.json"
            p.write_bytes(original.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_shi_projection(p, panel.RESULT_SHA, source, row())
            p.write_bytes(original.read_bytes())
            with self.assertRaises(ValueError):
                panel.load_shi_projection(p, panel.RESULT_SHA, root / "missing", row())
            shifted = root / "wrong.pdf"
            raw = source.read_bytes()
            shifted.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaises(ValueError):
                panel.load_shi_projection(p, panel.RESULT_SHA, shifted, row())
            for path, target in ((root / "linked.pdf", source), (root / "linked.json", p)):
                path.symlink_to(target)
            with self.assertRaises(ValueError):
                panel.load_shi_projection(p, panel.RESULT_SHA, root / "linked.pdf", row())
            with self.assertRaises(ValueError):
                panel.load_shi_projection(root / "linked.json", panel.RESULT_SHA, source, row())
