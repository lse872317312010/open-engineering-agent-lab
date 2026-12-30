"""Source-specific carrier/phase timing, native and private output checks."""

import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock, skipUnless

from benchmarks import sun_hfi_carrier_loop as b


class SunHFITests(TestCase):
    def test_static_and_compiler(self):
        r = b.static_audit()
        self.assertEqual(r["conditions"], 1083)
        self.assertLess(r["max_independent_A"], 1e-14)
        for key in ("aligned_A", "anti_aligned_A", "quadrature_A", "nonsalient_A"):
            self.assertLess(abs(r[key]), 1e-14)
        self.assertGreater(b.ideal_detector(0.5, 0.01)[0], 0.0)
        self.assertLess(b.ideal_detector(0.5, -0.01)[0], 0.0)
        self.assertAlmostEqual(b.SLOPE, 0.07325521980060731)
        model = b.detector_compiler()
        result = model.step(
            dict(ia=1.0, ib=3.0, pa=-1.0, pb=1.0, ha=-1.0, hb=0.0, sgn=1.0, sn=1.0, cs=0.0)
        )["outputs"]
        self.assertEqual(
            [result[k] for k in ("hfa", "hfb", "lfa", "lfb", "dca", "dcb", "eps")],
            [1.0, 1.0, 0.0, 2.0, 2.0, 1.0, 2.0],
        )

    def test_native_short_guards(self):
        aligned = b.run_case(b.CASES[0], count=160)
        inverted = b.run_case(b.CASES[4], count=160)
        opposed = b.run_case(b.CASES[5], count=160)
        for q in (aligned, inverted, opposed):
            self.assertEqual(q["completed"], 160)
            self.assertIsNone(q["rejected"])
            self.assertLess(q["max_native_exact_A"], 1e-8)
            self.assertLess(q["max_compiled_detector_A"], 1e-10)
            self.assertLess(q["max_total_voltage_V"], 70 / math.sqrt(3))
        self.assertGreater(inverted["tail_angle_RMS_deg"], aligned["tail_angle_RMS_deg"])
        self.assertEqual(inverted["tail_angle_RMS_deg"], opposed["tail_angle_RMS_deg"])
        for c in b.CASES[-3:]:
            self.assertEqual(b.run_case(c)["completed"], 0)

    def test_bad_source_output(self):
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
            parent = Path(tmp) / "dir"
            parent.symlink_to(tmp, target_is_directory=True)
            with self.assertRaises(OSError):
                b.publish(p, parent / "result")
            with mock.patch.object(b, "run", side_effect=ValueError("test")):
                with self.assertRaises(ValueError):
                    b.publish(p, Path(tmp) / "failed")
            self.assertFalse((Path(tmp) / "failed").exists())
            self.assertFalse(list(Path(tmp).glob(".sun-hfi-stage-*")))
            with mock.patch.object(b, "run", return_value={"scope": "conditional"}):
                b.publish(p, Path(tmp) / "new")
            self.assertEqual(json.loads((Path(tmp) / "new").read_bytes()), {"scope": "conditional"})

    @skipUnless(os.getenv("OEAL_SUN_HFI_PDF"), "exact operator-local source required")
    def test_actual_source(self):
        p = Path(os.environ["OEAL_SUN_HFI_PDF"])
        before = b.sha(p.read_bytes())
        b.source_core(p)
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "bad.pdf"
            body = bytearray(p.read_bytes())
            body[-10] ^= 1
            copy.write_bytes(body)
            with self.assertRaises(ValueError):
                b.source_core(copy)
        self.assertEqual(b.sha(p.read_bytes()), before)

    @skipUnless(os.getenv("OEAL_SUN_HFI_RESULT"), "exact operator-local result required")
    def test_actual_full_result(self):
        raw = Path(os.environ["OEAL_SUN_HFI_RESULT"]).read_bytes()
        self.assertEqual(
            b.sha(raw), "16589ccf689fbcebb1d52277fed4b240c52e4e044ac6bf01b9db1aa238323479"
        )
        r = json.loads(raw)
        self.assertEqual(r["source_pdf_sha256"], b.PDF_SHA)
        self.assertEqual(r["code_sha256"], b.sha(Path(b.__file__).read_bytes()))
        self.assertEqual(r["core_sha256"], b.CORE)
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
        self.assertEqual(len(r["cases"]), 13)
        self.assertTrue(
            all(q["completed"] == 2500 and q["rejected"] is None for q in r["cases"][:10])
        )
        self.assertTrue(all(q["completed"] == 0 for q in r["cases"][10:]))
