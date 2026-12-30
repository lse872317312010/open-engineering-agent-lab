"""Fail-closed opt-in wiring for He and Motor2 supplements."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave124StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity_fails_closed(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            bad = "0" * 64
            for key, args in (
                ("he_fig6_compensation_evidence", (p, bad, p)),
                ("mtpa_motor2_fig16_rotation_evidence", (p, bad, p, p)),
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(doc, include_historical=True, **{key: args})
