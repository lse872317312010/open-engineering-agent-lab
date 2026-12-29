"""Portable verifier tests. Only this fixture invokes the subject model to generate files."""

import json
from shutil import copyfile

import numpy as np
import pytest

from experiments.track_f.followup.wrobel import independent


@pytest.fixture(scope="module")
def evidence(tmp_path_factory):
    from experiments.track_f.followup.wrobel.model import run

    directory = tmp_path_factory.mktemp("wrobel-independent")
    run(directory)
    return directory


def _change(directory, filename, index, column, new_value):
    path = directory / filename
    lines = path.read_text().splitlines()
    field = lines[0].split(",").index(column)
    record = lines[index+1].split(",")
    record[field] = str(new_value)
    lines[index+1] = ",".join(record)
    path.write_text("\n".join(lines) + "\n")


def test_independent_replay(evidence):
    checks = independent.verify(evidence)
    assert checks["outward_kernel_pairs"] == 7 * 2001
    assert checks["release_rows"] == 6004
    assert checks["first_sufficient_ticks"] == [119, 123, 106, 106, 117, 122]
    assert checks["constraint_intersections"] == 11988
    assert checks["graph_intervals"] == 717
    assert checks["native_samples"] == 6000
    assert checks["native_vs_exponential_pu"] < 3e-7
    assert checks["observer_max_pu"] < 1e-10


def test_shift_one_integer_even_when_pair_width_still_valid(evidence, tmp_path):
    copyfile(evidence / "kernels.csv", tmp_path / "kernels.csv")
    # Exact unit load at k=0. This edited pair still has adjacent bounds.
    _change(tmp_path, "kernels.csv", 0, "load_zero_lo", 10**13 - 1)
    with pytest.raises(ValueError, match="outward kernel"):
        independent.verify(tmp_path)


def test_reject_nominal_fraction_changed_below_float_precision(evidence, tmp_path):
    for file in ("kernels.csv", "release.csv", "bounds.json"):
        copyfile(evidence / file, tmp_path / file)
    path = tmp_path / "bounds.json"
    b = json.loads(path.read_text())
    b["conventions"][0]["exact"]["required_drop"] = (
        "62000000000000000001/1000000000000000000000"
    )
    path.write_text(json.dumps(b))
    with pytest.raises(ValueError, match="nominal bound"):
        independent.verify(tmp_path)


@pytest.mark.parametrize(("file", "row", "column", "value", "reason"), [
    ("native.csv", 1000, "figure_x", 120, "command clock"),
    ("native.csv", 999, "ml_pu", .75, "load onset"),
    ("native.csv", 1999, "stale_ml_pu", 0, "observer or delay"),
    ("constraint_windows.csv", 1, "terminal_included", 0, "constraint intersections"),
    ("trace.csv", 119, "ml_right", -1.25, "graph half-bin"),
    ("horizon.csv", 10, "second", .5, "horizon corners"),
])
def test_reject_replay_mutation(evidence, tmp_path, file, row, column, value, reason):
    for name in ("native.csv", "constraint_windows.csv", "trace.csv",
                 "graph_boxes.csv", "horizon.csv"):
        copyfile(evidence / name, tmp_path / name)
    _change(tmp_path, file, row, column, value)
    with pytest.raises(ValueError, match=reason):
        independent._check_replay(tmp_path)


def test_common_weights_require_one_feasible_point():
    # Each component can be feasible separately while no common coefficient exists.
    low = np.array([[0., 3.], [0., 2.], [2., 2.]])
    high = np.array([[3., 0.], [2., 0.], [2., 2.]])
    lower, upper, ok = independent._weights(low, high, np.ones(2))
    assert ok.tolist() == [False, True, False]
    assert lower.tolist() == [3., 0., 3.]
    assert upper.tolist() == [-3., 0., -3.]
