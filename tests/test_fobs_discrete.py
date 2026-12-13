import csv
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.fobs_discrete import Fobs, Model, QOracle, design, run


class DiscreteFobsTest(unittest.TestCase):
    def test_poles_and_transfer_with_independent_matrix_evaluation(self):
        for model in (Model(), Model(h=2e-4, a=0.9), Model(a=1.0)):
            gain = design(model)
            k = np.asarray(gain.gain)
            h, b, a = model.h, model.b, model.a
            transition = np.array([[1.0, h, 0.0], [0.0, a, -b], [0.0, 0.0, 1.0]])
            output = np.array([[1.0, 0.0, 0.0]])
            posterior = (np.eye(3) - k[:, np.newaxis] @ output) @ transition
            for pole in gain.poles:
                self.assertLess(min(abs(pole - q) for q in np.linalg.eigvals(posterior)), 1e-11)
            for angle in (0.018, 0.037, 0.09, 0.4, 1.3, 2.8):
                z = complex(math.cos(angle), math.sin(angle))
                den = math.prod(z - q for q in gain.poles)
                closed = z * np.eye(3) - posterior
                p_u = np.linalg.solve(closed, np.array([0.0, b, 0.0]))[2]
                p_y = z * np.linalg.solve(closed, k)[2]
                q = -k[2] * h * b * z / den
                np.testing.assert_allclose(p_u, q, rtol=3e-10, atol=1e-11)
                np.testing.assert_allclose(p_y, -q * (z - a) * (z - 1.0) / (h * b),
                                           rtol=3e-10, atol=1e-11)

    def test_torque_contributes_only_when_it_can_reach_angle(self):
        model = Model()
        gains = design(model)
        state, oracle = Fobs(model, gains), QOracle(model, gains)
        self.assertEqual(state.step(0.0, 0.12)[0], 0.0)
        self.assertEqual(oracle.step(0.0, 0.12), 0.0)
        want = -gains.gain[2] * model.b * model.h * 0.12
        self.assertAlmostEqual(state.step(0.0, 0.0)[0], want, places=14)
        self.assertAlmostEqual(oracle.step(0.0, 0.0), want, places=14)
        # A position perturbation contributes to the current posterior, not next tick.
        oracle = QOracle(model, gains)
        self.assertAlmostEqual(oracle.step(0.01, 0.0), 0.01 * gains.gain[2], places=14)

    def test_frozen_replay_raw_files_and_positive_negative_witnesses(self):
        with tempfile.TemporaryDirectory() as out:
            path = Path(out) / "run"
            self.assertTrue(run(path)["passed"])
            summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
            with (path / "matched.csv").open(encoding="utf-8") as file:
                matches = [{key: float(value) for key, value in row.items()}
                           for row in csv.DictReader(file)]
            with (path / "saturation.csv").open(encoding="utf-8") as file:
                saturation = [{key: float(value) for key, value in row.items()}
                              for row in csv.DictReader(file)]
        self.assertEqual((len(matches), len(saturation)), (10_000, 3_000))
        self.assertEqual([row["k"] for row in matches], list(range(1, 10_001)))
        self.assertLess(max(abs(r["state_nm"] - r["q_same_epoch_nm"]) for r in matches), 1e-8)
        self.assertGreater(max(abs(r["state_nm"] - r["q_early_nm"]) for r in matches), 0.0005)
        self.assertEqual(saturation[99]["request_nm"], 0.0)
        self.assertEqual(saturation[100]["request_nm"], 0.12)
        for r in saturation:
            self.assertEqual(r["true_load_nm"], 0.0)
            self.assertAlmostEqual(r["angle_rad"], r["twin_angle_rad"], places=12)
            self.assertAlmostEqual(r["request_d_nm"], r["twin_request_d_nm"], places=10)
        self.assertLess(max(abs(r["interval_mean_d_nm"]) for r in saturation), 1e-8)
        steady = saturation[-100:]
        for key, expected in (("request", 0.04), ("biased_mean", 0.008),
                              ("twin_interval_mean", 0.04)):
            value = math.fsum(r[f"{key}_d_nm"] for r in steady) / 100
            self.assertAlmostEqual(value, expected, places=7)
            self.assertEqual(summary["saturation"][key]["steady_mean_nm"], value)
        self.assertLess(max(abs(r["request_e_rad"]) for r in steady), 1e-8)
