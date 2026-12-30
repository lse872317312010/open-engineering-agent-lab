import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_fang_fig13_evidence as m

# From the existing fixed24 inventory, not a new invented catalog identity.
ROW = dict(
    doi=m.DOI,
    in_fixed_24=1,
    group="A",
    label="Fang MFCC",
    source_note="docs/paper-round2-20261228.md#group-a",
    command="python -m benchmarks.fang_timing_limits outputs/fixed/fang",
)


class FangFig13PanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_fang_fig13_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="wrong")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_fang_fig13_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_FANG_FIG13_RESULT") and os.getenv("OEAL_FANG_PDF"),
        "exact local source and result absent",
    )
    def test_actual(self):
        path = os.environ["OEAL_FANG_FIG13_RESULT"]
        pdf = os.environ["OEAL_FANG_PDF"]
        html = m.render_local_fang_fig13(m.load_fang_fig13_projection(path, m.RESULT_SHA, pdf, ROW))
        for v in (
            "20/33",
            "31/33",
            "13/33",
            "28/33",
            "0.3421",
            "0.1992",
            "0.017737",
            "0.985910",
            "未通过",
        ):
            self.assertIn(v, html)
        self.assertEqual(html.count("<details>"), 4)
        self.assertEqual(html.count("<tr>"), 150)
        self.assertNotIn(path, html)
        self.assertNotIn(pdf, html)
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_fang_fig13_projection(path, m.RESULT_SHA, wrong, ROW)
