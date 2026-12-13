"""Analytical controls for the load study. These use no registered trial output."""

import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from design import CFG, SPEC, cells, extract, points, request

# isort: split
from audit import Reference, pulse_metrics
from feedback import encoder_speed
from inspect_speed import measurements


class Limits(unittest.TestCase):
    def test_matrix_is_a_cartesian_cross_not_120_independent_trials(self):
        inputs = points()
        self.assertEqual(len(inputs), 15)
        self.assertEqual(len({p.key for p in inputs if p.fresh}), 12)
        self.assertEqual(len({c.key for c in cells(inputs)}), 120)
        for p in inputs:
            self.assertEqual(len(list(cells([p]))), 8)
            self.assertLessEqual(abs(p.target), CFG["reference_limit_a"])

    def test_preserve_sign_through_encoder_origin(self):
        codes = 2**18
        for a, b, delta in [(codes - 1, 2, 3), (1, codes - 3, -4)]:
            self.assertAlmostEqual(
                encoder_speed(a, b, 0.001, codes), delta * math.tau / (0.001 * codes)
            )

    def test_stationary_nominal_propagator_and_half_slot_aperture(self):
        # At zero speed and zero current, only the last U1 phase A counts are nonzero.
        ref = Reference(CFG, 0, 1, "hu_return_edge", 0)
        h = CFG["period_s"] / 2
        r, ind = CFG["resistance_ohm"], CFG["nominal_inductance_h"]
        mass = -math.expm1(-h * r / ind) / r
        self.assertAlmostEqual(ref.b.real, mass, places=14)
        z = dict(
            t_s=np.array([0.0, 2 * h]),
            sample_s=np.array([0.0, h]),
            edge_end_s=np.array([h, 2 * h]),
            edge_half=np.array([0, 1]),
            edge_theta_rad=[0.0, 1.0],
            edge_ia_a=[0.0, -1.0],
            edge_ib_a=[0.0, 1.0],
            edge_vdc_v=[12.0, 7.0],
            encoder=[0, 0],
            adc_a=[0, 0],
            adc_b=[0, 0],
            adc_bus=[round(10.8 * 256), 3072],
            u1a=[2048, 4096],
            u1b=[0, 35],
            u1c=[0, 1300],
        )
        setup = dict(angle_deg=0, initial_rad_s=0)
        for profile, expected in (("lag", 0.0), ("predict", 4 * mass)):
            result = measurements(z, setup, profile, 0.0, ref)
            self.assertTrue(np.allclose(result["id_a"], [0.0, expected], atol=2e-14, rtol=0))
            self.assertAlmostEqual(result["iq_a"][1], 0.0, places=14)
        z["sample_s"][1] += h
        with self.assertRaisesRegex(ValueError, "latency"):
            measurements(z, setup, "predict", 0.0, ref)

    def test_beta_changes_only_future_memory_when_saturated(self):
        state = np.zeros(4, dtype=complex)
        ref = Reference(CFG, 0, 1, "hu_return_edge", 12345.0)
        zero = Reference(CFG, 0, 1, "hu_return_edge", 0)
        for current, active in ((0.001j, False), (0.8j, True)):
            *a, mem_a = ref.issued(state, current)
            *b, mem_b = zero.issued(state, current)
            np.testing.assert_allclose(a, b, rtol=0, atol=1e-14)
            self.assertEqual(abs(mem_a - mem_b) > 1e-9, active)

    def test_release_endpoints_are_not_averaged(self):
        half = np.arange(2 * 285)
        q = np.zeros(len(half))
        q[10:90] = -0.8
        q[2 * 95] = 0.051
        z = dict(
            edge_half=half, edge_end_s=(half + 1) * 25e-6, edge_iq_a=q, edge_id_a=np.zeros_like(q)
        )
        m = pulse_metrics(z, ("test", -0.8))
        self.assertTrue(m["joint_pass"])
        self.assertAlmostEqual(m["recovery_s"], 50e-6)
        self.assertAlmostEqual(m["edge_recovery_s"], 51 * 50e-6)
        q[-1] = 0.050000001
        self.assertIsNone(pulse_metrics(z, ("test", -0.8))["recovery_s"])

    def test_request_limits_and_reject_extra_fields(self):
        data = {"schema": "oeal.hu.loaded-input.v1", **SPEC["fresh"]["cross"], "target_a": -0.8}
        self.assertEqual(request(data).target, -0.8)
        for extra in (
            {"target_a": 0},
            {"target_a": True},
            {"load_nm": float("nan")},
            {"file": "x"},
            {"angle_deg": 360},
            {"initial_rad_s": 22},
            {"winding_c": 200},
            {"deadtime_ns": 50},
        ):
            with self.assertRaises(ValueError):
                request({**data, **extra})

    def test_extract_minimal_immutable_sources(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "bundle"
            extract(folder)
            self.assertTrue((folder / "plant.json").is_file())
            self.assertTrue((folder / "carrier/LICENSE").is_file())
            self.assertFalse((folder / "experiments").exists())
            with self.assertRaises(FileExistsError):
                extract(folder)
