"""Independent arithmetic, source integrity and negative controls for the plot review."""

import csv
import json
from itertools import permutations
from math import isfinite

import pytest

from experiments.track_f.followup.sheng import check_figures, model


def _csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _inputs():
    c = json.loads((model.HERE / "input.json").read_bytes())
    anchors = model._load("anchors.csv", c["extraction_sha256"]["anchors.csv"],
                          check_figures.PROBE_HEADER)
    return c, anchors


def test_trace_and_scope(tmp_path):
    r = model.run(tmp_path)
    json.dumps(r, allow_nan=False)
    assert all(v is True for v in r["checks"].values())
    trace = _csv(tmp_path / "trace.csv")
    assert list(trace[0]) == list(r["units"])
    assert len(trace) == 145 and all(isfinite(float(x)) for row in trace for x in row.values())
    assert r["metrics"]["pairs_by_segment"] == [0, 134, 11]
    assert r["metrics"]["pairs_by_panel"] == [37, 46, 25, 37]
    assert r["metrics"]["fig9_unaccounted_inputs"] == 3
    assert "No trained model" in r["scope"]
    # Independent Fig. 12a calibration at x=233. Pixel medians 148 and 152.5.
    row = trace[0]
    assert float(row["axis12"]) == pytest.approx(181 * 60000 / 399)
    assert float(row["measured12"]) == pytest.approx(20 + 89 * 70 / 193.5)
    assert float(row["prediction_minus_measurement"]) == pytest.approx(-4.5 * 70 / 193.5)
    assert float(row["squared13_high"]) == pytest.approx(11 * 35 / 190)
    with pytest.raises(FileExistsError):
        model.run(tmp_path)


def test_orders_and_x_scale_independently(tmp_path):
    m = model.run(tmp_path)["metrics"]
    assert m["best_order"] == [60, 62, 74]
    assert m["variants_with_same_winner"] == 3
    assert m["min_gap_after_mark_shift_degC"] == pytest.approx(7.5305562203)
    assert m["best_balanced_abs_degC"] == pytest.approx(2.67540580755)
    assert m["runner_up_balanced_abs_degC"] == pytest.approx(12.77157756768)
    rows = _csv(tmp_path / "orders.csv")
    for v in range(3):
        orders = [tuple(int(r[k]) for k in ("first", "second", "third"))
                  for r in rows if int(r["variant"]) == v]
        assert len(orders) == 6 and set(orders) == set(permutations([60, 62, 74]))
    # 97 px vs 306 px, measured independently with the two PM x scales.
    assert m["max_matched_index_gap"] == pytest.approx(97 * 60000 / 399 - 306 * 14000 / 295)
    assert m["min_other_index_gap"] > 1800


def test_reversing_segment_labels_changes_best_order():
    c, data = _inputs()
    reversed_data = [[v, p, 2 - j, *rest] for v, p, j, *rest in data]
    ranks, n, _ = model.ranking(c, reversed_data, 0)
    assert n == 206 and ranks[0][1] == (74, 62, 60)
    assert ranks[0][0] == pytest.approx(2.67540580755)


def test_reject_missing_support_or_corrupt_inputs():
    c, data = _inputs()
    with pytest.raises(ValueError, match="shared support"):
        model.ranking(c, [row for row in data if row[1:3] != (0, 1)], 0)
    with pytest.raises(ValueError, match="duplicate"):
        model.ranking(c, data + data, 0)
    with pytest.raises(ValueError, match="ticks"):
        model.reading(50, [43.5, 237, 20, 90])
    with pytest.raises(ValueError, match="SHA-256"):
        model._load("pairs.csv", c["extraction_sha256"]["anchors.csv"], check_figures.PAIR_HEADER)
    with pytest.raises(ValueError, match="notebook SHA-256"):
        check_figures.extract(c, b"", b"", b"", b"")


def test_separate_score_sources_and_peaks(tmp_path):
    m = model.run(tmp_path)["metrics"]
    assert m["label_disagreements_vs_table3"] == {"12": 8, "14": 0, "16": 0, "17": 0}
    assert m["cnn_lower_max_than_fig12_panels"] == 2
    assert len(_csv(tmp_path / "labels.csv")) == 16
    # Read the first height as a squared error before taking the square root.
    assert m["fig13_visible_peaks_degC"][0] ** 2 == pytest.approx(184 * 35 / 190)
    for row in _csv(tmp_path / "peaks.csv"):
        assert float(row["sensitivity_low_c"]) < float(row["peak13_c"])
        assert float(row["peak13_c"]) < float(row["sensitivity_high_c"])


def test_optimized_width_is_a_scalar_observation(tmp_path):
    c, _ = _inputs()
    m = model.run(tmp_path)["metrics"]
    assert m["fig5_best_width"] == pytest.approx(50 + 50 * 106 / 86)
    lower, upper = m["fig5_best_width_range"]
    assert lower < c["table1_ploss_hidden_dim"] < upper < c["fig9_loss_widths"][1]
    assert len(_csv(tmp_path / "widths.csv")) == 8
    assert m["fig5_clusters_below_range"] == 2
