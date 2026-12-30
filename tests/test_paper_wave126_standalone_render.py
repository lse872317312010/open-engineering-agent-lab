"""Reject invalid fixed24 historical-only Zhang IPF supplement."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave126StandaloneRender(unittest.TestCase):
    def test_bad_ipf_identity_and_historical_only(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            args = (p, "0" * 64, p, p)
            for historical in (False, True):
                with self.subTest(historical=historical), self.assertRaises(ValueError):
                    render_catalog(
                        doc, include_historical=historical, zhang_ipf_source_lock_evidence=args
                    )
