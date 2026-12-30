import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_liu_source_test234_metrics_evidence import (
    DOI,
    RESULT_SHA,
)
from tools.workbench.paper_liu_source_test234_metrics_evidence import (
    load_liu_source_test234_metrics_projection as load,
)
from tools.workbench.paper_liu_source_test234_metrics_evidence import (
    render_local_liu_source_test234_metrics as render,
)


class Liu234Evidence(unittest.TestCase):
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
            for k in ("OEAL_LIU_TEST234_PDF", "OEAL_LIU_TEST234_RESULT", "OEAL_LIU_TEST234_RECEIPT")
        ),
        "exact local evidence required",
    )
    def test_actual(self):
        pdf, result, rec = (
            Path(os.environ[k])
            for k in ("OEAL_LIU_TEST234_PDF", "OEAL_LIU_TEST234_RESULT", "OEAL_LIU_TEST234_RECEIPT")
        )
        row = catalog(doi=DOI)["entries"][0]
        h = render(load(result, rec, pdf, RESULT_SHA, row))
        self.assertEqual(h, render(load(result, rec, pdf, RESULT_SHA, row)))
        for token in (
            "26/26",
            "10/26",
            "Test4 全图三项均不相容",
            "2.0376–2.0991",
            "不重跑原生闭环",
        ):
            self.assertIn(token, h)
        for token in ("<script", "<img", "<svg", "base64,", str(pdf), str(result), str(rec)):
            self.assertNotIn(token, h)
        with tempfile.TemporaryDirectory() as temp:
            for n, orig in enumerate((result, rec, pdf)):
                pristine = hashlib.sha256(orig.read_bytes()).hexdigest()
                p = Path(temp) / f"copy{n}"
                b = bytearray(orig.read_bytes())
                b[len(b) // 2] ^= 1
                with p.open("xb") as f:
                    f.write(b)
                args = [result, rec, pdf]
                args[n] = p
                with self.assertRaises(ValueError):
                    load(*args, RESULT_SHA, row)
                p.unlink()
                p.symlink_to(orig.absolute())
                with self.assertRaises(ValueError):
                    load(*args, RESULT_SHA, row)
                p.unlink()
                self.assertEqual(hashlib.sha256(orig.read_bytes()).hexdigest(), pristine)
