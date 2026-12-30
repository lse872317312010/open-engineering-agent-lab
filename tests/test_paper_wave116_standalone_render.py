"""Fail-closed single-paper opt-in wiring for existing source supplements."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave116StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity_fails_closed(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            for key, args in (
                ("kim_carrier_sequence_evidence", (p, p, p, p, "0" * 64)),
                ("li_acsmdo_mismatch_evidence", (p, "0" * 64, p, p)),
                ("liu_cta_test234_evidence", (p, p, p, "0" * 64)),
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(doc, include_historical=True, **{key: args})
