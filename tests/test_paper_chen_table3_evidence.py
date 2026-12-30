import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench.paper_chen_table3_evidence import (
    DOI,
    RESULT_SHA,
    load_chen_table3_projection,
    render_local_chen_table3,
)

MANIFEST = next(r for r in load_manifest()["entries"] if r["doi"] == DOI)
CAT = catalog(doi=DOI)["entries"][0]
SOURCE = os.environ.get("OEAL_CHEN_TABLE3_PDF")
RESULT = os.environ.get("OEAL_CHEN_TABLE3_RESULT")


class ChenTable3EvidenceTest(unittest.TestCase):
    def test_manifest_catalog_and_digest_guards(self):
        for idx in range(2):
            rows = [copy.deepcopy(r) for r in (MANIFEST, CAT)]
            rows[idx]["forged"] = True
            with self.assertRaisesRegex(ValueError, "canonical manifest/catalog"):
                load_chen_table3_projection("/missing", RESULT_SHA, "/missing", *rows)
        with self.assertRaisesRegex(ValueError, "reviewed Chen Table3"):
            load_chen_table3_projection("/missing", "0" * 64, "/missing", MANIFEST, CAT)
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            load_chen_table3_projection("/missing", RESULT_SHA, "/missing", MANIFEST, CAT)

    @unittest.skipUnless(SOURCE and RESULT, "exact local source/result required")
    def test_actual_projection(self):
        args = (RESULT, RESULT_SHA, SOURCE, MANIFEST, CAT)
        h = render_local_chen_table3(load_chen_table3_projection(*args))
        self.assertEqual(h, render_local_chen_table3(load_chen_table3_projection(*args)))
        for token in (
            "12480",
            "43680",
            "3120",
            "35/1560",
            "496/1560",
            "242/1560",
            "220/1560",
            "0/8",
            "4.024669",
            "11.393864",
            "0.221860",
            "4.092351",
            "7.08",
            "7.18",
            "0.745",
            "0.755",
            "0.850",
            "0.950",
            "64.0032ms",
            "125Hz",
            "960",
            "unit1",
            "形式化量纲证明",
            "未确认",
            "不是论文错误",
        ):
            self.assertIn(token, h)
        for token in (SOURCE, RESULT, "<script", "<img", "<svg", "base64,", ".pdf"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(SOURCE and RESULT, "exact local source/result required")
    def test_tamper_link_missing_source(self):
        with tempfile.TemporaryDirectory() as root:
            for original, is_source in ((SOURCE, True), (RESULT, False)):
                p = Path(root) / ("source.pdf" if is_source else "result.json")
                data = bytearray(Path(original).read_bytes())
                data[-1] ^= 1
                p.write_bytes(data)
                args = (RESULT, RESULT_SHA, p) if is_source else (p, RESULT_SHA, SOURCE)
                with self.assertRaises(ValueError):
                    load_chen_table3_projection(*args, MANIFEST, CAT)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_chen_table3_projection(*args, MANIFEST, CAT)
            with self.assertRaisesRegex(ValueError, "exact unlinked Chen VOR"):
                load_chen_table3_projection(
                    RESULT, RESULT_SHA, Path(root) / "absent", MANIFEST, CAT
                )


if __name__ == "__main__":
    unittest.main()
