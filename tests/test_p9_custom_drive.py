import json
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "benchmarks"))
from p9_custom_drive import parse_recipe  # noqa: E402

EXAMPLE = KIT / "examples/p9-drive-case.json"


def test_portable_case_keeps_signed_direction_and_independent_load():
    example = parse_recipe(EXAMPLE.read_bytes())
    assert example["speed_direction"] == -1 and example["dwell_substeps"] == 2
    example["signed_load_nm"] = 0.053
    assert parse_recipe(json.dumps(example))["signed_load_nm"] == 0.053


@pytest.mark.parametrize(
    "field,value",
    [
        ("winding_initial_c", True),
        ("initial_angle_deg", "4.65"),
        ("winding_initial_c", 126),
        ("signed_load_nm", float("nan")),
        ("controller", "unknown"),
        ("dwell_substeps", 1.0),
        ("speed_direction", 0),
        ("extra", 1),
    ],
)
def test_invalid_configuration_does_not_enter_the_solver(field, value):
    recipe = {**json.loads(EXAMPLE.read_bytes()), field: value}
    with pytest.raises(ValueError):
        parse_recipe(json.dumps(recipe))


def test_duplicate_or_missing_fields_are_rejected():
    with pytest.raises(ValueError, match="Duplicate field"):
        parse_recipe('{"controller":"target_gain","controller":"alignment_guard"}')
    with pytest.raises(ValueError, match="Expected"):
        parse_recipe("{}")
