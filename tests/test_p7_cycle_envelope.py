"""Check the static torque allocation against analytic voltage and current limits."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_cycle_envelope import CycleEnvelope, windows  # noqa: E402


def example():
    coeff = np.zeros((4, 180, 3, 4))
    coeff[3, :, :, 0] = [-0.4, 0.1, 0.6]
    return CycleEnvelope(
        dict(
            schema="oeal.cycle-envelope.v1",
            pole_pairs=4,
            step_deg=0.5,
            electrical_zero_rad=0.0,
            model_sha256={},
            resistance_ohm=1.0,
            seam={"passed": True},
            coefficients=coeff,
        )
    )


def test_projection_clamps_torque_and_checks_line_voltage():
    env = example()
    cmd = env.command(0, -0.4, 0, np.sqrt(3) / 2)
    assert cmd["status"] == "clipped"
    assert cmd["iq_a"] == pytest.approx(-0.5)
    assert cmd["applied_nm"] == pytest.approx(-0.15)
    for angle in (-90, 0, 90, 180):
        cmd = env.command(angle, -0.12, 0, 12)
        assert cmd["status"] == "within"
        assert cmd["iq_a"] == pytest.approx(-0.44)
    assert env.command(0, -0.12, 0, 12, 0.2)["iq_a"] == pytest.approx(-0.2)
    assert env.command(0, -0.12, 0, 12, 0)["iq_a"] == pytest.approx(0.0)
    with pytest.raises(ValueError):
        env.command(0, -0.12, 0, 0)


def test_disconnected_voltage_windows_and_common_mode_invariance():
    volts = np.array([[0, 0, 0], [2, -2, 0], [0, 0, 0]], dtype=float)
    observed = windows(volts, 1.0, 1.0)
    assert observed == [(0, -1.0, -0.75), (1, 0.75, 1.0)]
    assert windows(volts + np.array([[1.0], [10.0], [-12.0]]), 1.0, 1.0) == observed
    assert windows(np.repeat([[2.0, 0.0, -2.0]], 3, axis=0), 3.5, 1.0) == []


def test_periodic_plant_preserves_flux_frame_and_turns(tmp_path):
    import json
    import math
    from itertools import product

    pytest.importorskip("skfem")
    from p7_cycle_plant import GRID, MODELS, CyclePlant, D, Q

    from oeal.transforms import inverse_clarke, inverse_park

    zero = 0.22
    pts = [
        dict(
            angle_deg=a,
            id_a=d,
            iq_a=q,
            values=[0.06 + 0.001 * d, 0.0009 * q, 0.002, q + 0.3 * d, 0.4, -0.02],
        )
        for a, d, q in product(range(91), D, Q)
    ]
    path = tmp_path / "plant.json"
    path.write_text(
        json.dumps(
            dict(
                schema="oeal.cycle-plant.v1",
                points=pts,
                model_sha256=MODELS[GRID],
                electrical_zero_rad=zero,
                xfemm_sha256="fixture",
            )
        )
    )
    plant = CyclePlant(path, zero)
    for angle in (-0.123, 89.877, 179.877):
        theta = math.radians(angle)
        frame = zero + 4 * theta
        out = plant.sample(inverse_park(-0.21, 0.71, frame), theta)
        assert out.torque_nm == pytest.approx(0.71 - 0.3 * 0.21)
        assert out.flux_abc_wb == pytest.approx(
            inverse_clarke(*inverse_park(0.06 - 0.001 * 0.21, 0.0009 * 0.71, frame), 0.002),
            abs=1e-14,
        )
    with pytest.raises(ValueError, match="outside"):
        plant.sample(inverse_park(0.61, 0, zero), 0.0)


def test_transition_obeys_flux_voltage_between_two_current_nodes():
    env = example()
    env.coeff[3, :, :, 1:] = np.outer([-1, 0, 1], [0.01, -0.01, 0])
    # At zero angle the b-c resistance drop is sqrt(3)*q. The a-b
    # transient drop is 20*(q-anchor); a 2 V bus cannot jump 1 A.
    env.coeff[3, :, :, 1:] += 0.5  # common flux offset cancels
    steady = env.command(0, -0.4, 0, 2)
    limited = env.command(0, -0.4, 0, 2, transition=(0, 0.001))
    assert steady["iq_a"] == pytest.approx(-1)
    assert -0.12 < limited["iq_a"] < -0.09
    assert limited["required_v"] == pytest.approx(2)
    assert env.command(0, -0.4, 0, 2, transition=(-1, 0.001))["iq_a"] == pytest.approx(-1)
    with pytest.raises(ValueError):
        env.command(0, -0.4, 0, 2, transition=(0, 0))
