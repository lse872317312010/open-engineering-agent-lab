import copy
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import giovannitti_noisy_families as witness
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench.paper_giovannitti_noise_evidence import (
    DOI,
    RESULT_SHA,
    load_giovannitti_noise_projection,
    render_local_giovannitti_noise,
)

MANIFEST = next(r for r in load_manifest()["entries"] if r["doi"] == DOI)
CAT = catalog(doi=DOI)["entries"][0]
SOURCE = os.environ.get("OEAL_GIOV_NOISY_SOURCE")
RESULT = os.environ.get("OEAL_GIOV_NOISY_RESULT")


class GiovannittiNoiseEvidenceTest(unittest.TestCase):
    def test_identity_guards(self):
        for idx in range(2):
            rows = [copy.deepcopy(r) for r in (MANIFEST, CAT)]
            rows[idx]["forged"] = True
            with self.assertRaisesRegex(ValueError, "canonical manifest/catalog"):
                load_giovannitti_noise_projection("/missing", RESULT_SHA, "/missing", *rows)
        with self.assertRaisesRegex(ValueError, "reviewed Giovannitti"):
            load_giovannitti_noise_projection("/missing", "0" * 64, "/missing", MANIFEST, CAT)
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            load_giovannitti_noise_projection("/missing", RESULT_SHA, "/missing", MANIFEST, CAT)

    @unittest.skipUnless(
        SOURCE and RESULT, "operator-local exact author source and result required"
    )
    def test_actual_no_decode(self):
        args = (RESULT, RESULT_SHA, SOURCE, MANIFEST, CAT)
        with (
            patch(
                "benchmarks.giovannitti_noisy_families.noise_values",
                side_effect=AssertionError("decode forbidden"),
            ),
            patch(
                "benchmarks.frontier_giovannitti_backlash.load_speed",
                side_effect=AssertionError("decode forbidden"),
            ),
            patch(
                "benchmarks.frontier_giovannitti_backlash.parse_notebook",
                side_effect=AssertionError("notebook read forbidden"),
            ),
            patch(
                "benchmarks.giovannitti_noisy_families.run",
                side_effect=AssertionError("science forbidden"),
            ),
            patch(
                "benchmarks.frontier_giovannitti_backlash.model",
                side_effect=AssertionError("DAG replay forbidden"),
            ),
        ):
            h = render_local_giovannitti_noise(load_giovannitti_noise_projection(*args))
            self.assertEqual(
                h, render_local_giovannitti_noise(load_giovannitti_noise_projection(*args))
            )
        for token in (
            "16与17",
            "14份不同残差数组",
            "13个正比例族",
            "1.5倍",
            "rand()-0.5",
            "1.780–1.818",
            "1.777–1.853",
            "144060",
            "900",
            "0.155320",
            "0.154166",
            "0.154656",
            "0.119575",
            "0.170404",
            "0.510377",
            "7/27",
            "7/18/27",
            "450/450",
            "无真值带噪背隙标签",
            "不打开工作簿",
        ):
            self.assertIn(token, h)
        for token in (
            SOURCE,
            RESULT,
            "<script",
            "<svg",
            "<img",
            "base64,",
            ".xlsx",
            ".ipynb",
            ".zip",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(
        SOURCE and RESULT, "operator-local exact author source and result required"
    )
    def test_tamper_and_source_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "result.json"
            raw = Path(RESULT).read_bytes()
            p.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "aggregate differs"):
                load_giovannitti_noise_projection(p, RESULT_SHA, SOURCE, MANIFEST, CAT)
            p.unlink()
            p.symlink_to(Path(RESULT).absolute())
            with self.assertRaises(ValueError):
                load_giovannitti_noise_projection(p, RESULT_SHA, SOURCE, MANIFEST, CAT)
            alias = Path(tmp) / "alias"
            alias.symlink_to(Path(SOURCE).absolute(), target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "unlinked author"):
                load_giovannitti_noise_projection(RESULT, RESULT_SHA, alias, MANIFEST, CAT)
            dest = Path(tmp) / "local-copy"
            # Local authorized repo only; no checkout scripts or network.
            subprocess.run(
                ["git", "clone", "--shared", "--no-checkout", SOURCE, str(dest)],
                check=True,
                capture_output=True,
            )
            paths = list(witness.METADATA) + [p[0] for p in witness.ARCHIVES.values()]
            for name in paths:
                f = dest / name
                f.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(SOURCE) / name, f)
            # No decode when preflight complete, root correct before mutations.
            load_giovannitti_noise_projection(RESULT, RESULT_SHA, dest, MANIFEST, CAT)
            for name in (
                "LICENSE",
                witness.prior.BOOK,
                witness.prior.NB,
                witness.ARCHIVES["16"][0],
            ):
                f = dest / name
                data = f.read_bytes()
                f.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                with self.assertRaisesRegex(ValueError, "exact file bytes differ"):
                    load_giovannitti_noise_projection(RESULT, RESULT_SHA, dest, MANIFEST, CAT)
                f.write_bytes(data)
            f = dest / witness.ARCHIVES["17"][0]
            f.unlink()
            with self.assertRaisesRegex(ValueError, "tree/path/size differs"):
                load_giovannitti_noise_projection(RESULT, RESULT_SHA, dest, MANIFEST, CAT)
            f.symlink_to(Path(SOURCE) / witness.ARCHIVES["17"][0])
            with self.assertRaisesRegex(ValueError, "tree/path/size differs"):
                load_giovannitti_noise_projection(RESULT, RESULT_SHA, dest, MANIFEST, CAT)
            # Change only temp clone HEAD to a locally created empty commit.
            wrong = Path(tmp) / "wrong"
            wrong.mkdir()
            subprocess.run(["git", "init", "-q", str(wrong)], check=True, capture_output=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(wrong),
                    "-c",
                    "user.name=fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "commit",
                    "--allow-empty",
                    "-m",
                    "unrelated",
                ],
                check=True,
                capture_output=True,
            )
            with self.assertRaisesRegex(ValueError, "commit/tree differs"):
                load_giovannitti_noise_projection(RESULT, RESULT_SHA, wrong, MANIFEST, CAT)


if __name__ == "__main__":
    unittest.main()
