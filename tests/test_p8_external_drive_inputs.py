"""Check external drive's model identity, validation budget and domain inputs."""
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

BENCHMARKS = Path(__file__).parents[1] / "benchmarks"
sys.path.insert(0, str(BENCHMARKS))
spec = importlib.util.spec_from_file_location(
    "p8_run_external_drive", BENCHMARKS / "p8_run_external_drive.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ExternalDriveInputsTest(unittest.TestCase):
    def test_fit_hash_and_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            hashes = {}
            for name in ("flux", "current"):
                path = folder / f"{name}-model.npz"
                path.write_bytes(name.encode())
                hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            summary = {"model_sha256": hashes, "nominal": {"pole_pairs": 2},
                       "results": {"validation": {"flux_error_wb": {"rmse": 0.1},
                                                  "current_error_a": {"rmse": 0.2}}}}
            (folder / "summary.json").write_text(json.dumps(summary))
            cfg = {"max_validation_flux_rmse_wb": 0.1, "max_validation_current_rmse_a": 0.2}
            self.assertEqual(module.validate_fit(folder, cfg)[2], 2)
            cfg["max_validation_flux_rmse_wb"] = 0.09
            with self.assertRaises(ValueError):
                module.validate_fit(folder, cfg)
            cfg["max_validation_flux_rmse_wb"] = 0.1
            (folder / "flux-model.npz").write_bytes(b"modified")
            with self.assertRaises(ValueError):
                module.validate_fit(folder, cfg)

    def test_rectangle_and_invalid_bounds(self):
        limits = module.bounds({"domain": [-1, 2, -3, 4]}, "domain")
        allowed = module.rectangle(limits)(np.array([0j, 2 + 4j, 3 + 0j]))
        np.testing.assert_array_equal(allowed, [True, True, False])
        with self.assertRaises(ValueError):
            module.bounds({"domain": [0, 0, -1, 1]}, "domain")

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy")
    def test_supported_root_does_not_probe_zero_and_solver_audit_checks_hull(self):
        training = np.array([1 + 0j, 2 + 0j, 1 + 1j, 2 - 1j])
        hull = module.TrainingHull(training)
        limits = [0, 3, -2, 2]
        domain = module.dq_domain(limits, hull)
        self.assertFalse(domain(0j))
        self.assertFalse(domain(2 + 1j))
        inverse = module.GuardedMagneticMap(lambda flux: flux - 1.5, domain)
        result = module.supported_pm_flux(training, inverse, domain)
        self.assertEqual(result["bracket_wb"], [1, 2])
        self.assertEqual(result["inverse_zero_current_flux_wb"], 1.5)
        self.assertEqual(inverse.rejected, 0)
        shifted_inverse = module.GuardedMagneticMap(lambda flux: flux - 1.5 + 0.1j, domain)
        with self.assertRaisesRegex(ValueError, "does not give zero dq current"):
            module.supported_pm_flux(training, shifted_inverse, domain)
        calls = [(0.0, 1.5 + 0j, 1, 0), (0.1, 2 + 1j, 0, 1)]
        with tempfile.TemporaryDirectory() as folder:
            audit = module.save_solver_flux_audit(
                Path(folder), calls, limits, hull=hull, currents=[0j, np.nan], radius=1.0
            )
        self.assertEqual(audit["outside_flux_domain"], 1)
        self.assertEqual(audit["guard_mismatches"], 0)
        self.assertEqual(audit["current_radius_audit"]["unavailable"], 1)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy")
    def test_supported_root_uses_hull_axis_if_point_projections_do_not_bracket(self):
        points = np.array([1j, 2 - 1j, 3 + 1j, 2 + 1j])
        hull = module.TrainingHull(points)
        limits = [-1, 4, -2, 2]
        domain = module.dq_domain(limits, hull)
        inverse = module.GuardedMagneticMap(lambda flux: flux - 1.25, domain)
        self.assertIsNone(module.training_d_axis_interval(hull, [-1, 4, 0.1, 2]))
        interval = module.training_d_axis_interval(hull, limits)
        np.testing.assert_allclose(interval, [1, 2.5], rtol=0, atol=1e-14)
        result = module.supported_pm_flux(points, inverse, domain, interval=interval)
        self.assertEqual(result["inverse_zero_current_flux_wb"], 1.25)
        self.assertEqual(inverse.rejected, 0)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy")
    def test_solver_current_inside_radius_can_fail_training_geometry(self):
        hull = module.TrainingHull(np.array([1, -1, 1j, -1j]))
        calls = [(0.0, 0j, 1, 0), (0.1, 0.1j, 1, 0)]
        limits = [-2, 2, -2, 2]
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            audit = module.save_solver_flux_audit(
                output, calls, limits, currents=[0j, 0.75 + 0.6j], radius=1.0,
                current_limits=limits, current_hull=hull,
            )
            self.assertFalse(audit["passed"])
            self.assertEqual(audit["current_radius_audit"]["outside"], 0)
            self.assertEqual(audit["current_geometry_audit"]["outside"], 1)
            self.assertEqual(audit["current_geometry_audit"]["first_outside_call_index"], 1)
            with np.load(output / audit["file"], allow_pickle=False) as trace:
                np.testing.assert_array_equal(trace["current_in_geometry"], [True, False])

    def test_solver_flux_audit_distinguishes_domain_and_guard_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            limits = [-1, 2, -3, 4]
            boundary_call = (0.0, 2 + 4j, 1, 0)
            accepted = module.save_solver_flux_audit(output, [boundary_call], limits)
            self.assertTrue(accepted["passed"])
            calls = [boundary_call, (0.1, -2j, 0, 0), (0.05, -4j, 0, 1)]
            rejected = module.save_solver_flux_audit(output, calls, limits)
            self.assertFalse(rejected["passed"])
            self.assertEqual(rejected["guard_mismatches"], 1)
            self.assertEqual(rejected["outside_flux_domain"], 1)
            self.assertEqual(rejected["first_outside_call_index"], 2)
            path = output / rejected["file"]
            self.assertEqual(rejected["sha256"], module.sha(path))
            with np.load(path, allow_pickle=False) as trace:
                np.testing.assert_array_equal(trace["rhs"]["time_s"], [0.0, 0.1, 0.05])
                np.testing.assert_array_equal(trace["in_domain"], [True, True, False])
                np.testing.assert_array_equal(trace["guard_matches"], [True, False, True])
            empty = module.save_solver_flux_audit(output, [], limits)
            self.assertEqual(empty["rhs_calls"], 0)
            self.assertFalse(empty["passed"])

    def test_final_evidence_identity_and_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            metadata = {"source_software": "example", "source_version": "1",
                        "model_id": "fixture", "pole_pairs": 2, "temperature_c": None,
                        "temperature_note": "not supplied", "phase_sequence": "unknown",
                        "dq_convention": "motulator_peak_d_plus_jq", "domain": "points"}
            manifest = {"format": "oeal-magnetic-points-v1", "metadata": metadata,
                        "source_csv_sha256": "a" * 64, "metadata_sha256": "b" * 64}
            manifests = {"train": manifest, "validation": manifest}
            fit = {"source_manifests": manifests,
                   "nominal": {"pole_pairs": 2},
                   "input_sha256": {"train": "train-sha", "validation": "validation-sha"},
                   "model_sha256": {"flux": "flux-sha", "current": "current-sha"}}
            (folder / "summary.json").write_text(json.dumps(fit))
            holdout, budget, evidence = (folder / name for name in (
                "holdout.npz", "budget.json", "final.json"
            ))
            np.savez(holdout, i_s_dq=np.arange(4) + 1j, psi_s_dq=np.arange(4) / 10 + 0.2j,
                     manifest_json=np.asarray(json.dumps(manifest)))
            limits = {"flux_rmse_wb": 1.0, "flux_max_wb": 2.0,
                      "current_rmse_a": 3.0, "current_max_a": 4.0}
            budget.write_text(json.dumps(limits))
            report = {"passed": True, "points": 4, "source_manifests": manifests,
                      "holdout_source_manifest": dict(manifest),
                      "fit_summary_sha256": module.sha(folder / "summary.json"),
                      "model_sha256": fit["model_sha256"],
                      "input_sha256": {"train": "train-sha", "validation": "validation-sha",
                                       "holdout": module.sha(holdout),
                                       "budget": module.sha(budget)},
                      "errors": {"flux_wb": {"rmse": 0.1, "max": 0.2},
                                 "current_a": {"rmse": 0.3, "max": 0.4}},
                      "budgets": limits, "checks": {key: True for key in limits}}
            evidence.write_text(json.dumps(report))
            self.assertTrue(
                module.validate_final_evidence(folder, fit, holdout, budget, evidence)
            )
            report["holdout_source_manifest"]["source_csv_sha256"] = "c" * 64
            evidence.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "manifest does not match the holdout file"):
                module.validate_final_evidence(folder, fit, holdout, budget, evidence)
            report["holdout_source_manifest"] = manifest
            report["points"] = 5
            evidence.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "point count does not match the holdout file"):
                module.validate_final_evidence(folder, fit, holdout, budget, evidence)
            report["points"] = 4
            report["errors"]["current_a"]["max"] = 8.0
            evidence.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "budget mismatch or failure: current_max_a"):
                module.validate_final_evidence(folder, fit, holdout, budget, evidence)
            holdout.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "final holdout inputs do not match"):
                module.validate_final_evidence(folder, fit, holdout, budget, evidence)
