"""Independent coefficient, native and plotting diagnostics for the Yan follow-up."""

import csv
import json
import math
from fractions import Fraction as Q

import numpy as np
import pytest

from experiments.track_f.followup.yan import gain, model, trajectory
from oeal.foc_io import COLUMNS, run_foc


@pytest.fixture(scope="module")
def replay(tmp_path_factory):
    out = tmp_path_factory.mktemp("yan")
    result = model.run(out)
    return out, result


def _csv(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_direct_rational_torque_and_coefficient_basis():
    # Motor 2 nominal Ld. I=4, t=1/3 -> (-2.4,3.2), cell 85 at z=1/2.
    # Independent literal decimal calculation in source.md.
    terms = list(gain._angular(256))[85][2]
    y, yy, xy, xyy, xyyy, den = [
        sum(Q(value, 2**k) for k, value in enumerate(column)) for column in zip(*terms, strict=True)
    ]
    torque = (
        18
        * (
            Q(".2291") * y
            + 4 * (-Q(".007501") * yy + Q(".02875") * xy)
            - 16 * Q(".002636") * xyy
            - 64 * Q(".0002429") * xyyy
        )
        / den
    )
    assert torque == Q("3.56951245824")
    fit = model._read()[2][2, "nominal"]
    assert fit.torque(-2.4, 3.2) == pytest.approx(float(torque), abs=1e-13)


def test_enclosures_against_independent_angles_and_freeze_values(replay):
    out, result = replay
    spec, _, fits = model._read()
    bins = spec["current_bins"]
    rows = _csv(out / "bounds.csv")
    assert len(rows) == 8 * 4 * bins and all(result["checks"].values())
    angles = np.linspace(-np.pi / 2, np.pi / 2, 8193)
    for (motor, name), fit in fits.items():
        for calibration in ("identified", "nominal"):
            ld1 = fits[motor, calibration].ld
            suffix = "" if calibration == name else "_mixed"
            upper = result["metrics"][f"m{motor}_{name}{suffix}_gain_ceiling_pct"]
            bounds = [
                r for r in rows if float(r["ld_h"]) == fit.ld and float(r["baseline_ld_h"]) == ld1
            ]
            for i in range(bins):
                at_i = [r for r in bounds if int(r["current_bin"]) == i]
                assert {int(r["s_power"]) for r in at_i} == {0, 1, 2, 3}
                limit = max(Q(int(r["ratio_num"]), int(r["ratio_den"])) for r in at_i)
                assert 0 < 100 * (limit - 1) <= Q(str(upper))
                amp = fit.limit * (3 * bins + i + 0.5) / (4 * bins)
                best = max(fit.expanded(amp * np.sin(angles), amp * np.cos(angles)))
                for q0 in np.linspace(0, fit.limit, 9):
                    rho = (fit.lq(q0) - ld1) / fit.flux(q0)
                    x = (1 - math.sqrt(1 + 8 * rho**2 * amp**2)) / (4 * rho)
                    fixed = fit.torque(x, math.sqrt(amp**2 - x**2))
                    assert best / fixed <= float(limit) + 1e-12
    assert result["metrics"]["mixed_ld_gain_pct"] > 2.5


def test_plot_diagnostics_keep_ambiguities(replay):
    out, result = replay
    fig = result["source_comparison"]["figure14"]
    assert fig["dash_counts_in_support"] == [11, 15, 28]
    assert fig["green_max_radius_error_a"] < 0.009
    for (i, name), fit in model._read()[2].items():
        if i == 2:
            # Every compatible black ratio lies within the continuous bound's baseline domain.
            assert (fit.lq(4) - fit.ld) / fit.flux(4) < fig[name]["ratio_lo_per_a"]
            assert fig[name]["ratio_hi_per_a"] < (fit.c - fit.ld) / fit.e
    assert fig["identified"]["flux_lo_wb"] > 0.236
    assert fig["nominal"]["flux_hi_wb"] < 0.2291
    assert fig["identified"]["red_hits"] == 2 and fig["nominal"]["red_hits"] == 28
    support = [int(r["shared_q0_in_support"]) for r in _csv(out / "fig14.csv")]
    assert support == [0] * 8 + [1, 1]
    rows = _csv(out / "trace.csv")
    assert len(rows) == 446 and set(rows[0]) == set(result["units"])
    assert sum(r["in_fit_overlap"] == "0" for r in rows) == 86
    panels = _csv(out / "panels.csv")
    for figure, count, smaller in (("10", 10, 0.02624), ("15", 6, 0.0381), ("16", 5, 0.0329)):
        panel = [r for r in panels if r["figure"] == figure]
        assert {int(r["matched_columns"]) for r in panel} == {count}
        for scheme, base in {(r["scheme"], r["baseline"]) for r in panel}:
            pair = [r for r in panel if (r["scheme"], r["baseline"]) == (scheme, base)]
            assert len(pair) == 2
            assert float(min(pair, key=lambda r: float(r["matched_mae_nm"]))["ld_h"]) == smaller


def test_native_limit_and_negative_controls(tmp_path):
    spec, data, fits = model._read()
    f = fits[1, "identified"]
    table = spec["table1"][0]
    point = model._rating(f, f, table)
    assert point["ceiling_rpm"] < table["rated_rpm"]
    assert point["delivered_v"] == pytest.approx(200 / math.sqrt(3))
    # Mistaking shaft rad/s for electrical rad/s breaks the independent power balance.
    x, q = point["id_a"], point["iq_a"]
    wrong = 1.5 * (point["vd_v"] * x + point["vq_v"] * q - 0.78 * 12**2)
    assert abs(wrong - point["torque_nm"] * 800 * math.pi / 30 * 3) > 100
    with pytest.raises(ValueError, match="standstill"):
        model._rating(f, f, {**table, "dc_link_v": 0})
    with pytest.raises(ValueError, match="fixed parameters"):
        list(gain._bounds(f, f.ld, [(0.02, 0.424)], list(gain._angular(10)), 1))
    spec["pixels"]["14"][0].append(spec["pixels"]["14"][0][0])
    with pytest.raises(ValueError, match="duplicate"):
        trajectory.diagnose(spec, fits, data["motors"][1], tmp_path)
    spec["pixels"]["15b"].reverse()
    with pytest.raises(ValueError, match="coordinates"):
        list(model._panels(spec, data, fits))


def test_native_hold_clock_and_limits(replay):
    out, result = replay
    cases = _csv(out / result["native_cases_file"])
    rows = _csv(out / result["native_trace"])
    assert set(rows[0]) == set(result["native_units"])
    assert len(rows) == 201 * 18 and len(cases) == 18
    for case in cases:
        block = [r for r in rows if r["case_id"] == case["case_id"]]
        assert [int(r["tick"]) for r in block] == list(range(201))
        np.testing.assert_allclose(
            [float(r["time_s"]) for r in block], np.arange(201) * 1e-4, rtol=0, atol=1e-15
        )
        assert int(case["saturated_ticks"]) == sum(float(r["voltage_limited"]) for r in block[:-1])
        assert all(block[-1][name] == block[-2][name] for name in COLUMNS[5:])
        assert float(case["max_residual_a"]) < 1e-9
        assert float(case["max_motion_a"]) > 0.01
        assert float(case["max_wrong_tick_a"]) > 0.001
        if case["motor"] == "1":
            assert float(case["max_wrong_frame_a"]) > 0.001
        else:
            # Independent scalar RL solution for every near-locked axis hold.
            for current, voltage, inductance in (
                ("id_a", "vd_v", "ld_h"),
                ("iq_a", "vq_v", "lq_h"),
            ):
                fraction = -math.expm1(-6 * 1e-4 / float(case[inductance]))
                for old, new in zip(block[:-1], block[1:], strict=True):
                    initial = float(old[current])
                    expected = initial + (float(old[voltage]) / 6 - initial) * fraction
                    assert abs(expected - float(new[current])) < 1e-10
    assert [int(cases[i]["saturated_ticks"]) for i in (0, 3, 6, 12)] == [190, 0, 0, 11]


@pytest.mark.parametrize("number", ["1", "13"])
def test_native_config_roundtrip_with_oeal_file_runner(replay, tmp_path, number):
    out, result = replay
    configs = json.loads((out / result["native_config_file"]).read_text(encoding="utf8"))
    path = tmp_path / "config.json"
    path.write_text(json.dumps(configs[number]), encoding="utf8")
    native, _ = run_foc(path, tmp_path / "case")
    expected = _csv(native)
    actual = [r for r in _csv(out / result["native_trace"]) if r["case_id"] == number]
    assert len(expected) == len(actual) == 201
    assert [{k: r[k] for k in COLUMNS} for r in actual] == expected
