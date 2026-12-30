"""Fail closed when one of the three source-only current-loop supplements is wrong."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave128StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            for key in (
                "lo_dpcc_source_lock_evidence",
                "st_mfcc_adaptation_evidence",
                "pozo_clock_bound_evidence",
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(
                        doc, include_historical=True, **{key: (p, "0" * 64, p)}
                    )
