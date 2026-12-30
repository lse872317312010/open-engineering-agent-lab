import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench.paper_wensing_geometry_evidence import (
    DOI,
    RESULT_SHA,
    load_wensing_geometry_projection,
    render_local_wensing_geometry,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "8.2")
MANIFEST = next(r for r in load_manifest()["entries"] if r["doi"] == DOI.lower())
CAT = catalog(doi=DOI.lower())["entries"][0]
SOURCE = os.environ.get("OEAL_WENSING_PDF")
RESULT = os.environ.get("OEAL_WENSING_GEOMETRY_RESULT")


class WensingGeometryEvidenceTest(unittest.TestCase):
    def test_row_and_digest_negatives(self):
        for idx in range(3):
            rows = [copy.deepcopy(r) for r in (ROW, MANIFEST, CAT)]
            rows[idx]["forged"] = True
            with self.assertRaisesRegex(ValueError, "identity differs"):
                load_wensing_geometry_projection("/missing", RESULT_SHA, "/missing", *rows)
        with self.assertRaisesRegex(ValueError, "reviewed Wensing"):
            load_wensing_geometry_projection("/missing", "0" * 64, "/missing", ROW, MANIFEST, CAT)
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            load_wensing_geometry_projection("/missing", RESULT_SHA, "/missing", ROW, MANIFEST, CAT)

    @unittest.skipUnless(SOURCE and RESULT, "private source and result required")
    def test_actual_private_projection(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW, MANIFEST, CAT)
        h = render_local_wensing_geometry(load_wensing_geometry_projection(*args))
        self.assertEqual(h, render_local_wensing_geometry(load_wensing_geometry_projection(*args)))
        for token in (
            "15/49",
            "17/49",
            "48/49",
            "-1.584",
            "0.819",
            "4.129",
            "-1.489",
            "0.772",
            "4.109",
            "-1.555",
            "0.820",
            "4.225",
            "0.720353",
            "5/6",
            "6/6",
            "反号斜率",
            "固定轴长",
            "半径²",
            "20组",
            "100项",
            "硬件验收",
        ):
            self.assertIn(token, h)
        for token in (SOURCE, RESULT, "<img", "<script", "<svg", "base64,", ".pdf"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(SOURCE and RESULT, "private source and result required")
    def test_source_result_mutation_and_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                data = bytearray(Path(original).read_bytes())
                data[-1] ^= 1
                p.write_bytes(data)
                args = (RESULT, RESULT_SHA, p) if is_pdf else (p, RESULT_SHA, SOURCE)
                with self.assertRaises(ValueError):
                    load_wensing_geometry_projection(*args, ROW, MANIFEST, CAT)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_wensing_geometry_projection(*args, ROW, MANIFEST, CAT)
            with self.assertRaisesRegex(ValueError, "author proof required"):
                load_wensing_geometry_projection(
                    RESULT, RESULT_SHA, Path(tmp) / "absent", ROW, MANIFEST, CAT
                )


if __name__ == "__main__":
    unittest.main()
