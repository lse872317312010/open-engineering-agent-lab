"""Source-guard, actual native smoke, and output negatives."""

import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock, skipUnless

from benchmarks import wang_iasmo_sampled as b


class WangIASMOTests(TestCase):
    def test_local_linearization_guard(self):
        for name in ("normal", "weak", "fast"):
            r = b.linear_guard(b.GAINS[name])
            self.assertTrue(r["admitted"])
            self.assertLess(r["continuous_max_real_per_s"], 0.0)
            self.assertLess(r["independent_root_difference_per_s"], 1e-8)
        for name in ("too_high_z", "too_high_k"):
            r = b.linear_guard(b.GAINS[name])
            self.assertFalse(r["admitted"])
            self.assertLess(r["continuous_max_real_per_s"], 0.0)
            self.assertGreater(r["explicit_euler_radius"], 1.0)
        with self.assertRaises(ValueError):
            b.linear_guard((1.0, 1.0, -1.0))

    def test_native_and_compiler(self):
        r = b.run_case(b.CASES[4], count=90, warm=30)
        self.assertEqual(r["completed"], 90)
        self.assertIsNone(r["rejected"])
        self.assertLess(r["max_native_exact_A"], 1e-8)
        self.assertLess(r["max_compiled_observer_current_A"], 1e-10)
        self.assertLess(r["max_compiled_observer_integral_As"], 1e-10)
        self.assertLess(r["max_compiled_observer_adapt_V"], 1e-10)
        self.assertTrue(math.isfinite(r["angle_rms_rad"]))
        self.assertEqual(b.run_case(b.CASES[-1])["completed"], 0)
        self.assertEqual(b.run_case(b.CASES[13])["completed"], 0)

    def test_bad_source_and_output(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                b.source_core(p)
            with self.assertRaises(FileExistsError):
                b.publish(p, p)
            self.assertEqual(p.read_bytes(), b"wrong")
            link = Path(tmp) / "link"
            link.symlink_to(Path(tmp) / "missing")
            with self.assertRaises(FileExistsError):
                b.publish(p, link)
            directory = Path(tmp) / "dir"
            directory.symlink_to(tmp, target_is_directory=True)
            with self.assertRaises(OSError):
                b.publish(p, directory / "out")
            with mock.patch.object(b, "run", side_effect=ValueError("test")):
                with self.assertRaises(ValueError):
                    b.publish(p, Path(tmp) / "out")
            self.assertFalse((Path(tmp) / "out").exists())
            self.assertFalse(list(Path(tmp).glob(".wang-iasmo-stage-*")))
            with mock.patch.object(b, "run", return_value={"scope": "conditional"}):
                b.publish(p, Path(tmp) / "new")
            self.assertEqual(json.loads((Path(tmp) / "new").read_bytes()), {"scope": "conditional"})

    @skipUnless(os.getenv("OEAL_WANG_IASMO_PDF"), "operator-local source required")
    def test_source_actual(self):
        src = Path(os.environ["OEAL_WANG_IASMO_PDF"])
        before = b.sha(src.read_bytes())
        table = b.source_core(src)
        self.assertEqual(table["execution_us"], [6.12, 101.61, 61.26])
        with TemporaryDirectory() as tmp:
            copied = Path(tmp) / "copied.pdf"
            body = bytearray(src.read_bytes())
            body[-10] ^= 1
            copied.write_bytes(body)
            with self.assertRaises(ValueError):
                b.source_core(copied)
        self.assertEqual(b.sha(src.read_bytes()), before)

    @skipUnless(os.getenv("OEAL_WANG_IASMO_RESULT"), "operator-local result required")
    def test_result_actual(self):
        raw = Path(os.environ["OEAL_WANG_IASMO_RESULT"]).read_bytes()
        self.assertEqual(
            b.sha(raw), "fd7670839db6240f9e5dbd087bbe9844a98be1de768493ea273315ddcdfdf717"
        )
        r = json.loads(raw)
        self.assertEqual(r["source_pdf_sha256"], b.PDF_SHA)
        self.assertEqual(r["core_sha256"], b.CORE)
        self.assertEqual(r["code_sha256"], b.sha(Path(b.__file__).read_bytes()))
        self.assertEqual(len(r["cases"]), len(b.CASES))
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
