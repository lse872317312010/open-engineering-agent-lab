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
