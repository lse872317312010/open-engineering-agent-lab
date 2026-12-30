"""Fail-closed opt-in wiring for existing Sun and MTPA supplements."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave122StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity_fails_closed(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            bad = "0" * 64
            for key, args in (
                ("sun_fig9_speed_impulse_evidence", (p, p, p, p, bad)),
                ("mtpa_motor1_law_evidence", (p, bad, p)),
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(doc, include_historical=True, **{key: args})
