import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_lan_source_bode_evidence import (
    DOI,
    RESULT_SHA,
)
from tools.workbench.paper_lan_source_bode_evidence import load_lan_source_bode_projection as load
from tools.workbench.paper_lan_source_bode_evidence import render_local_lan_source_bode as render


class LanBodePanel(unittest.TestCase):
    def test_identity(self):
        row = catalog(doi=DOI)["entries"][0]
        with self.assertRaises(ValueError):
            load("/missing", "/missing", "/missing", "0" * 64, row)
        with self.assertRaises(ValueError):
            load(
                "/missing",
                "/missing",
                "/missing",
                RESULT_SHA,
                dict(row, scientific_acceptance="verified"),
            )

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_LAN_BODE_SOURCE", "OEAL_LAN_BODE_RESULT", "OEAL_LAN_BODE_RECEIPT")
        ),
        "exact local evidence required",
    )
    def test_actual(self):
        pdf, result, rec = (
            Path(os.environ[k]).absolute()
            for k in ("OEAL_LAN_BODE_SOURCE", "OEAL_LAN_BODE_RESULT", "OEAL_LAN_BODE_RECEIPT")
        )
        row = catalog(doi=DOI)["entries"][0]
        html = render(load(result, rec, pdf, RESULT_SHA, row))
        self.assertEqual(html, render(load(result, rec, pdf, RESULT_SHA, row)))
        for token in ("9/12", "11/12", "12/12", "555.27", "不重跑模型"):
            self.assertIn(token, html)
        for token in ("<script", "<img", "<svg", "base64,", str(pdf), str(result), str(rec)):
            self.assertNotIn(token, html)
        with tempfile.TemporaryDirectory() as temp:
            for i, orig in enumerate((result, rec, pdf)):
                before = hashlib.sha256(orig.read_bytes()).hexdigest()
                p = Path(temp) / f"copy{i}"
                b = bytearray(orig.read_bytes())
                b[len(b) // 2] ^= 1
                with p.open("xb") as f:
                    f.write(b)
                args = [result, rec, pdf]
                args[i] = p
                with self.assertRaises(ValueError):
                    load(*args, RESULT_SHA, row)
                p.unlink()
                p.symlink_to(orig)
                with self.assertRaises(ValueError):
                    load(*args, RESULT_SHA, row)
                p.unlink()
                self.assertEqual(hashlib.sha256(orig.read_bytes()).hexdigest(), before)
