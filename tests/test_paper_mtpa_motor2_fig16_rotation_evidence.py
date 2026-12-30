"""Canonical private rotating display panel and fixed evidence pins."""

import os
import unittest

from oeal.paper_experiments import catalog
from tools.workbench import paper_mtpa_motor2_fig16_rotation_evidence as e


class MtpaFig16Panel(unittest.TestCase):
    def test_identity(self):
        row = catalog(doi=e.DOI)["entries"][0]
        with self.assertRaises(ValueError):
            e.load_mtpa_motor2_fig16_rotation_projection("a", "0" * 64, "b", "c", row)
        with self.assertRaises(ValueError):
            e.load_mtpa_motor2_fig16_rotation_projection(
                "a", e.RESULT_SHA, "b", "c", dict(row, scientific_acceptance=True)
            )

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_MTPA_FIG16_PDF", "OEAL_MTPA_FIG16_PRIOR", "OEAL_MTPA_FIG16_RESULT")
        ),
        "exact local inputs",
    )
    def test_actual(self):
        pdf, old, p = (
            os.environ[k]
            for k in ("OEAL_MTPA_FIG16_PDF", "OEAL_MTPA_FIG16_PRIOR", "OEAL_MTPA_FIG16_RESULT")
        )
        r = e.load_mtpa_motor2_fig16_rotation_projection(
            p, e.RESULT_SHA, pdf, old, catalog(doi=e.DOI)["entries"][0]
        )
        h = e.render_local_mtpa_motor2_fig16_rotation(r)
        for t in ("44可读", "10/44", "13/44", "3.179%", "26/26", "不可辨", "3.85429"):
            self.assertIn(t, h)
        for t in ("<img", "<script", "base64,", pdf, old, p):
            self.assertNotIn(t, h)
