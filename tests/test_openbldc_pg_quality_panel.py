import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import openbldc_pg_quality_panel as p


class OpenBLDCPanelTest(unittest.TestCase):
    def test_unreviewed_result_rejects_before_read(self):
        with self.assertRaises(ValueError):
            p.load_openbldc_pg_projection("/missing", "0" * 64, "/missing")

    @unittest.skipUnless(
        os.getenv("OEAL_OPENBLDC_NOTEBOOK_ROOT") and os.getenv("OEAL_OPENBLDC_PG_RESULT"),
        "exact operator notebook/result absent",
    )
    def test_actual_and_tamper(self):
        path = Path(os.environ["OEAL_OPENBLDC_PG_RESULT"]).resolve()
        root = Path(os.environ["OEAL_OPENBLDC_NOTEBOOK_ROOT"]).resolve()
        row = p.load_openbldc_pg_projection(path, p.RESULT_SHA, root)
        html = p.render_standalone(row)
        self.assertEqual(html, p.render_standalone(row))
        for token in (
            "HTTP 404",
            "53348",
            "53342",
            "7.289465",
            "999.4",
            "1017.6",
            "29.878",
            "100.41",
            "1ms/√6",
            "直流输入侧",
            "论文数量增加0",
        ):
            self.assertIn(token, html)
        for token in (
            str(root),
            str(path),
            "/workspace/",
            "/home/",
            "file://",
            "<script",
            "data:image",
        ):
            self.assertNotIn(token, html)
        self.assertNotIn("data-doi", html)
        with tempfile.TemporaryDirectory() as t:
            wrong = Path(t) / "wrong.json"
            b = path.read_bytes().replace(b'"raw_csv_acquired": false', b'"raw_csv_acquired": true')
            wrong.write_bytes(b)
            with self.assertRaises(ValueError):
                p.load_openbldc_pg_projection(wrong, p.RESULT_SHA, root)
            with self.assertRaises(ValueError):
                p.load_openbldc_pg_projection(wrong, hashlib.sha256(b).hexdigest(), root)
            linked = Path(t) / "link.json"
            linked.symlink_to(path)
            with self.assertRaises(ValueError):
                p.load_openbldc_pg_projection(linked, p.RESULT_SHA, root)
