import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_pitch_authority import pitch_case  # noqa: E402
from p9_pitch_custom import validate  # noqa: E402
from p9_pitch_experiment import matrix, score_pitch  # noqa: E402
from p9_sparse_encoder import FluxEncoder, ShaftCode  # noqa: E402
from p9_target_loop import TS  # noqa: E402


@pytest.mark.parametrize(("direction", "origin"), ((1.0, 86.7), (-1.0, 2.1)))
def test_full_pitch_signed_work_with_periodic_seam(direction, origin):
    x = np.arange(91.0)
    base = np.sin(np.radians(24 * x))
    base[-1] = base[0]
    curves = [CubicSpline(x, base + offset, bc_type="periodic") for offset in (-0.2, 0.0, 0.2)]
    r, rows = pitch_case(curves, origin, direction, 0.03, 0.04, 15)
    choose = curves[2 if direction == 1 else 0]
    critical = r["critical_progress_deg"]
    for length, actual in ((15, r["full_pitch_net_work_j"]), (critical, -r["energy_barrier_j"])):
        expected = quad(
            lambda d: (direction * choose((origin + direction * d) % 90) - 0.03) * math.pi / 180,
            0,
            length,
            limit=128,
            points=[k * 0.25 for k in range(1, 60) if k * 0.25 < length],
        )[0]
        assert actual == pytest.approx(expected, abs=1e-8)
    assert rows[0, 0] == 0 and rows[-1, 0] == 15
    assert 0 < r["constant_speed_feasible_deg"] < 15


class LinearFlux:
    def sample(self, current, angle):
        a, b = current
        # Isolate delay, exact reconstruction and fixed-current angular differentiation.
        alpha, beta = 0.08 * math.cos(angle) + 0.002 * a, 0.08 * math.sin(angle) + 0.003 * b
        return SimpleNamespace(
            flux_abc_wb=(
                alpha,
                -alpha / 2 + math.sqrt(3) * beta / 2,
                -alpha / 2 - math.sqrt(3) * beta / 2,
            )
        )


def test_causal_flux_estimator_does_not_consume_a_future_voltage():
    f = FluxEncoder(LinearFlux(), resistance=0.3)
    code = ShaftCode()
    theta = 0.31
    f.step(code(theta)[0], (0.0, 0.0, 0.0), 12)
    f.record_duty((0.6, 0.4, 0.5))
    f.step(code(theta)[0], (0.0, 0.0, 0.0), 12)
    assert f.raw_speed == 0 and f.u_magnitude == 0
    f.record_duty((0.5, 0.5, 0.5))
    estimate, _ = f.step(code(theta)[0], (0.0, 0.0, 0.0), 12)
    assert f.u_magnitude > 1
    assert abs(estimate - code(theta)[0]) <= code.scale / 2 + 1e-15
    assert code(-code.scale) == pytest.approx((math.tau - code.scale, 0))


def test_pitch_counts_first_directed_passage_and_reverse_swing():
    th = np.deg2rad([4, 5, 9, 0, -11.1, -12, 1])
    data = {"theta_rad": th, "speed_rad_s": np.zeros(len(th))}
    r = score_pitch(data, -1)
    assert r["first_ms"] == pytest.approx(4 * TS * 1000)
    assert r["reverse_before_deg"] == pytest.approx(5)
    assert r["forward_pitches"] == 1
    assert len(set(matrix())) == len(matrix()) == 36


def test_invalid_custom_inputs_rejected():
    recipe = dict(
        schema="oeal.p9.pitch-case.v1",
        method="swing14",
        group="pitch",
        angle_deg=0,
        direction=-1,
        load_nm=0.02,
        substeps=2,
    )
    assert validate(recipe) == recipe
    for change in (
        {"angle_deg": math.nan},
        {"method": "adc12"},
        {"direction": True},
        {"load_nm": -1},
    ):
        with pytest.raises(ValueError):
            validate({**recipe, **change})
