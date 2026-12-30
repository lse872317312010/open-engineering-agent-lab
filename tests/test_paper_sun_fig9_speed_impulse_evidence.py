import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_sun_fig9_speed_impulse_evidence import (
    DOI,
    PRIOR,
    PRIOR_SHA,
    RESULT,
    load_sun_fig9_speed_impulse_projection,
    render_local_sun_fig9_speed_impulse,
)


def row():
    return dict(
        doi=DOI,
        intake_cohort="fixed24",
        input_policy="operator_local",
        entrypoint=dict(path=PRIOR, sha256=PRIOR_SHA),
    )


class SunFig9PanelIdentity(unittest.TestCase):
    def test_bad_catalog(self):
        with self.assertRaisesRegex(ValueError, "reviewed Sun"):
            load_sun_fig9_speed_impulse_projection("a", "b", "c", "d", "0" * 64, row())
        r = row()
        r["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "canonical prior"):
            load_sun_fig9_speed_impulse_projection("a", "b", "c", "d", RESULT, r)


VARS = ("OEAL_SUN_FIG9_PDF", "OEAL_SUN_FIG9_PAGES", "OEAL_SUN_FIG9_RESULT", "OEAL_SUN_FIG9_RECEIPT")


@unittest.skipUnless(
    all(os.getenv(k) for k in VARS), "exact operator-local source and reviewed result absent"
)
class SunFig9PanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf, cls.pages, cls.result, cls.receipt = [Path(os.environ[k]).resolve() for k in VARS]

    def load(self, result=None, receipt=None, pages=None):
        return load_sun_fig9_speed_impulse_projection(
            result or self.result,
            receipt or self.receipt,
            self.pdf,
            pages or self.pages,
            RESULT,
            row(),
        )

    def test_actual_panel(self):
        p = self.load()
        page = render_local_sun_fig9_speed_impulse(p)
        self.assertEqual(page, render_local_sun_fig9_speed_impulse(self.load()))
        for s in (
            "没有可见 800 rpm",
            "3–3.05",
            "0.3–0.305",
            "3.63636–9.375",
            "11.148",
            "73.9798",
            "0.00761598–0.019635",
            "15–56",
            "3000",
            "12000",
            "1.38465",
            "85.9437",
            "不能据此估计作者延迟",
            "非真实 PWM",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 15)
        for x in (self.pdf, self.pages, self.result, self.receipt):
            self.assertNotIn(str(x), page)
        for s in ("<img", "<svg", "<script", "<polyline"):
            self.assertNotIn(s, page)

    def test_tampered_and_linked(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(self.result.read_bytes().replace(b"3000", b"3001", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(result=p)
            p.write_bytes(self.receipt.read_bytes().replace(b"10.1109", b"10.1110", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(receipt=p)
            q = Path(d) / "pages"
            q.mkdir()
            (q / "page-6.rgb").symlink_to(self.pages / "page-6.rgb")
            with self.assertRaisesRegex(ValueError, "linked or missing"):
                self.load(pages=q)
