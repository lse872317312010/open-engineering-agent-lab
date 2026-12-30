import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_mtpa_motor1_law_evidence import (
    DOI,
    RESULT_SHA,
    load_mtpa_motor1_law_projection,
    render_local_mtpa_motor1_law,
)

CAT = catalog(doi=DOI)["entries"][0]
RESULT = os.environ.get("OEAL_MTPA_MOTOR1_RESULT")
PDF = os.environ.get("OEAL_MTPA_MOTOR1_PDF")


class Motor1LawPanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_mtpa_motor1_law_projection(
                "/missing", RESULT_SHA, "/missing", dict(CAT, scientific_acceptance="verified")
            )
        with self.assertRaises(ValueError):
            load_mtpa_motor1_law_projection("/missing", "0" * 64, "/missing", CAT)

    @unittest.skipUnless(RESULT and PDF, "exact source/result required")
    def test_actual(self):
        args = (RESULT, RESULT_SHA, PDF, CAT)
        h = render_local_mtpa_motor1_law(load_mtpa_motor1_law_projection(*args))
        self.assertEqual(h, render_local_mtpa_motor1_law(load_mtpa_motor1_law_projection(*args)))
        for token in (
            "Fig.8/9",
            "未标明峰值或RMS",
            "条件幅值上限",
            "Fig.14/15",
            "2.1%",
            "0.076681%",
            "-0.133833",
            "183/576",
            "127.52799→115.47005",
            "+.037645",
            "1728",
            "0.42282",
            "0.04711696",
            "0.026415",
        ):
            # Numeric formatter includes 0 before decimal.
            self.assertIn(token.replace("+.", "+0."), h)
        for token in (RESULT, PDF, "<img", "<svg", "<script", "base64,", ".pdf"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and PDF, "exact source/result required")
    def test_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for idx, orig in enumerate((RESULT, PDF)):
                p = Path(tmp) / f"mutated-{idx}"
                pristine = hashlib.sha256(Path(orig).read_bytes()).hexdigest()
                b = bytearray(Path(orig).read_bytes())
                b[len(b) // 2] ^= 1
                with p.open("xb") as f:
                    f.write(b)
                args = [RESULT, RESULT_SHA, PDF, CAT]
                args[(0, 2)[idx]] = p
                with self.assertRaises(ValueError):
                    load_mtpa_motor1_law_projection(*args)
                p.unlink()
                p.symlink_to(Path(orig).absolute())
                with self.assertRaises(ValueError):
                    load_mtpa_motor1_law_projection(*args)
                p.unlink()
                self.assertEqual(hashlib.sha256(Path(orig).read_bytes()).hexdigest(), pristine)
