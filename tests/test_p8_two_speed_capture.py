"""Exercise signed speed, resistance correction and capture qualification."""

import csv
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks"))
from p8_fit_external import file_hash  # noqa: E402
from p8_reduce_two_speed_capture import FIELDS, run_capture, write_json  # noqa: E402


class TwoSpeedCaptureTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.capture = self.root / "capture.csv"
        self.metadata = self.root / "metadata.json"
        self.protocol = self.root / "protocol.json"
        write_json(self.metadata, {
            "source_software": "fixture", "source_version": "1", "model_id": "motor",
            "pole_pairs": 2, "dq_convention": "motulator_peak_d_plus_jq", "phase_sequence": "abc",
            "temperature_c": 25, "domain": "two fixture points", "reference_kind": "synthetic",
            "acquisition_id": "fixture-01", "window_definition": "steady means",
            "angle_reference": "fixture rotor d axis", "voltage_basis": "fixture terminal voltage",
            "resistance_basis": "fixture per-window resistance", "torque_basis": "fixture torque",
            "torque_convention": "electromagnetic_total_Nm",
        })
        self.config = {
            "targets_current_dq_a": {"a": [-2, 4], "b": [1, -3]},
            "limits": {"min_speed_separation_rpm": 150, "max_current_mismatch_a": 0.08,
                       "max_target_current_error_a": 0.08, "max_temperature_mismatch_c": 0.8,
                       "max_temperature_deviation_c": 1.5, "max_flux_instrument_bound_wb": 0.002,
                       "max_torque_mismatch_nm": 0.3},
            "instrument_error_per_window": {"voltage_v": 0.01, "current_a": 0.005,
                                            "speed_rpm": 0.1, "temperature_c": 0.1,
                                            "phase_resistance_ohm": 0.002, "torque_nm": 0.02},
        }

    def write_capture(self, *, drift=0, include_torque=True):
        with self.capture.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            columns = ("point_id", "window_id", *FIELDS)
            writer.writerow((*columns, "torque_Nm") if include_torque else columns)
            for key, current, flux, torque, sign in (
                ("a", -2 + 4j, 0.41 + 0.23j, 4.2, 1),
                ("b", 1 - 3j, 0.54 - 0.3j, -6.3, -1),
            ):
                for window, rpm, resistance, temp in (
                    ("1", 800 * sign, 0.65, 25),
                    ("2", 380 * sign, 0.64, 25.1 + (drift if key == "a" else 0)),
                ):
                    omega = rpm * 4 * math.pi / 60
                    voltage = resistance * current + 1j * omega * flux + (1.2 - 0.5j)
                    row = (key, key + window, current.real, current.imag, voltage.real,
                           voltage.imag, rpm, temp, resistance)
                    writer.writerow((*row, torque) if include_torque else row)
        self.config["capture_csv_sha256"] = file_hash(self.capture)
        self.config["capture_metadata_sha256"] = file_hash(self.metadata)
        write_json(self.protocol, self.config)

    def run_reduction(self, name):
        return run_capture(self.capture, self.metadata, self.protocol, self.root / name)

    def test_rotating_in_both_directions_cancels_a_common_voltage_offset(self):
        self.write_capture()
        report = self.run_reduction("valid")
        self.assertTrue(report["passed"])
        self.assertEqual(report["pairs"]["b"]["speed_rpm"], [-800, -380])
        reference = self.root / "valid/reference.npz"
        with np.load(reference, allow_pickle=False) as result:
            np.testing.assert_allclose(result["psi_s_dq"], [0.41 + 0.23j, 0.54 - 0.3j], atol=1e-14)
            np.testing.assert_array_equal(result["torque_total_nm"], [4.2, -6.3])
            metadata = json.loads(str(result["manifest_json"]))["metadata"]
        self.assertEqual(metadata["acquisition_csv_sha256"], file_hash(self.capture))
        self.assertEqual(metadata["instrument_error_bounds"],
                         report["reference_instrument_error_bounds"])
        self.assertGreater(metadata["instrument_error_bounds"]["flux_wb"], 0)
        self.run_reduction("replay")
        self.assertEqual(reference.read_bytes(), (self.root / "replay/reference.npz").read_bytes())

    def test_temperature_drift_blocks_the_whole_export_and_preserves_pair_checks(self):
        self.write_capture(drift=2)
        report = self.run_reduction("rejected")
        self.assertFalse(report["passed"])
        self.assertFalse(report["pairs"]["a"]["checks"]["temperature_match"])
        self.assertEqual(report["qualified_points"], 1)
        artifacts = [path.name for path in (self.root / "rejected").iterdir()]
        self.assertEqual(artifacts, ["summary.json"])

    def test_flux_only_input_never_supplies_torque_and_frozen_targets_are_required(self):
        self.write_capture(include_torque=False)
        report = self.run_reduction("flux")
        self.assertFalse(report["source_torque_included"])
        with np.load(self.root / "flux/reference.npz", allow_pickle=False) as result:
            self.assertNotIn("torque_total_nm", result)
        self.config["targets_current_dq_a"].pop("b")
        write_json(self.protocol, self.config)
        with self.assertRaisesRegex(ValueError, "frozen current targets"):
            self.run_reduction("bad-roster")
        self.capture.write_bytes(self.capture.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "frozen capture protocol"):
            self.run_reduction("bad-hash")
