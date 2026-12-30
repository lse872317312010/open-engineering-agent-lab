"""LC source-linked navigation needs both original verified archives."""
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class LcPortRender(unittest.TestCase):
    def test_port_links_requires_both_archives(self):
        doc = catalog()
        p = Path("missing")
        for kw in (
            {},
            {"lc_evidence": (p, "0" * 64, "table_zp")},
            {"lc_confirmation": (p, "0" * 64)},
        ):
            with self.subTest(kw=kw), self.assertRaisesRegex(ValueError, "matching verified"):
                render_catalog(doc, lc_port_links=True, **kw)

    def test_invalid_port_flag(self):
        with self.assertRaisesRegex(ValueError, "must be boolean"):
            render_catalog(catalog(), lc_port_links="yes")
