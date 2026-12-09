import json
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_run_paper as runner  # noqa: E402
from p9_hold_experiment import custom, speed_score  # noqa: E402
from p9_hold_plan import HORIZON, TS, WIDTH, minimum_margin, operating_cases  # noqa: E402
from p9_hold_verify import verify_sensor  # noqa: E402
from p9_tracking_continuation import DigitalEncoder  # noqa: E402
from p9_tracking_plan import reference  # noqa: E402


@pytest.mark.parametrize("direction", [-1, 1])
def test_continuous_hold_minimum_includes_interior_extremum_and_periodic_seam(direction):
    angle = np.arange(91)
    center = 1 - np.cos(np.deg2rad(4 * angle))
    curves = [CubicSpline(angle, center + x, bc_type="periodic") for x in (-0.5, 0, 0.5)]
    case = {**operating_cases()[0], "direction": direction, "initial_deg": 0.5}
    speed = 0.4
    t = np.arange(5001) * TS
    theta, _, _, _, req = reference({**case, "speed_magnitude_rad_s": speed}, t)
    observed = minimum_margin(curves, case["initial_deg"], case, speed)
    samples = [
        c((np.rad2deg(theta)[:, None] + np.linspace(-WIDTH, WIDTH, 11)) % 90)
        for c in (curves[0], curves[2])
    ]
    expected = np.minimum(req - samples[0].max(axis=1), samples[1].min(axis=1) - req).min()
    assert observed == pytest.approx(expected, abs=3e-8)
    assert minimum_margin(curves, np.array([90.5, 0.5]), case, speed) == pytest.approx(
        [observed] * 2
    )


def test_score_requires_complete_window_and_external_speed_relative_band():
    rows = [
        dict(tick=k, speed_rad_s=0.03, speed_ref_rad_s=0.03, t_s=k * TS)
        for k in range(round(HORIZON / TS) + 1)
    ]
    assert speed_score(rows, 0.03, 0.030, True)["passed"]
    rows[3333]["speed_rad_s"] += 0.00301
    result = speed_score(rows, 0.03, 0.030, True)
    assert not result["passed"] and result["in_band_samples"] == 4399
    assert not speed_score(rows[:801], 0.03, 0.030, False)["passed"]


@pytest.mark.parametrize("bits", [14, 20])
def test_separate_encoder_reconstruction_handles_subcount_motion_and_unwrap(bits):
    sensor = DigitalEncoder(bits)
    theta = np.linspace(-0.0002, 0.0003, 200)
    a, v = np.array([sensor(x) for x in theta]).T
    verify_sensor(bits, theta, np.full(len(theta), 1.0), a, v)
    with pytest.raises(ValueError):
        verify_sensor(bits, theta, np.ones(len(theta)), a, v + 0.01)


def test_launcher_and_custom_reject_incompatible_or_ambiguous_inputs(tmp_path):
    commands, sources = runner.hold_experiment(
        tmp_path / "up", tmp_path / "table", tmp_path / "out"
    )
    assert len(commands) == 6 and commands[2][-1] == tmp_path / "out/refined"
    assert all(path.is_file() for path in sources)
    with pytest.raises(SystemExit):
        runner.main(
            [
                "10.1109/ECCE50734.2022.9947858",
                "--target-hold",
                "--target-tracking",
                "--output",
                str(tmp_path / "empty"),
            ]
        )
    recipe = json.loads((runner.ROOT.parent / "examples/p9-hold-case.json").read_text())
    for k, x in (
        ("substeps", True),
        ("angle_deg", float("nan")),
        ("speed_rad_s", 0),
        ("bits", 14.0),
    ):
        bad = tmp_path / "case.json"
        bad.write_text(json.dumps({**recipe, k: x}))
        with pytest.raises(ValueError):
            custom(None, None, bad, tmp_path / "result")
        assert not (tmp_path / "result").exists()
