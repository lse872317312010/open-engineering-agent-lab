import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_gier_s6_evidence import (
    DOI,
    RESULT_SHA,
    load_gier_s6_projection,
    render_local_gier_s6,
)

CAT = catalog(doi=DOI)["entries"][0]
RESULT = os.environ.get("OEAL_GIER_S6_RESULT")
PDF = os.environ.get("OEAL_GIER_S6_PDF")
FEM = os.environ.get("OEAL_GIER_S6_FEM")


class GierS6PanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_gier_s6_projection(
                "/missing",
                RESULT_SHA,
                "/missing",
                "/missing",
                dict(CAT, scientific_acceptance="verified"),
            )
        with self.assertRaises(ValueError):
            load_gier_s6_projection("/missing", "0" * 64, "/missing", "/missing", CAT)

    @unittest.skipUnless(RESULT and PDF and FEM, "exact source/result required")
    def test_actual(self):
        args = (RESULT, RESULT_SHA, PDF, FEM, CAT)
        h = render_local_gier_s6(load_gier_s6_projection(*args))
        self.assertEqual(h, render_local_gier_s6(load_gier_s6_projection(*args)))
        for token in (
            "15048",
            "15046",
            "5900rpm/122Nm",
            "6100rpm/116Nm",
            "6784",
            "0.326302",
            "1129",
            "872",
            "9859",
            "2218",
            "82.19912",
            "97.350023",
            "347.09759",
            "+0.034621,-0.025324",
            "1.57232e-06",
            "Fig.16",
            "非实测",
        ):
            self.assertIn(token, h)
        for token in (RESULT, PDF, FEM, "<img", "<svg", "<script", "base64,", ".pdf", ".zip"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and PDF and FEM, "exact source/result required")
    def test_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for idx, orig in enumerate((RESULT, PDF, FEM)):
                p = Path(tmp) / f"mutated-{idx}"
                pristine = hashlib.sha256(Path(orig).read_bytes()).hexdigest()
                b = bytearray(Path(orig).read_bytes())
                b[len(b) // 2] ^= 1
                with p.open("xb") as f:
                    f.write(b)
                args = [RESULT, RESULT_SHA, PDF, FEM, CAT]
                args[(0, 2, 3)[idx]] = p
                with self.assertRaises(ValueError):
                    load_gier_s6_projection(*args)
                p.unlink()
                p.symlink_to(Path(orig).absolute())
                with self.assertRaises(ValueError):
                    load_gier_s6_projection(*args)
                p.unlink()
                self.assertEqual(hashlib.sha256(Path(orig).read_bytes()).hexdigest(), pristine)
