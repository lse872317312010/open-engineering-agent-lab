"""Liu moving-epoch source and numerical guards; no optional numerical dependency."""

import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock, skipUnless

import numpy as np

from benchmarks import liu_mdz_moving_epoch as b


class LiuMovingEpochTests(TestCase):
    def test_reference_and_rank(self):
        params = (b.R, b.LD, b.LQ, b.FLUX)
        dt = b.TS / 3
        A, c = b.affine([2.0, 3.0], 0.0, dt, 0.0, params)
        e = np.exp(-b.R * dt / np.array([b.LD, b.LQ]))
        np.testing.assert_allclose(A, np.diag(e), rtol=1e-13, atol=1e-13)
        np.testing.assert_allclose(c, (1 - e) / b.R * np.array([2.0, 3.0]), atol=1e-13)
        x, cond = b.reconstruct([(np.array([1.0, 0.0]), 2.0), (np.array([0.0, 1.0]), -3.0)])
        np.testing.assert_array_equal(x, [2.0, -3.0])
        self.assertEqual(cond, 1.0)
        for observations in (
            [(np.ones(2), 1.0)] * 2,
            [(np.ones(2), 1.0)],
            [(np.array([math.nan, 0.0]), 1.0), (np.ones(2), 1.0)],
        ):
            with self.assertRaises(ValueError):
                b.reconstruct(observations)
        with self.assertRaises(ValueError):
            b.affine([0.0, 0.0], 0.0, -dt, 0.0, params)

    def test_actual_native_short(self):
        lifted = b.run_case(150, "IDCS", "lifted", count=24)
        mixed = b.run_case(150, "IDCS", "mixed", count=24)
        held = b.run_case(150, "RACS", "hold_omitted", count=24)
        self.assertEqual(lifted["completed"], 24)
        self.assertLess(lifted["max_native_independent_A"], 1e-10)
        self.assertLess(lifted["max_stationary_dwell_mean_error_V"], 1e-10)
        self.assertLess(lifted["reconstruction_rms_A"], 1e-10)
        self.assertGreater(mixed["reconstruction_rms_A"], 0.01)
        self.assertGreater(held["omitted_cycles"], 0)
        self.assertGreater(held["omitted_epoch_rms_A"], 0.01)
        self.assertLess(held["measured_epoch_rms_A"], 1e-10)
        self.assertGreater(held["max_same_dq_rotating_pair_debt_pu"], 0.0)
        self.assertLess(held["max_frozen_pair_debt_pu"], 1e-12)
        self.assertEqual(b.run_case(1000, "IDCS", "lifted", bus=48.0)["completed"], 0)

    def test_source_guard(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.pdf"
            p.write_bytes(b"not source")
            with self.assertRaises(ValueError):
                b.source_core(p)

    def test_output_guard(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            p = d / "result.json"
            p.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                b.publish(p, p)
            self.assertEqual(p.read_bytes(), b"keep")
            link = d / "link"
            link.symlink_to(d / "absent")
            with self.assertRaises(FileExistsError):
                b.publish(p, link)
            parent = d / "parent"
            parent.symlink_to(d, target_is_directory=True)
            with self.assertRaises(OSError):
                b.publish(p, parent / "else.json")
            with mock.patch.object(b, "run", side_effect=ValueError("failure")):
                with self.assertRaises(ValueError):
                    b.publish(p, d / "failed.json")
            self.assertFalse((d / "failed.json").exists())
            self.assertFalse(list(d.glob(".liu-mdz-moving-stage-*")))
            with mock.patch.object(b, "run", return_value={"scope": "conditional"}):
                b.publish(p, d / "new.json")
            self.assertEqual(json.loads((d / "new.json").read_bytes()), {"scope": "conditional"})

    @skipUnless(os.environ.get("OEAL_LIU_MOVING_PDF"), "operator-local exact VOR required")
    def test_local_exact_source(self):
        b.source_core(os.environ["OEAL_LIU_MOVING_PDF"])

    @skipUnless(os.environ.get("OEAL_LIU_MOVING_RESULT"), "operator-local exact result required")
    def test_local_full_aggregate(self):
        path = Path(os.environ["OEAL_LIU_MOVING_RESULT"])
        raw = path.read_bytes()
        self.assertEqual(
            b.sha(raw), "72169a715fb9628069b7feee9cab9ca34ee8e5f84ca0ede4486cc545ccad419f"
        )
        data = json.loads(raw)
        self.assertEqual(data["source_pdf_sha256"], b.PDF_SHA)
        self.assertEqual(data["code_sha256"], b.sha(Path(b.__file__).read_bytes()))
        self.assertEqual(data["core_sha256"], b.CORE)
        self.assertEqual(len(data["cases"]), 21)
        self.assertFalse(data["scientific_acceptance"])
        self.assertFalse(data["independent_hardware"])
        self.assertEqual(data["cases"][-1]["completed"], 0)
        self.assertTrue(all(v["max_native_independent_A"] < 1e-8 for v in data["cases"][:-1]))
        self.assertTrue(
            all(v["max_stationary_dwell_mean_error_V"] < 1e-8 for v in data["cases"][:-1])
        )
