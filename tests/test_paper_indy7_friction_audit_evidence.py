"""Indy7 private reviewed aggregate, no platform-dependent regeneration assertions."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_indy7_friction_audit_evidence as panel


def row():
    return dict(doi=panel.DOI, input_policy="operator_local",
                source_status="exact_source_pdf_required",
                intake_cohort="frontier_dec30", cohort_ref=None,
                entrypoint=dict(path=panel.ENTRY, module=panel.MODULE, sha256=panel.CODE_SHA))


class Indy7PanelTests(unittest.TestCase):
    def test_wrong_identity_before_read(self):
        m = row()
        m["doi"] = "10.3390/s22249709"
        with self.assertRaises(ValueError):
            panel.load_indy7_projection("missing", panel.RESULT_SHA, "missing", m)
        with self.assertRaises(ValueError):
            panel.load_indy7_projection("missing", "0"*64, "missing", row())

    @unittest.skipUnless(os.getenv("OEAL_INDY7_EVIDENCE_RESULT")
                         and os.getenv("OEAL_INDY7_PDF"), "reviewed local inputs absent")
    def test_exact_source_and_render(self):
        path = Path(os.environ["OEAL_INDY7_EVIDENCE_RESULT"]).absolute()
        source = Path(os.environ["OEAL_INDY7_PDF"]).absolute()
        p = panel.load_indy7_projection(path, panel.RESULT_SHA, source, row())
        s = panel.render_local_indy7(p)
        self.assertEqual(s, panel.render_local_indy7(p))
        for word in ("1804.412", "34.130", "39.869", "78.37", "61.64", "5,400", "7.402",
                     "16804", "12930", "54个负耗散功率", "不推断作者意图", panel.RESULT_SHA,
                     "<svg"):
            self.assertIn(word, s)
        for word in (str(source), str(path), "<script", "file://", "data:image",
                     "sensors-22-09708.pdf", "0.0068", "0.1295"):
            self.assertNotIn(word, s)
        for key, value in (("hardware_acceptance", True), ("source_raw_measurement_rows", 1),
                           ("source_full_dynamics_rerun", True),
                           ("source_temperature_viscous_coefficients_complete", True)):
            r = copy.deepcopy(p["report"])
            r[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                panel._validate(r)
        r = copy.deepcopy(p["report"])
        r["source_table_a2_audit"]["methods"][1]["central_over20"] = 0
        with self.assertRaises(ValueError):
            panel._validate(r)
        r = copy.deepcopy(p["report"])
        r["conditional_bristle"]["literal_negative_power_cases"] = 0
        with self.assertRaises(ValueError):
            panel._validate(r)

    @unittest.skipUnless(os.getenv("OEAL_INDY7_EVIDENCE_RESULT")
                         and os.getenv("OEAL_INDY7_PDF"), "reviewed local inputs absent")
    def test_tamper_missing_and_link(self):
        source = Path(os.environ["OEAL_INDY7_PDF"]).absolute()
        original = Path(os.environ["OEAL_INDY7_EVIDENCE_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            path = root/"result.json"
            path.write_bytes(original.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                panel.load_indy7_projection(path, panel.RESULT_SHA, source, row())
            path.write_bytes(original.read_bytes())
            with self.assertRaises(ValueError):
                panel.load_indy7_projection(path, panel.RESULT_SHA, root/"missing.pdf", row())
            pdf = root/"source.pdf"
            pdf.write_bytes(source.read_bytes()[:-1]+b"x")
            with self.assertRaises(ValueError):
                panel.load_indy7_projection(path, panel.RESULT_SHA, pdf, row())
            link = root/"linked.pdf"
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                panel.load_indy7_projection(path, panel.RESULT_SHA, link, row())
            result_link = root/"linked.json"
            result_link.symlink_to(path)
            with self.assertRaises(ValueError):
                panel.load_indy7_projection(result_link, panel.RESULT_SHA, source, row())
