"""Exercise the legacy finite-alphabet fixture only where its native module exists."""

import csv
import importlib.util
import json
import sys
from itertools import product
from shutil import copyfile

import numpy as np
import pytest

from experiments.track_f.followup.legacy_mpc import audit


def _read(path):
    with path.open(newline="") as handle:
        data = list(csv.DictReader(handle))
    return {k: np.array([float(row[k]) for row in data]) for k in data[0]}


@pytest.fixture(scope="module")
def replay(tmp_path_factory):
    if (importlib.util.find_spec("benchmarks") is None
            or importlib.util.find_spec("benchmarks.track_f_synthetic") is None):
        pytest.skip("the native Track F synthetic benchmark is absent at this revision")
    from benchmarks import track_f_synthetic as benchmark

    out = tmp_path_factory.mktemp("legacy-mpc")
    ref = out / "reference"
    trial = out / "audit"
    trial.mkdir()
    benchmark.run(ref)
    profiler = sys.getprofile()
    receipt = audit(benchmark, ref, trial)
    assert sys.getprofile() is profiler
    json.dumps(receipt, allow_nan=False)
    rows = _read(trial / "closed_loop.csv")
    return benchmark, ref, receipt, rows, _read(trial / "candidates.csv")


def test_actual_clock_and_constraints(replay):
    _, ref, receipt, x, _ = replay
    assert list(x) == list(receipt["units"])
    assert receipt["scientific_acceptance"] == "not_evaluated"
    assert receipt["closed_loop_admission"] == "blocked"
    assert all(v is True for v in receipt["checks"].values())
    np.testing.assert_array_equal(x["time_s"], _read(ref / "mechanical.csv")["time_s"])
    np.testing.assert_array_equal(x["target_pu"], np.where(np.arange(250) < 10, 0., .2))
    np.testing.assert_array_equal(x["load_pu"], np.where(np.arange(250) < 80, 0., .2))
    assert x["post_load_pu"][79] == 0 and x["old_load_pu"][80] == .2
    for key in ("w1", "w2", "shaft"):
        np.testing.assert_array_equal(x[f"old_{key}_pu"][1:], x[f"post_{key}_pu"][:-1])
    np.testing.assert_array_equal(x["future_count"], np.r_[np.full(248, 3), 2, 1])
    assert x["time_s"][-1] == pytest.approx(1.245)
    assert x["next_time_s"][-1] == pytest.approx(1.25)
    assert x["pred3_time_s"][-1] == pytest.approx(1.26)
    assert x["predicted_margin_pu"].min() == pytest.approx(.006504691998642231)
    assert x["attained_margin_pu"].min() == pytest.approx(.045725620325740235)
    assert x["post_shaft_pu"][-1] == pytest.approx(.19320403923632767)
    for k in range(250):
        assert x["future_margin_pu"][k] == x["attained_margin_pu"][k:k+3].min()


def test_all_pairs_and_cost_order(replay):
    _, _, receipt, x, trials = replay
    assert list(trials) == list(receipt["candidate_units"])
    assert len(trials["tick"]) == 6250
    assert trials["accepted"].sum() == 6233
    pairs = np.array(list(product(np.arange(-1., 1.25, .5), repeat=2)))
    for k in range(250):
        idx = np.flatnonzero(trials["tick"] == k)
        np.testing.assert_array_equal(np.c_[trials["first_pu"][idx], trials["second_pu"][idx]],
                                      pairs)
        ok = np.ones(25, dtype=bool)
        cost = np.zeros(25)
        for n in (1, 2, 3):
            u = trials[f"pred{n}_w1_pu"][idx]
            v = trials[f"pred{n}_w2_pu"][idx]
            s = trials[f"pred{n}_shaft_pu"][idx]
            ok &= (abs(u) <= .8) & (abs(v) <= .8) & (abs(s) <= .6)
            cost += 3*(u-x["target_pu"][k])**2 + 6*(v-x["target_pu"][k])**2 + .5*s**2
        cost += .03*pairs[:, 0]**2 + .06*pairs[:, 1]**2
        np.testing.assert_allclose(cost, trials["analytic_cost"][idx], atol=1e-13, rtol=0)
        np.testing.assert_array_equal(ok, trials["accepted"][idx])
        win = int(np.argmin(np.where(ok, cost, np.inf)))
        assert trials["selected"][idx].sum() == 1
        assert trials["selected"][idx[win]] == 1
        assert tuple(pairs[win]) == (x["applied_pu"][k], x["second_pu"][k])
        assert cost[win] == pytest.approx(x["cost"][k], abs=1e-13)


def test_command_lag_and_fusion_epoch(replay):
    _, _, receipt, x, _ = replay
    np.testing.assert_array_equal(x["stale_command_pu"], np.r_[0., x["applied_pu"][:-1]])
    for i in range(3):
        np.testing.assert_allclose(x[f"weight_{i}"][1:], x[f"post_weight_{i}"][:-1], atol=1e-14)
    for tag in ("", "post_"):
        fused = sum(x[f"{tag}weight_{i}"]*x[f"bank_{i}_{tag}load_pu"] for i in range(3))
        np.testing.assert_allclose(fused, x[f"fused_{tag}load_pu"], atol=1e-14)
    assert x["fusion_used_next_tick"].sum() == 249 and x["fusion_used_next_tick"][-1] == 0
    for name in ("same_old", "stale_old", "same_post", "stale_post", "fused", "fused_post"):
        mae = np.mean(abs(x[name+"_load_pu"] - x["load_pu"]))
        assert receipt["metrics"][name+"_load_mae_pu"] == pytest.approx(mae)
    assert receipt["metrics"]["same_post_load_mae_pu"] == pytest.approx(.024545355270557147)
    assert receipt["metrics"]["stale_post_load_mae_pu"] == pytest.approx(.041332360134980144)


def test_reject_shifted_reference(replay, tmp_path):
    benchmark, ref, _, _, _ = replay
    copyfile(ref / "summary.json", tmp_path / "summary.json")
    lines = (ref / "mechanical.csv").read_text().splitlines()
    lines[80], lines[81] = lines[81], lines[80]
    (tmp_path / "mechanical.csv").write_text("\n".join(lines) + "\n")
    out = tmp_path / "trial"
    out.mkdir()
    with pytest.raises(ValueError, match="replayed mechanical rows"):
        audit(benchmark, tmp_path, out)
    assert not list(out.iterdir())
