"""Fail-closed standalone opt-in wiring for existing paper supplements."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave112StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity_fails_closed(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            for key, args in (
                ("liu_lptn_holdout_evidence", (p, "0" * 64, p, p)),
                ("teler_commissioning_evidence", (p, p, p, "0" * 64)),
                ("sun_hfi_carrier_loop_evidence", (p, "0" * 64, p)),
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(doc, include_historical=True, **{key: args})
