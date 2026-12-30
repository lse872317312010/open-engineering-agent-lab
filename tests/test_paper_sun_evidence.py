"""Fixed24 Sun conditional archive view: canonical article and immutable seal."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import _catalog_anchor, main, render_catalog
from tools.workbench.paper_sun_evidence import CASES, DOI, _archive, load_sun_projection


class SunOptionTests(unittest.TestCase):
    def test_case_inventory_and_untrusted_input(self):
        self.assertEqual(len(CASES), len(set(CASES)))
        self.assertEqual(len(CASES), 15)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fake.zip"
            p.write_bytes(b"not archived output")
            with self.assertRaisesRegex(ValueError, "archive digest differs"):
                _archive(p)

    def test_incomplete_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, out = Path(tmp) / "catalog.json", Path(tmp) / "out.html"
            c.write_text(json.dumps(catalog(doi=DOI)))
            with self.assertRaises(SystemExit):
                main(
                    [
                        "--catalog",
                        str(c),
                        "--output",
                        str(out),
                        "--sun-native-case",
                        "400-ab_positive",
                    ]
                )
            self.assertFalse(out.exists())


@unittest.skipUnless(
    os.getenv("OEAL_SUN_ARCHIVE_TEST"), "exact historical Sun archive not supplied"
)
class SunArchiveProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Path(os.environ["OEAL_SUN_ARCHIVE_TEST"])
        cls.doc = catalog(doi=DOI)
        cls.row = cls.doc["entries"][0]

    def test_actual_completed_and_recorded_failure(self):
        complete = load_sun_projection(self.archive, "400-ab_positive", self.row)
        stopped = load_sun_projection(self.archive, "400-ab_negative", self.row)
        self.assertEqual(
            (complete["total"], complete["complete"], complete["stopped"]), (983, 6, 9)
        )
        self.assertEqual(complete["count"], 160)
        self.assertEqual(complete["item"]["poststep_RMS_A"], 10.927811614582806)
        self.assertEqual(complete["item"]["terminal20_RMS_A"], 10.198134814765552)
        self.assertIsNone(complete["item"]["stop"])
        self.assertIsNotNone(stopped["item"]["stop"])
        self.assertLess(stopped["count"], 160)
        self.assertIsNone(stopped["item"]["poststep_RMS_A"])
        self.assertIsNone(stopped["item"]["terminal20_RMS_A"])

    def test_canonical_fixed24_standalone_and_historical(self):
        args = dict(sun_evidence=(self.archive, "400-ab_negative"))
        for doc, historical in ((self.doc, False), (catalog(), True)):
            before = copy.deepcopy(doc)
            baseline = render_catalog(doc, include_historical=historical)
            page = render_catalog(doc, include_historical=historical, **args)
            self.assertEqual(page, render_catalog(doc, include_historical=historical, **args))
            self.assertEqual(doc, before)
            self.assertEqual(
                page.count("not_evaluated_by_catalog"), baseline.count("not_evaluated_by_catalog")
            )
            self.assertEqual(
                page.count("not_loaded_or_verified"), baseline.count("not_loaded_or_verified")
            )
            self.assertEqual(
                page.count("data-historical-gate="), baseline.count("data-historical-gate=")
            )
            parser = PanelParser()
            parser.feed(page)
            self.assertEqual(parser.panels, [_catalog_anchor(self.row)])
            self.assertEqual(len(parser.ids), len(set(parser.ids)))
            self.assertFalse(parser.active)
            self.assertNotIn(str(self.archive), page)
            self.assertNotIn("k,theta,theta1,theta2", page)
            self.assertIn("Fig7/8", page)
            self.assertIn("None", page)
            self.assertEqual(page.count("<polyline"), 2)

    def test_wrong_case_and_tampered_archive(self):
        with self.assertRaisesRegex(ValueError, "unknown Sun"):
            load_sun_projection(self.archive, "../400-ab_positive", self.row)
        with self.assertRaisesRegex(ValueError, "canonical fixed24"):
            render_catalog(
                catalog(doi="10.3390/en18112894"), sun_evidence=(self.archive, "400-ab_positive")
            )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "changed.zip"
            p.write_bytes(self.archive.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "archive digest"):
                load_sun_projection(p, "400-ab_positive", self.row)
