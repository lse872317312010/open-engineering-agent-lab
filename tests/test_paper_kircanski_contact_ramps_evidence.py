import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_kircanski_contact_ramps_evidence import (
    DOI,
    RESULT_SHA,
    load_kircanski_contact_ramps_projection,
    render_local_kircanski_contact_ramps,
)

CATALOG = catalog(doi=DOI)
ROW = CATALOG["entries"][0]
RESULT = os.environ.get("OEAL_KIRCANSKI_CONTACT_RESULT")
SOURCE = os.environ.get("OEAL_KIRCANSKI_PDF")


class KircanskiContactPanelTest(unittest.TestCase):
    def test_wrong_identity_and_legacy_default(self):
        default = render_catalog(CATALOG)
        self.assertEqual(default, render_catalog(CATALOG))
        self.assertNotIn("Fig.6–9 接触斜坡转矩", default)
        with self.assertRaises(ValueError):
            load_kircanski_contact_ramps_projection("/missing", "0" * 64, "/missing", ROW)
        row = copy.deepcopy(ROW)
        row["gates"]["hardware"] = "verified"
        with self.assertRaises(ValueError):
            load_kircanski_contact_ramps_projection("/missing", RESULT_SHA, "/missing", row)

    @unittest.skipUnless(RESULT and SOURCE, "exact result/source required; no optional renderer")
    def test_actual_panel(self):
        baseline = render_catalog(CATALOG)
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_kircanski_contact_ramps(load_kircanski_contact_ramps_projection(*args))
        self.assertEqual(
            h, render_local_kircanski_contact_ramps(load_kircanski_contact_ramps_projection(*args))
        )
        self.assertEqual(baseline, render_catalog(CATALOG))
        for token in (
            "5.166",
            "5.552",
            "4.320",
            "4.670",
            "7.979",
            "9.941",
            "输入出图/缺失",
            "10.9–11.4",
            "5.539",
            "8.755",
            "9.833",
            "N=50",
            "不是效率",
            "Fig.11/12",
            "Fig.14",
            "自由电流",
        ):
            self.assertIn(token, h)
        for token in (
            RESULT,
            SOURCE,
            "<img",
            "<svg",
            "<script",
            "base64,",
            ".pdf",
            "source_pdf_sha256",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact result/source required; no optional renderer")
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                b = bytearray(Path(original).read_bytes())
                b[len(b) // 2] ^= 1
                p.write_bytes(b)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_kircanski_contact_ramps_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_kircanski_contact_ramps_projection(*args)
