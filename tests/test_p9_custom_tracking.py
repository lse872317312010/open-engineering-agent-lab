import json
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "benchmarks"))
from p9_custom_tracking import recipe_from_bytes  # noqa: E402

RECIPE = json.loads((KIT / "examples/p9-tracking-case.json").read_bytes())


@pytest.mark.parametrize(
    "change",
    [
        {"controller": "sensorless_guard", "encoder": "ideal"},
        {"encoder": "none"},
        {"initial_angle_deg": False},
        {"load_magnitude_nm": -0.017},
        {"speed_direction": True},
        {"dwell_substeps": 1.0},
        {"extra": 42},
        {"initial_angle_deg": float("inf")},
    ],
)
def test_invalid_tracking_settings_rejected(change):
    with pytest.raises(ValueError):
        recipe_from_bytes(json.dumps({**RECIPE, **change}))


def test_sensorless_custom_trial_has_no_shaft_input():
    r = {**RECIPE, "speed_direction": -1, "controller": "sensorless_guard", "encoder": "none"}
    assert recipe_from_bytes(json.dumps(r)) == r
    assert recipe_from_bytes(json.dumps(RECIPE)) == RECIPE
