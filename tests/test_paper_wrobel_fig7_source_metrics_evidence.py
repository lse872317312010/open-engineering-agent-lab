"""Source and canonical identity pins, aggregate-only private panel."""

import os
import unittest

from oeal.paper_experiments import catalog
from tools.workbench import paper_wrobel_fig7_source_metrics_evidence as e


class WrobelPanel(unittest.TestCase):
    def test_wrong_identity(self):
        row = catalog(doi=e.DOI)["entries"][0]
        with self.assertRaises(ValueError):
            e.load_wrobel_fig7_source_metrics_projection("a", "0" * 64, "b", "c", row)
        with self.assertRaises(ValueError):
            e.load_wrobel_fig7_source_metrics_projection(
                "a", e.RESULT_SHA, "b", "c", dict(row, scientific_acceptance="verified")
            )

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in (
                "OEAL_WROBEL_FIG7_SOURCE_PDF",
                "OEAL_WROBEL_FIG7_PRIOR",
                "OEAL_WROBEL_FIG7_RESULT",
            )
        ),
        "exact private aggregate and source",
    )
    def test_actual(self):
        pdf, prior, result = (
            os.environ[k]
            for k in (
                "OEAL_WROBEL_FIG7_SOURCE_PDF",
                "OEAL_WROBEL_FIG7_PRIOR",
                "OEAL_WROBEL_FIG7_RESULT",
            )
        )
        r = e.load_wrobel_fig7_source_metrics_projection(
            result, e.RESULT_SHA, pdf, prior, catalog(doi=e.DOI)["entries"][0]
        )
        h = e.render_local_wrobel_fig7_source_metrics(r)
        for t in ("0.01865", "1.7453", "1.506", "5个提前停止", "非原始采样"):
            self.assertIn(t, h)
        for t in ("<script", "<img", "base64,", pdf, prior, result):
            self.assertNotIn(t, h)
