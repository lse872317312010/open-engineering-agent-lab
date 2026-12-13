"""Checks on the CLI, offline report attachment, second build and evidence retrieval."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from compare_backend import check_native
from native_store import read_request, supplement, write_verified
from offline_fields import embed
from period_scope import HERE, digest
from run_case import ATTACH, preserve, render, reviewed_case


class PortableEvidence(unittest.TestCase):
    def test_truncated_or_changed_transfer_leaves_target_absent(self):
        data = b"verified bytes"
        meta = dict(bytes=len(data), sha256=digest(data))
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "answers/a.ans.gz"
            for raw in (data[:-1], data + b"x", data.upper()):
                with self.assertRaises(ValueError):
                    write_verified(io.BytesIO(raw), dst, meta)
                self.assertFalse(dst.exists())
            write_verified(io.BytesIO(data), dst, meta)
            self.assertEqual(dst.read_bytes(), data)
            with self.assertRaises(FileExistsError):
                write_verified(io.BytesIO(data), dst, meta)

    def test_restore_only_missing_files_and_stop_on_changes(self):
        data = b"raw"
        rec = dict(bytes=len(data), sha256=digest(data))
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "original"
            dst = Path(tmp) / "result"
            src.mkdir()
            (src / "field").write_bytes(data)
            supplement(dst, {"field": rec}, "", src)
            (src / "field").unlink()
            supplement(dst, {"field": rec}, "", src)
            self.assertEqual((dst / "field").read_bytes(), data)
            (dst / "field").write_bytes(b"x")
            for name in ("field", "../field", "/absolute"):
                with self.assertRaises(ValueError):
                    supplement(dst, {name: rec}, "", src)
            self.assertEqual((dst / "field").read_bytes(), b"x")

    def test_input_never_chooses_one_of_two_conflicting_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "input.json"
            for bad in ['{"grid":1,"grid":0}', '{"step_deg":NaN}', '{"end_deg":Infinity}']:
                f.write_text(bad)
                with self.assertRaises(ValueError):
                    read_request(f)
            f.write_text('{"grid":0}')
            self.assertEqual(read_request(f), {"grid": 0})

    def test_repeat_output_must_be_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "view.json"
            preserve(target, b"data")
            preserve(target, b"data")
            with self.assertRaises(ValueError):
                preserve(target, b"other")
            self.assertEqual(target.read_bytes(), b"data")

    def test_resume_after_writing_only_one_review_output(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("run_case.reconstruct", return_value=({"x": 1}, [])),
            patch("run_case.curve_csv", return_value=b"columns"),
        ):
            folder = Path(tmp)
            csv = folder / "curves.csv"
            report = folder / "report.json"
            for left, right in ((csv, report), (report, csv)):
                left.write_bytes(b"unexpected")
                with self.assertRaisesRegex(ValueError, "output differs"):
                    reviewed_case(folder, {}, None)
                self.assertFalse(right.exists())
                self.assertEqual(left.read_bytes(), b"unexpected")
                left.write_bytes(b"columns" if left == csv else b'{\n  "x": 1\n}\n')
                self.assertEqual(reviewed_case(folder, {}, None), {"x": 1})
                self.assertTrue(right.exists())
                left.unlink()
                right.unlink()

    def test_registered_offline_fields_are_a_separate_nine_file_bundle(self):
        fields = {f"g{g}-{n:03d}": "AQID" for g in range(3) for n in (0, 30, 360)}
        stored = embed(ATTACH, fields)
        self.assertEqual(stored.count(ATTACH.encode()), 1)
        self.assertEqual(stored.count(b"AQID"), 9)
        with self.assertRaises(ValueError):
            embed(stored.decode(), fields)
        with self.assertRaises(ValueError):
            embed(ATTACH, {**fields, "g0-000": "</script>"})
        fields.pop("g0-000")
        with self.assertRaises(ValueError):
            embed(ATTACH, fields)

    def test_attachment_requires_exactly_one_slot(self):
        for bad in ("", ATTACH + ATTACH):
            with self.assertRaises(ValueError):
                render(bad, "{}")
        self.assertIn(b">{}</script>", render(ATTACH, "{}"))

    def test_other_build_comparison_reports_binary_differences_and_rejects_drift(self):
        r = dict(
            key="g0-000",
            grid=0,
            angle_deg=0,
            nodes=10,
            elements=15,
            solution="a",
            stress_nm=0.1,
            gap_nm=0.11,
            domain_j=4.0,
            band_j=0.6,
        )
        self.assertEqual(check_native([r], [r])["identical_answers"], 1)
        self.assertEqual(check_native([dict(r, solution="b")], [r])["identical_answers"], 0)
        for k, v in (
            ("band_j", 1.0),
            ("grid", 1),
            ("stress_nm", 0.12),
            ("gap_nm", 0.4),
            ("angle_deg", 90),
        ):
            with self.assertRaises(ValueError):
                check_native([dict(r, **{k: v})], [r])

    @unittest.skipUnless((HERE / "fingerprints.json").exists(), "requires release kit")
    def test_kit_has_local_runner_no_private_trials_or_executable(self):
        from kit_period import entries

        files = entries()
        stem = "experiments/hu_period_work/"
        self.assertTrue(
            {stem + f for f in ["run_case.py", "workbench.html", "models.zip"]} <= files.keys()
        )
        self.assertIn("request.json", files)
        self.assertNotIn(stem + "hu-period-work.zip", files)
        self.assertEqual(files[stem + "workbench.html"].count(ATTACH.encode()), 1)
        self.assertFalse(
            any(k.endswith((".ans", ".gz", ".exe", "femmcli", "period-view.json")) for k in files)
        )
