"""Opt-in port navigation cannot attach without the selected verified archive."""
import unittest

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog


class HinkkanenPortRender(unittest.TestCase):
    def test_port_case_requires_matching_archive(self):
        doc = catalog()
        for case in (("design4", "nominal"), ("design2", "nominal"), ("unknown", "nominal")):
            with self.subTest(case=case), self.assertRaises(ValueError):
                render_catalog(doc, include_historical=True, hinkkanen_port_case=case)

    def test_invalid_port_case_shape(self):
        with self.assertRaisesRegex(ValueError, "require a design and case"):
            render_catalog(catalog(), hinkkanen_port_case="nominal")
