"""Independent and negative observations of the sampled measurement contract."""

from unittest import TestCase

import numpy as np

from benchmarks import sfra_loop_measurement as sf


class SampledMeasurements(TestCase):
    def test_equal_tracking_does_not_imply_equal_feedback_margins(self):
        r = sf.scalar_checks()
        a, b = r["controllers"]
        self.assertLess(r["shared_tracking_error"], 1e-12)
        self.assertAlmostEqual(a["unity_hz"], 1953.849913, places=5)
        self.assertAlmostEqual(b["unity_hz"], 3486.358291, places=5)
        self.assertAlmostEqual(a["phase_margin_deg"], 89.7467099, places=6)
        self.assertAlmostEqual(b["phase_margin_deg"], 67.8342915, places=6)
        self.assertAlmostEqual(a["unchecked_stamp_lag_2500hz_deg"], -45.0)
        self.assertLess(b["sweep"][4]["disturbance_mag"], a["sweep"][4]["disturbance_mag"])

    def test_timestamp_and_noncoherent_errors(self):
        k = np.arange(sf.N, 2 * sf.N)
        u = np.cos(2 * np.pi * 2500 * sf.TS * k)[:, None]
        sf.project(u, k, k, 2500)
        with self.assertRaisesRegex(ValueError, "unaligned"):
            sf.project(u, k, k + 1, 2500)
        with self.assertRaisesRegex(ValueError, "noncoherent"):
            sf.project(u, k, k, 2501)

    def test_noncommuting_return_and_rank_one_rejected(self):
        b = np.array([[0.24, 0.16], [-0.10, 0.24]])
        k = np.diag([2.4, 4.0])
        hz = 2500
        ticks = np.arange(sf.N, 2 * sf.N)
        columns = []
        for axis in (0, 1):
            trace = []
            y = np.zeros(2)
            for i in range(2 * sf.N):
                w = np.eye(2)[axis] * np.cos(2 * np.pi * hz * sf.TS * i)
                u = -k @ y
                x = u + w
                if i >= sf.N:
                    trace.append(np.r_[u, x])
                y = 0.82 * y + b @ x
            z, _ = sf.project(np.array(trace), ticks, ticks, hz)
            columns.append(z)
        u, x = np.array(columns).T.reshape(2, 2, 2)
        p = b / (np.exp(2j * np.pi * hz * sf.TS) - 0.82)
        recovered = -sf.right(u, x)
        np.testing.assert_allclose(recovered, k @ p, atol=1e-12, rtol=0)
        self.assertGreater(np.max(abs(recovered - p @ k)), 0.1)
        mixed = x[:, 0] + x[:, 1]
        for bad in (np.column_stack((mixed, mixed)), np.diag([1, 0.001])):
            with self.assertRaisesRegex(ValueError, "ill-conditioned"):
                sf.right(u, bad)

    def test_excessive_injection_is_not_a_valid_sweep(self):
        with self.assertRaisesRegex(ValueError, "linear headroom"):
            sf.time_sweep(sf.Plant(7000, 0.0008, 1), 1.0, 2500, 40, 0, "actuator")

    def test_spinning_beta_changes_tracking_but_not_loop(self):
        plant = sf.Plant(7000, 0.0008, 1)
        first, _, _ = sf.dq_tone(plant, 1, 2500, 0.05)
        second, _, _ = sf.dq_tone(plant, 0.5, 2500, 0.05)
        np.testing.assert_allclose(first["return"], second["return"], atol=1e-10, rtol=0)
        self.assertGreater(abs(first["tracking"][1, 1] - second["tracking"][1, 1]), 0.4)
        self.assertGreater(abs(first["return"][0, 1]), 0.2)
        self.assertLess(sf.error(first, sf.analytic(plant, 1, 2500)), sf.TRANSFER_TOL)
