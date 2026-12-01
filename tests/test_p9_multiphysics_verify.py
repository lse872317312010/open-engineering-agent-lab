import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_multiphysics_verify as verify  # noqa: E402


def test_dc_ledger_for_source_conduction_and_blocked_regeneration():
    # First interval draws current and lowers the capacitor voltage. The second
    # drives the capacitor above the source, blocking all reverse source current.
    h = np.array([50e-6, 25e-6])
    v0 = np.array([10.8, 10.8])
    v1 = np.array([10.65, 11.0])
    mid = np.array([10.725, 10.9])
    source = np.array([0.075, 0.0])
    bridge = np.array([0.315, -0.64])
    gates = np.array([[1, 0, 0], [0, 1, 0]])
    current_mid = np.array([[0.315, -0.1, -0.215], [0.11, -0.64, 0.53]])
    terms = verify.dc_terms(v0, v1, 0.25 * current_mid, 1.75 * current_mid, gates, h)
    expected = {
        "midpoint_v": mid,
        "source_a": source,
        "bridge_a": bridge,
        "source_j": h * 10.8 * source,
        "source_resistor_j": h * source**2,
        "bridge_j": h * mid * bridge,
        "capacitor_j": 0.5 * 80e-6 * (v1**2 - v0**2),
        "balance_j": np.zeros(2),
    }
    for name, values in expected.items():
        np.testing.assert_allclose(terms[name], values, atol=2e-14, rtol=1e-13, err_msg=name)


def test_joule_quadrature_distinguishes_endpoint_powers_from_linear_current():
    w = np.array([25.0, 65.0])
    c = np.full(2, 25.0)
    h = np.full(2, 50e-6)
    i0 = np.array([[0, 1, -1], [0, 1, -1]])
    i1 = np.array([[1, -1, 0], [1, -1, 0]])
    terms = verify.heat_terms(w, w, c, c, i0, i1, h)
    resistance = np.array([0.3, 0.34716])
    # Sum of endpoint squares is 2 A² at each end. The integral of the
    # squared linearly interpolated vector weighs the cross-term of -1 A².
    np.testing.assert_allclose(terms["resistance_ohm"], resistance)
    np.testing.assert_allclose(terms["copper_j"], h * resistance * 2)
    np.testing.assert_allclose(terms["linear_current_copper_j"], h * resistance)
    frozen = verify.heat_terms(w, w, c, c, i0, i1, h, frozen_r=0.34716)
    np.testing.assert_allclose(frozen["resistance_ohm"], [0.34716, 0.34716])
    np.testing.assert_allclose(frozen["copper_j"], h * 0.34716 * 2)
    np.testing.assert_array_equal(frozen["winding_case_j"], terms["winding_case_j"])


def test_implicit_midpoint_heat_ledger_for_cold_and_hot_winding_starts():
    h = np.array([0.05, 0.08])
    w0, c0 = np.array([25.0, 65.0]), np.full(2, 25.0)
    i0 = np.zeros((2, 3))
    i1 = np.array([[2, -1, -1], [-1, 2, -1]])
    # Endpoint powers have mean squared-current sum 3 A²; R(T) is affine.
    # Solve both temperature states at the midpoint, then recover the endpoints.
    fixed_watts = 3 * 0.3 * (1 - 0.00393 * 25)
    watts_per_k = 3 * 0.3 * 0.00393
    midpoints = []
    for dt, winding, case in zip(h, w0, c0, strict=True):
        matrix = [
            [2 * 60 / dt + 1 / 0.8 - watts_per_k, -1 / 0.8],
            [-1 / 0.8, 2 * 200 / dt + 1 / 0.8 + 1 / 2],
        ]
        rhs = [2 * 60 * winding / dt + fixed_watts, 2 * 200 * case / dt + 25 / 2]
        midpoints.append(np.linalg.solve(matrix, rhs))
    wm, cm = np.array(midpoints).T
    w1, c1 = 2 * wm - w0, 2 * cm - c0
    terms = verify.heat_terms(w0, w1, c0, c1, i0, i1, h)
    expected = {
        "winding_case_j": h * (wm - cm) / 0.8,
        "ambient_j": h * (cm - 25) / 2,
        "winding_storage_j": 60 * (w1 - w0),
        "case_storage_j": 200 * (c1 - c0),
        "winding_residual_j": np.zeros(2),
        "case_residual_j": np.zeros(2),
    }
    for name, values in expected.items():
        np.testing.assert_allclose(terms[name], values, atol=4e-12, rtol=1e-12, err_msg=name)
    assert w1[0] > w0[0] and w1[1] < w0[1]


def test_unpowered_storage_drift_leaves_nonzero_residuals():
    # An unexplained rise in stored energy must remain visible in each residual.
    dt = np.array([50e-6])
    phase = np.zeros((1, 3))
    v0, v1 = np.array([10.8]), np.array([11.0])
    dc = verify.dc_terms(v0, v1, phase, phase, phase, dt)
    assert dc["balance_j"][0] == pytest.approx(-0.5 * 80e-6 * (11.0**2 - 10.8**2))
    cold, warm = np.array([25.0]), np.array([25.001])
    heat = verify.heat_terms(cold, warm, cold, warm, phase, phase, dt)
    assert heat["winding_residual_j"][0] == pytest.approx(-0.06)
    assert heat["case_residual_j"][0] == pytest.approx(-0.2 - dt[0] * 0.0005 / 2)
