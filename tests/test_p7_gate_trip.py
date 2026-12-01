import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_gate_trip import detection, diode_step  # noqa: E402
from p7_live_coupling import MotorState  # noqa: E402
from p7_live_xfemm import FieldSample  # noqa: E402

from oeal.transforms import clarke, inverse_clarke  # noqa: E402


class LinearPlant:
    def sample(self, ab, theta):
        abc = np.array(inverse_clarke(*ab))
        return FieldSample(abc, 0.01 * abc, 0.0, np.zeros(2), 0, 0)


@pytest.mark.parametrize("initial", [[1, -1, 0], [-1, 1, 0], [0, 0, 0]])
def test_diode_bridge_matches_balanced_rl_discharge(initial):
    plant = LinearPlant()
    ab = np.array(clarke(*initial)[:2])
    state = MotorState(ab, 0, 0, plant.sample(ab, 0))
    config = dict(
        bridge={"diode_drop_v": 0.7},
        dc_bus_v=10,
        rotor_inertia_kg_m2=1,
        viscous_damping_nm_per_rad_s=0,
    )
    dt = 1e-4
    nxt, mode, poles = diode_step(state, dt, plant, config, 1, 0, (0, 0, 0))
    # Two conducting phases in series see 10 V + two 0.7 V drops.
    amplitude = (0.01 - dt / 2 - 5.7 * dt) / (0.01 + dt / 2)
    assert nxt.field.current_abc_a == pytest.approx(amplitude * np.array(initial))
    for direction, pole in zip(mode, poles, strict=True):
        if direction:
            assert pole == pytest.approx(-0.7 if direction > 0 else 10.7)
        else:
            assert -0.7 <= pole <= 10.7


def test_confirmation_requires_consecutive_absolute_readbacks():
    amps = np.array([[0, -1, 1], [0.2, 0, -0.2], [-1, 0, 1], [0.1, 1, -1.1]])
    assert detection(amps, 1, 1) == 0
    assert detection(amps, 1, 2) == 3
    assert detection(amps, 1, 3) is None


def test_dc_link_couples_magnetic_energy_to_the_capacitor():
    from p7_dc_link import DCLink

    plant = LinearPlant()
    ab = np.array(clarke(1, -1, 0)[:2])
    state = MotorState(ab, 0, 0, plant.sample(ab, 0))
    case = dict(
        bridge={"diode_drop_v": 0.7},
        dc_bus_v=10,
        rotor_inertia_kg_m2=1,
        viscous_damping_nm_per_rad_s=0,
    )
    cap = 100e-6
    link = DCLink(cap * 1e6)
    link.initialize(10, state.field.current_abc_a)
    dt = 20e-6
    nxt, _, _ = link.step(state, dt, plant, case, 0, 0, (1, -1, 0))
    # The two conducting phase inductors (10 mH each) are in series with the link.
    k = dt / 0.02
    i1 = (1 - k * (10 + 1.4 + dt / (4 * cap))) / (1 + k * dt / (4 * cap))
    mean_i = (1 + i1) / 2
    assert nxt.field.current_abc_a == pytest.approx([i1, -i1, 0], abs=1e-10)
    assert link.voltage == pytest.approx(10 + dt * mean_i / cap, abs=1e-10)
    assert link.sample["capacitor_delta_j"] + dt * mean_i * 1.4 == pytest.approx(
        0.01 * (1 - i1**2), abs=1e-12
    )
    assert link.sample["balance_j"] == pytest.approx(0, abs=1e-12)
