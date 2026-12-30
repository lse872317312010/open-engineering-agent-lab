"""Fail-closed standalone wiring for three fixed24 supplements."""
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class Wave120StandaloneRender(unittest.TestCase):
    def test_bad_supplement_identity_fails_closed(self):
        doc = catalog()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing"
            bad = "0" * 64
            for key, args in (
                ("wang_vfs_fig13_evidence", (p, p, p, p, bad)),
                ("liu_cta_test4_evidence", (p, bad, p, bad, p, bad, p)),
                ("lan_source_bode_evidence", (p, p, p, bad)),
            ):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    render_catalog(doc, include_historical=True, **{key: args})
