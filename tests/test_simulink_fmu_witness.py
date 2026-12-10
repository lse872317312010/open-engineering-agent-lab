"""Acceptance-boundary tests using synthetic CSVs, not evidence of a host run."""

import contextlib
import csv
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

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
        pulse.write_json(self.out / "simulink.json", {"arch": "glnxa64", "release": "2026a"})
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


if __name__ == "__main__":
    unittest.main()
