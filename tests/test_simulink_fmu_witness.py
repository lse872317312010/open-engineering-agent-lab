"""Acceptance-boundary tests using synthetic CSVs, not evidence of a host run."""

import contextlib
import csv
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pulse", ROOT / "experiments/simulink-fmu/pulse.py")
pulse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pulse)


class SimulinkWitnessAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bundle = Path(self.tmp.name) / "input"
        self.out = Path(self.tmp.name) / "output"
        self.bundle.mkdir()
        self.out.mkdir()
        archive = self.bundle / pulse.FMU_NAME
        archive.write_bytes(b"synthetic archive for hash-boundary tests only")
        pulse.write_json(self.bundle / "fmu-build.json", {
            "fmu_sha256": pulse.sha256(archive), "code_commit": "synthetic-test",
        })
        pulse.write_json(self.bundle / "fixture.json", pulse.FIXTURE)
        self.runtime = {"arch": "glnxa64", "release": "2026a", "simulation_warning_counts": [0, 0]}
        pulse.write_json(self.out / "simulink.json", self.runtime)
        # These rows exercise the validator only; the simple ramp is not a plant model.
        for suffix, delay in (("", 0), ("-delayed", 10)):
            rows = [[i * 5e-6, float(10 + delay <= i < 50 + delay), 0.,
                     max(0, i - 10 - delay) * 0.00618750676163786, 0.]
                    for i in range(301)]
            self.write_csv(self.bundle / f"fmpy{suffix}.csv", rows)
            self.write_csv(self.out / f"simulink{suffix}.csv", rows)

    @staticmethod
    def write_csv(path, rows):
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(pulse.FIELDS)
            writer.writerows(rows)

    def rows(self, path):
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.reader(stream)
            next(reader)
            return [list(map(float, row)) for row in reader]

    def compare(self):
        with contextlib.redirect_stdout(io.StringIO()):
            pulse.compare(self.bundle, self.out)

    def test_valid_validator_fixture(self):
        self.compare()
        report = json.loads((self.out / "parity.json").read_text(encoding="utf-8"))
        self.assertTrue(report["passed"])
        self.assertEqual(report["git_sha"], "synthetic-test")
        self.assertEqual(report["host_state_tolerance"], 1e-8)
        self.assertTrue(all(v == 0 for errors in report["max_errors"].values()
                            for v in errors.values()))

    def test_wrong_fmu_bytes_rejected(self):
        (self.bundle / pulse.FMU_NAME).write_bytes(b"changed FMU")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            pulse.verify(self.bundle)

    def test_changed_clock_rejected(self):
        fixture = dict(pulse.FIXTURE, dt_s=10e-6)
        pulse.write_json(self.bundle / "fixture.json", fixture)
        with self.assertRaisesRegex(ValueError, "frozen pulse and clock"):
            pulse.verify(self.bundle)

    def test_incompatible_runtime_rejected(self):
        for runtime in ({"arch": "win64", "release": "2026a"},
                        {"arch": "glnxa64", "release": "2025b"}):
            with self.subTest(runtime=runtime):
                pulse.write_json(self.out / "simulink.json", runtime)
                with self.assertRaisesRegex(ValueError, "unexpected MATLAB runtime"):
                    self.compare()

    def test_malformed_and_shifted_traces_rejected(self):
        path = self.out / "simulink.csv"
        original = self.rows(path)
        for column, value, expected in ((0, 105e-6, "timestamp"), (1, 0., "voltage edge"),
                                        (2, float("nan"), "invalid data"),
                                        (3, float("inf"), "invalid data")):
            with self.subTest(column=column, value=value):
                rows = [row[:] for row in original]
                rows[20][column] = value
                self.write_csv(path, rows)
                with self.assertRaisesRegex(ValueError, expected):
                    self.compare()
        self.write_csv(path, original[:-1])
        with self.assertRaisesRegex(ValueError, "wrong row count"):
            self.compare()
        rows = [row[:] for row in original]
        rows[20].append(0.)
        self.write_csv(path, rows)
        with self.assertRaisesRegex(ValueError, "invalid data"):
            self.compare()

    def test_late_state_error_rejected_without_time_alignment(self):
        path = self.out / "simulink.csv"
        rows = self.rows(path)
        rows[250][3] += 1e-6
        self.write_csv(path, rows)
        with self.assertRaisesRegex(ValueError, "parity failed"):
            self.compare()
        report = json.loads((self.out / "parity.json").read_text(encoding="utf-8"))
        self.assertIs(report["passed"], False)

    def test_delayed_trace_cannot_replace_aligned_trace(self):
        (self.out / "simulink.csv").write_bytes((self.out / "simulink-delayed.csv").read_bytes())
        with self.assertRaisesRegex(ValueError, "voltage edge"):
            self.compare()

    def test_common_mode_bad_phase_cannot_pass_parity(self):
        # Two matching but wrong hosts must still fail the independent pulse witness.
        for path in (self.bundle / "fmpy.csv", self.out / "simulink.csv"):
            rows = self.rows(path)
            rows[20][3] = 0.
            self.write_csv(path, rows)
        with self.assertRaisesRegex(ValueError, "pulse phase witness failed"):
            self.compare()

    def test_fixture_producer_never_runs_a_host(self):
        source = Path(self.tmp.name) / "build-source"
        target = Path(self.tmp.name) / "new-fixture"
        source.mkdir()
        archive = source / pulse.FMU_NAME
        archive.write_bytes(b"fixture-only synthetic FMU")
        metadata = {"fmu_sha256": pulse.sha256(archive), "code_commit": "synthetic-test"}
        producer = SimpleNamespace(OUT=source, build=lambda: (source, metadata))
        with patch.dict(sys.modules, validate_joint_fmi=producer), patch.object(
            pulse, "open_trace", side_effect=AssertionError("unexpected open host call")
        ):
            pulse.build_fixture(target)
        self.assertEqual(
            {p.name for p in target.iterdir()}, {pulse.FMU_NAME, "fixture.json", "fmu-build.json"},
        )
        self.assertEqual(pulse.verify(target, "synthetic-test"), metadata)
        with self.assertRaisesRegex(ValueError, "another source checkout"):
            pulse.verify(target, "another-sha")

    def test_matlab_witness_does_not_require_fmpy_output(self):
        for filename in ("fmpy.csv", "fmpy-delayed.csv"):
            (self.bundle / filename).unlink()
        receipt = pulse.record_host(self.bundle, self.out, "simulink")
        self.assertIs(receipt["passed"], True)
        path = self.out / "parity.json"
        pulse.write_json(path, {"passed": True})  # A previous result is not evidence for this run.
        with self.assertRaises(FileNotFoundError):
            self.compare()
        self.assertIs(json.loads(path.read_text(encoding="utf-8"))["passed"], False)
        self.assertIs(receipt["passed"], True)

    def test_open_failure_clears_previous_receipt_before_import(self):
        receipt = self.out / "fmpy-witness.json"
        pulse.write_json(receipt, {"passed": True})
        (self.bundle / pulse.FMU_NAME).write_bytes(b"corrupted after a previous pass")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            pulse.run_open(self.bundle, self.out)
        self.assertIs(json.loads(receipt.read_text(encoding="utf-8"))["passed"], False)

    def test_archive_requires_explicit_integer_zero_warning_counts(self):
        path = self.out / "simulink.json"
        for warnings in (None, [], [0], [0, 1], [False, False], [0.0, 0.0]):
            runtime = dict(self.runtime)
            if warnings is None:
                del runtime["simulation_warning_counts"]
            else:
                runtime["simulation_warning_counts"] = warnings
            with self.subTest(warnings=warnings):
                pulse.write_json(path, runtime)
                with self.assertRaisesRegex(ValueError, "zero warnings"):
                    pulse.record_host(self.bundle, self.out, "simulink")
                receipt = self.out / "simulink-witness.json"
                self.assertIs(json.loads(receipt.read_text(encoding="utf-8"))["passed"], False)

    def test_duplicate_warning_counts_cannot_hide_a_diagnostic(self):
        path = self.out / "simulink.json"
        clean = path.read_text(encoding="utf-8")
        path.write_text('{"simulation_warning_counts":[1,0],' + clean[1:], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pulse.record_host(self.bundle, self.out, "simulink")
        receipt = self.out / "simulink-witness.json"
        self.assertIs(json.loads(receipt.read_text(encoding="utf-8"))["passed"], False)

    def test_split_parity_rejects_ambiguous_nested_payload_digest(self):
        pulse.record_host(self.bundle, self.bundle, "fmpy")
        pulse.record_host(self.bundle, self.out, "simulink")
        path = self.bundle / "fmpy-witness.json"
        clean = path.read_text(encoding="utf-8")
        marker = '"payload_sha256": {'
        self.assertEqual(clean.count(marker), 1)
        path.write_text(clean.replace(marker, marker + '"fmpy.csv":"stale",'), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            with contextlib.redirect_stdout(io.StringIO()):
                pulse.compare(self.bundle, self.out, fmpy_dir=self.bundle)
        report = self.out / "parity.json"
        self.assertIs(json.loads(report.read_text(encoding="utf-8"))["passed"], False)

    def test_split_parity_rechecks_host_receipts(self):
        fmpy = Path(self.tmp.name) / "open"
        fmpy.mkdir()
        for path in self.bundle.glob("fmpy*.csv"):
            path.rename(fmpy / path.name)
        pulse.record_host(self.bundle, fmpy, "fmpy")
        pulse.record_host(self.bundle, self.out, "simulink")
        with contextlib.redirect_stdout(io.StringIO()):
            pulse.compare(self.bundle, self.out, fmpy_dir=fmpy)
        path = fmpy / "fmpy.csv"
        rows = self.rows(path)
        rows[250][4] += 1e-10  # Within numeric tolerance, but not the raw host receipt.
        self.write_csv(path, rows)
        with self.assertRaisesRegex(ValueError, "host receipt"):
            pulse.compare(self.bundle, self.out, fmpy_dir=fmpy)


if __name__ == "__main__":
    unittest.main()
