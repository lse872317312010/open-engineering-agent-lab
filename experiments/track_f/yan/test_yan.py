"""Independent references and deliberate failures for the Yan static reconstruction."""

import csv
import json
from dataclasses import replace
from math import hypot, pi, sqrt
from pathlib import Path

import pytest

from experiments.track_f.yan.model import Fit, current_pair, eq21, run
from oeal.models import pmsm


@pytest.fixture
def inputs():
    return json.loads(Path(__file__).with_name("input.json").read_text(encoding="utf8"))


def test_printed_coefficients_and_fixed_saliency_solution(inputs):
    # Evaluate Eqs. (14) and (15) at the current of Figs. 3 and 6.
    motor = Fit.read(inputs["motors"][0])
    assert motor.flux(2) == pytest.approx(0.42282)
    assert motor.lq(2) == pytest.approx(0.04711696)
    for m in inputs["motors"]:
        fixed = Fit.read(m).scheme(1)
        delta = m["c_h"] - m["ld_h"]
        psi = m["e_wb"]
        for current in m["phase_peak_a"]:
            x, q = current_pair(fixed, current)
            # Substituting q²=I²-x² reduces Eq. 20 to a different quadratic.
            expected = (psi - sqrt(psi**2 + 8 * delta**2 * current**2)) / (4 * delta)
            assert x == pytest.approx(expected, abs=1e-11)
            assert hypot(x, q) == pytest.approx(current, abs=1e-11)


def test_negative_controls_and_branch_limit(inputs):
    motor = Fit.read(inputs["motors"][0])
    with pytest.raises(ValueError, match="discriminant"):
        eq21(*motor.abc(12))  # Freezing q at Is breaks the equation.
    with pytest.raises(ValueError, match="fit"):
        replace(motor, ld=26.24)  # mH treated as H
    with pytest.raises(ValueError, match="fit"):
        replace(motor, d=float("nan"))
    for bad in (-1, 12.01, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="current"):
            current_pair(motor, bad)
    assert current_pair(motor, 0) == (0, 0)
    # Synthetic algebra-only limit, no new motor parameters.
    assert eq21(0, 2, 1) == -0.5
    assert eq21(1e-18, 2, 1) == pytest.approx(-0.5)


def test_numeric_replay_and_source_disagreements(inputs, tmp_path):
    report = run(inputs, tmp_path)
    assert all(report["checks"].values()), report["checks"]
    with (tmp_path / "trace.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 102
    assert set(report["units"]) == set(rows[0])
    for row in rows:
        grid_step = pi * float(row["phase_peak_a"]) / 32768
        assert abs(float(row["id_a"]) - float(row["grid_id_a"])) <= grid_step
    for fixed, varying_lq, both in zip(rows[::3], rows[1::3], rows[2::3], strict=True):
        # A common fully varying map must score the full optimum at least as high.
        assert float(both["torque_nm"]) + 1e-10 >= max(
            float(fixed["torque_nm"]), float(varying_lq["torque_nm"])
        )
    assert float(rows[-1]["id_a"]) == pytest.approx(-1.5666309607, abs=1e-9)
    assert float(rows[-1]["iq_a"]) == pytest.approx(3.6804439179, abs=1e-9)
    assert int(rows[-1]["within_fit_overlap"]) == 0
    assert float(rows[-1]["torque_nm"]) == pytest.approx(3.8809167565, abs=1e-9)
    refs = report["source_comparison"]
    assert refs["identification"]["ld_printed_pi_h"] == pytest.approx(0.02624252381)
    assert refs["identification"]["ld_exact_pi_h"] == pytest.approx(0.02622921997)
    assert refs["identification"]["figure5b_assumed_electrical_rad_s"] == pytest.approx(60 * pi)
    assert refs["identification"]["figure6_fit_minus_marker_h"] == pytest.approx(-3.304e-5)
    assert refs["fit_markers"]["4"]["count"] == 13
    assert sum(x["count"] for x in refs["fit_markers"].values()) == 40
    assert not refs["figure14"]["3"]["id_a"]["within_5px"]
    assert refs["figure14"]["3"]["nominal_ld_id_a"]["within_5px"]
    assert refs["figure14"]["3"]["interior_iq_a"] == pytest.approx(3, abs=0.01)
    assert not refs["figure14"]["3"]["interior_id_a"]["within_5px"]
    assert refs["figure14"]["3"]["interior_nominal_ld_id_a"]["within_5px"]
    assert not refs["torque_endpoints"]["10c"]["within_5px"]
    assert refs["torque_endpoints"]["15b"]["within_5px"]
    assert not refs["torque_endpoints"]["16c"]["within_5px"]
    json.dumps(report, allow_nan=False)


def test_independent_reference_catches_native_torque_fault(inputs, tmp_path, monkeypatch):
    original = pmsm.electromagnetic_torque
    monkeypatch.setattr(pmsm, "electromagnetic_torque", lambda s, p: 2 * original(s, p))
    report = run(inputs, tmp_path)
    assert not report["checks"]["native_vs_equation17"]


def test_unobservable_voltage_and_bad_plot_calibration(inputs, tmp_path):
    inputs["motor1_identification"]["speed_rpm"] = 0
    with pytest.raises(ValueError, match="unobservable"):
        run(inputs, tmp_path)
    inputs["motor1_identification"]["speed_rpm"] = 600
    inputs["trajectory14"]["interior_y_px"] = -1
    with pytest.raises(ValueError, match="calibration"):
        run(inputs, tmp_path)


def test_exact_polynomial_from_unexpanded_torque(inputs, tmp_path):
    """Rebuild the derivative by the chain rule at 13 distinct rational points."""
    from fractions import Fraction as Q
    from itertools import pairwise

    result = run(inputs, tmp_path)
    cert = result["source_comparison"]["angular_bounds"]
    assert cert["nonzero_circles"] == 96 and cert["zero_points"] == 6
    assert cert["max_interval_width_nm"] < 1e-9
    assert cert["scheme_torques_outside_intervals"] == 0
    with (tmp_path / "angular_bounds.csv").open(newline="") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 96
    for row in rows:
        amp = Q(row["phase_peak_a"])
        motor = Fit.read(inputs["motors"][int(row["motor"])-1]).scheme(int(row["scheme"]))
        a, b, c, d, e, ld = (Q(str(x)) for x in (
            motor.a, motor.b, motor.c, motor.d, motor.e, motor.ld))
        coeff = [int(row[f"z{k}"]) for k in range(13)]
        signs = [x > 0 for x in coeff if x]
        assert signs[0] and not signs[-1] and sum(x != y for x, y in pairwise(signs)) == 1
        factor = Q(coeff[0]) / ((a*amp**2 + b*amp + c-ld)*amp**2)
        assert factor > 0
        for z in range(13):
            t = Q(z, 1+z)
            x = -2*amp*t/(1+t*t)
            q = amp*(1-t*t)/(1+t*t)
            assert x*x + q*q == amp*amp
            dq = -x/q
            flux = d*q+e
            delta = ld - (a*q*q+b*q+c)
            grad = dq*(flux+delta*x) + q*(d*dq+delta-x*(2*a*q+b)*dq)
            expected = factor*(-q*grad)*((1+z)**2+z*z)**4*(1+z)**4
            assert sum(p*z**k for k, p in enumerate(coeff)) == expected


def test_polynomial_rejects_wrong_root_and_wrong_sign(inputs):
    from fractions import Fraction as Q

    from experiments.track_f.yan.maximum import _bracket, _coefficients

    m = Fit.read(inputs["motors"][1])
    law = tuple(Q(str(x)) for x in (m.a, m.b, m.c, m.d, m.e, m.ld))
    amp = Q(4)
    coeff = _coefficients(amp, law)
    with pytest.raises(ValueError, match="stationary bracket"):
        _bracket(amp, law, (Q(-1), Q(3)), coeff, 3)
    coeff[0] *= -1
    with pytest.raises(ValueError, match="one variation"):
        _bracket(amp, law, (Q(-1), Q(3)), coeff, 3)


def test_red_curve_marks_and_inverse_check(inputs, tmp_path):
    comparison = run(inputs, tmp_path)["source_comparison"]["figure14_red_sweep"]
    assert comparison["nominal_closer"] == comparison["visible_rows"] == 162
    assert comparison["nominal_within_5px"] == 162 and comparison["identified_within_5px"] == 19
    assert comparison["identified_mae_a"] == pytest.approx(.13866275, abs=1e-8)
    assert comparison["nominal_mae_a"] == pytest.approx(.00710418, abs=1e-8)
    assert comparison["implied_ld_median_h"] == pytest.approx(.03836628, abs=1e-8)
    fit = Fit.read(inputs["motors"][1])
    with (tmp_path / "scheme3_figure14.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len({row["y_px"] for row in rows}) == len(rows) == 162
    for row in rows:
        q = float(row["iq_a"])
        apparent = replace(fit, ld=float(row["implied_ld_h"]))
        assert 1 <= q <= 3.5
        assert apparent.direct_at_q(q) == pytest.approx(float(row["observed_id_a"]), abs=1e-12)
