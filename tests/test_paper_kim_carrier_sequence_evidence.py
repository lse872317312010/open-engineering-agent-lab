import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_kim_carrier_sequence_evidence import (
    CORE,
    DOI,
    PRIOR,
    RESULT,
    load_kim_carrier_sequence_projection,
    render_local_kim_carrier_sequence,
)


def row():
    return dict(
        doi=DOI,
        intake_cohort="frontier_dec30",
        input_policy="operator_local",
        entrypoint=dict(path=PRIOR, sha256=CORE[PRIOR]),
    )


class KimPanelIdentity(unittest.TestCase):
    def test_wrong_row(self):
        with self.assertRaisesRegex(ValueError, "reviewed Kim"):
            load_kim_carrier_sequence_projection("a", "b", "c", "d", "0" * 64, row())
        r = row()
        r["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "canonical prior"):
            load_kim_carrier_sequence_projection("a", "b", "c", "d", RESULT, r)


VARS = (
    "OEAL_KIM_CARRIER_PDF",
    "OEAL_KIM_CARRIER_PAGES",
    "OEAL_KIM_CARRIER_RESULT",
    "OEAL_KIM_CARRIER_RECEIPT",
)


@unittest.skipUnless(
    all(os.getenv(k) for k in VARS), "exact local source and reviewed artifacts absent"
)
class KimPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf, cls.pages, cls.result, cls.receipt = [Path(os.environ[k]).resolve() for k in VARS]

    def load(self, result=None, receipt=None, pages=None):
        return load_kim_carrier_sequence_projection(
            result or self.result,
            receipt or self.receipt,
            self.pdf,
            pages or self.pages,
            RESULT,
            row(),
        )

    def test_exact_panel(self):
        p = self.load()
        page = render_local_kim_carrier_sequence(p)
        self.assertEqual(page, render_local_kim_carrier_sequence(self.load()))
        for s in (
            "1512",
            "12510",
            "118428",
            "1.01585e-14",
            "1.5 px",
            "0.597578",
            "0.165171",
            "1.04203",
            "0.622802",
            "1.13793",
            "715/442",
            "PVI4 0/0/4",
            "PVI2 3/0/0",
            "RVI3 0/3/2",
            "非同条件 A/B",
            "无原始 ADC/PWM",
        ):
            self.assertIn(s, page)
        for v in (self.pdf, self.pages, self.result, self.receipt):
            self.assertNotIn(str(v), page)
        for token in ("<img", "<svg", "<script", "<polyline"):
            self.assertNotIn(token, page)
        self.assertEqual(page.count("<tr>"), 20)

    def test_tamper_and_link(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(self.result.read_bytes().replace(b"12510", b"12511", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(result=p)
            p.write_bytes(self.receipt.read_bytes().replace(b"10.3390", b"10.3391", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(receipt=p)
            q = Path(d) / "pages"
            q.mkdir()
            (q / "page-17.rgb").symlink_to(self.pages / "page-17.rgb")
            with self.assertRaisesRegex(ValueError, "linked or missing"):
                self.load(pages=q)
