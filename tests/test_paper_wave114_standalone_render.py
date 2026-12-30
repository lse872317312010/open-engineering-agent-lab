"""Fail-closed opt-in wiring for existing two paper supplements."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave114StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity_fails_closed(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            for key in ("bauer_direction_evidence", "wensing_sea_forced_evidence"):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(doc, include_historical=True, **{key: (p, "0" * 64, p)})
