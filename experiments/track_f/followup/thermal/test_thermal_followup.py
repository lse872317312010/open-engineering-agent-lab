"""Conditional architecture, pixel provenance and synthetic component checks."""

import csv
import json
from decimal import Decimal

import numpy as np
import pytest

from experiments.track_f.followup.thermal import model
from experiments.track_f.followup.thermal.check_sources import verify


def test_count_and_compact_shapes():
    assert model.counts((9, 16, 4), (9, 2, 15)) == (256, 37, 297)
    for g in range(1, 16):
        _, _, total = model.counts((9, 109, 3, 4), (9, 2, 2, g))
        assert total == 1466 + 3 * g != 1525
    assert model.compact(9) == [
        ((9, 2, 4), (9, 1, 9)),
        ((9, 1, 3, 4), (9, 1, 9)),
    ]
    assert model.compact(14) == [((9, 1, 1, 4), (9, 1, 1, 14))]
    assert model.compact(15) == [
        ((9, 1, 4), (9, 1, 1, 15)),
        ((9, 1, 1, 4), (9, 1, 15)),
    ]


def test_saved_pixel_calibration_and_negative_controls(tmp_path):
    cfg = json.loads((model.HERE / "input.json").read_bytes())
    fig = cfg["observations"]["figure10"]
    m = model._plot(fig, tmp_path / "fig.csv")
    assert m["hpo_center_size"] == pytest.approx(1525.31804, abs=0.001)
    assert m["hpo_gap_1511_px"] > 1 and abs(m["hpo_gap_1525_px"]) < 0.05
    assert abs(m["hpo_center_mse_k2"] - 2.87) < 0.002
    # The third column should change class when the two input channels are swapped.
    strip = fig["columns_green_blue"][2]
    strip[1], strip[2] = strip[2], strip[1]
    assert model._plot(fig, tmp_path / "swapped.csv")["digitized_pruned"][2] == 0
    with pytest.raises(ValueError, match="raster"):
        model._center(0, [0, 0])
    (tmp_path / "pareto.png").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify(tmp_path)


def test_expansion_after_activation():
    cfg = json.loads((model.HERE / "input.json").read_bytes())
    medians = cfg["observations"]["medians"]
    pruned = {k: g for k, g in medians.items() if k not in cfg["figure11_dashed"]}
    actual = model.expand_conductances(dict(reversed(list(pruned.items()))))
    # PM–SY, PM–ST, PM–SW, SW–A, SW–C and A–C have no output.
    assert np.flatnonzero(actual == 0).tolist() == [0, 1, 2, 12, 13, 14]
    assert actual[8] == medians["SY-C"] and actual[3] == medians["PM-A"]
    for bad in ({}, {"SY-PM": 1}, {"PM-ST": -1}, {"PM-ST": np.nan}, {"PM-ST": [1]}):
        with pytest.raises(ValueError):
            model.expand_conductances(bad)


def test_trace_with_independent_decimal_reference(tmp_path):
    result = model.run(tmp_path)
    assert all(v is True for v in result["checks"].values())
    json.dumps(result, allow_nan=False)
    with (tmp_path / "trace.csv").open() as src:
        rows = list(csv.DictReader(src))
    assert len(rows) == 201
    assert list(rows[0]) == list(result["units"])
    assert [float(r["time_s"]) for r in rows] == [0.5 * k for k in range(201)]
    # Native winding port from just two surviving boundary links. Independent
    # decimal arithmetic uses the benchmark temperatures before any update.
    d = Decimal
    q = (d("0.4454260468482971") * (50 - 90) + d("0.03713080286979675") * (40 - 90)) / 200
    assert abs(d(rows[0]["pruned_winding"]) - q) < d("1e-16")
    assert result["metrics"]["max_removed_linf"] == pytest.approx(0.083088946342, abs=1e-12)
    for row in rows:
        assert float(row["removed_linf"]) <= float(row["bound"])
        assert float(row["port_error"]) <= 1e-14
        assert float(row["balance_error"]) <= 1e-14
    with (tmp_path / result["native_trace"]).open() as src:
        native = list(csv.DictReader(src))
    assert len(native) == 200 and list(native[0]) == list(result["native_units"])
    for k, row in enumerate(native):
        assert float(row["time_s"]) == k * 0.5 and float(row["next_time_s"]) == (k + 1) * 0.5
        assert int(row["input_row"]) == k + 1 and int(row["target_row"]) == k + 2
        for name in ("winding", "core", "junction", "board"):
            assert row[f"torch_next_pre_{name}_c"] == row[f"measured_post_{name}_c"]
    first = native[0]
    assert float(first["measured_post_junction_c"]) == 62.5
    assert float(first["blind_post_junction_c"]) == 40.0
    # The junction rate is (15 + (board - junction)/0.8)/0.5. MATLAB
    # starts from the second native state and uses the first input.
    j2, b2 = float(first["native_next_junction_c"]), float(first["native_next_board_c"])
    expected = j2 + 15 + (b2 - j2) / 0.8
    assert float(first["matlab_post_junction_c"]) == pytest.approx(expected, abs=1e-12)
    assert result["metrics"]["max_matlab_seed_effect_k"] > 7


def test_reject_wrong_source_setting(tmp_path):
    cfg = json.loads((model.HERE / "input.json").read_bytes())
    cfg["exchange"]["temperature_scale_c"] = 100
    with pytest.raises(ValueError, match="scale"):
        model._trace(cfg, [], tmp_path / "bad.csv")
    cfg["figure11_dashed"][0] = "SY-C"
    with pytest.raises(ValueError, match="mask"):
        model._trace(cfg, [], tmp_path / "bad2.csv")
    bad = tmp_path / "other.ipynb"
    bad.write_bytes(b"arbitrary bytes")
    with pytest.raises(ValueError, match="unrecognized"):
        model.validate_observations(bad)
