import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_bam_erob as source
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench.paper_bam_reversal_evidence import (
    DOI,
    RESULT_SHA,
    load_bam_reversal_projection,
    render_local_bam_reversal,
)

MANIFEST = next(r for r in load_manifest()["entries"] if r["doi"] == DOI)
CAT = catalog(doi=DOI)["entries"][0]
RESULT = os.environ.get("OEAL_BAM_REVERSAL_RESULT")
SOURCE = os.environ.get("OEAL_BAM_REVERSAL_SOURCE")


class BamReversalEvidenceTest(unittest.TestCase):
    def test_canonical_identity_guards(self):
        for idx in range(2):
            rows = [copy.deepcopy(x) for x in (MANIFEST, CAT)]
            rows[idx]["forged"] = True
            with self.assertRaisesRegex(ValueError, "canonical manifest/catalog"):
                load_bam_reversal_projection("/missing", RESULT_SHA, "/missing", *rows)
        with self.assertRaisesRegex(ValueError, "reviewed BAM reversal"):
            load_bam_reversal_projection("/missing", "0" * 64, "/missing", MANIFEST, CAT)
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            load_bam_reversal_projection("/missing", RESULT_SHA, "/missing", MANIFEST, CAT)

    @unittest.skipUnless(RESULT and SOURCE, "operator-local exact source/result required")
    def test_actual_panel_no_decode(self):
        args = (RESULT, RESULT_SHA, SOURCE, MANIFEST, CAT)
        with (
            patch(
                "benchmarks.frontier_bam_erob.parse_logs",
                side_effect=AssertionError("decode prohibited"),
            ),
            patch(
                "benchmarks.bam_erob_reversal_local.run",
                side_effect=AssertionError("simulation prohibited"),
            ),
        ):
            h = render_local_bam_reversal(load_bam_reversal_projection(*args))
            self.assertEqual(h, render_local_bam_reversal(load_bam_reversal_projection(*args)))
        for token in (
            "66个换向",
            "49个配对",
            "17个事件",
            "5个使能排除",
            "61/66",
            "65/66",
            "60/66",
            "27/66",
            "33/66",
            "35/66",
            "34/66",
            "11/66",
            "0/49",
            "15.017",
            "13.800",
            "14.677",
            "14.277",
            "14.769",
            "22.233",
            "50/66",
            "75815",
            "10220",
            "不是未来部署预测",
            "不能推广为整体特异性证明",
            "硬件验收",
        ):
            self.assertIn(token, h)
        for token in (
            SOURCE,
            RESULT,
            "<script",
            "<svg",
            "<img",
            "base64,",
            ".tgz",
            ".pdf",
            "m1.json",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "operator-local exact source/result required")
    def test_result_and_source_tamper_links(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "result.json"
            data = bytearray(Path(RESULT).read_bytes())
            data[-1] ^= 1
            p.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "aggregate identity differs"):
                load_bam_reversal_projection(p, RESULT_SHA, SOURCE, MANIFEST, CAT)
            p.unlink()
            p.symlink_to(Path(RESULT).absolute())
            with self.assertRaises(ValueError):
                load_bam_reversal_projection(p, RESULT_SHA, SOURCE, MANIFEST, CAT)
            alias = Path(root) / "alias"
            alias.symlink_to(Path(SOURCE).absolute(), target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "exact unlinked BAM source"):
                load_bam_reversal_projection(RESULT, RESULT_SHA, alias, MANIFEST, CAT)
            temp = Path(root) / "copy"
            temp.mkdir()
            for name in source.PINS:
                shutil.copyfile(Path(SOURCE) / name, temp / name)
            for name in ("manuscript.pdf", "erob80_100.tgz", "m1.json", "m6.json"):
                f = temp / name
                data = bytearray(f.read_bytes())
                data[-1] ^= 1
                f.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "wrong source identity"):
                    load_bam_reversal_projection(RESULT, RESULT_SHA, temp, MANIFEST, CAT)
                f.unlink()
                f.symlink_to(Path(SOURCE) / name)
                with self.assertRaisesRegex(ValueError, "wrong source identity"):
                    load_bam_reversal_projection(RESULT, RESULT_SHA, temp, MANIFEST, CAT)
                f.unlink()
                shutil.copyfile(Path(SOURCE) / name, f)
            (temp / "m6.json").unlink()
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                load_bam_reversal_projection(RESULT, RESULT_SHA, temp, MANIFEST, CAT)


if __name__ == "__main__":
    unittest.main()
