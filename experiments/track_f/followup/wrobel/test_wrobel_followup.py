"""Interval, unit, output-clock and applicability controls for the Wróbel test."""

import json
from fractions import Fraction as Q

import numpy as np
import pytest

from experiments.track_f.audit import bound_inputs
from experiments.track_f.followup.wrobel import bounds, graph, horizon, native, ratios


def data():
    def read(file):
        return json.loads((graph.HERE/file).read_text())

    return bound_inputs("wrobel")[2], read("input.json"), read("fig4.json")


def test_trailing_zero_and_joint_denominator():
    assert ratios.interval("0.00470") == (Q(4695, 10**6), Q(4705, 10**6))
    assert ratios.interval("0.0047")[0] < ratios.interval("0.00470")[0]
    for invalid in (0.00470, "-1.0", "0.00", "1e-3"):
        with pytest.raises(ValueError):
            ratios.interval(invalid)
    pair = [("0.0099", "212.1")]
    for mode in (False, True):
        rows, lo, hi, witness = ratios.row_intervals("0.00470", pair, mode)
        assert (lo <= hi) == bool(witness) == mode
        if not mode:
            assert rows[0][2]-rows[0][-1] == Q(2299, 18780)
    # Each hypothetical interval is possible separately, but incompatible jointly.
    pairs = [("1.0400", "100.0"), ("0.9600", "100.0")]
    assert all(ratios.row_intervals("1.0", [pair])[-1] for pair in pairs)
    assert not ratios.row_intervals("1.0", pairs)[-1]


def test_p_constant_normalization_and_nonmatching_first_order_control():
    paper, _, _ = data()
    F, h, split = bounds.normalize(paper)
    h, base = float(h), float(split)
    actual = np.array(F, dtype=float)
    a, p = .7, 120
    # Algebraic basis change only. Vary ratios on both sides of the split,
    # with unequal T1,T2. These synthetic cases are never treated as paper inputs.
    for t1, t2, tc in ((.3, .1, .0026), (.12, .25, .004)):
        P = t2*tc
        transform = np.array([
            [t1, 0, 0, 0], [0, 0, 1, 0], [-t1/P, -t2/P, 0, 0], [0, 0, 0, base/P],
        ])
        gain = [4*a*p, 4*a*p*t1*(P*p*p-1)/t2,
                (1+t1/t2-t1*tc*(4*a*a+2)*p*p)/tc, -t1*P*p**4]
        matrix = np.array([[0, 0, -1/t1, 0], [0, 0, 1/t2, -1/t2], [1/tc, -1/tc, 0, 0],
                           [0, 0, 0, 0]])
        matrix[:, 0] -= gain
        expected = transform@(np.eye(4)+h*matrix)
        np.testing.assert_allclose(actual@transform, expected, atol=2e-12, rtol=2e-14)
        matrix[3, 0] *= -1
        assert np.max(abs(actual@transform-transform@(np.eye(4)+h*matrix))) > 1


def test_sign_kernel_first_taps_and_weight_interval():
    paper, cfg, _ = data()
    scale = cfg["rules"]["scale"]
    rows = list(bounds.kernels(paper, 5, scale))
    assert [row[0] for row in rows[:4]] == [(scale, scale)]*4
    assert rows[4][0] == (scale-129600000, scale-129600000)
    assert native._interval([0., 0.], [1., -1.], [1.5, 3.], 3.) == (-1.5, 1.5)
    assert native._interval([1.6], [0], [1.5], 3.) is None
    assert native._interval([-2., 2.], [1., 1.], [1., 1.], 3.) is None
    paper["test1"]["initial_pu"][2] = 0
    with pytest.raises(ValueError, match="initial"):
        bounds.assumptions(paper)


def test_drive_selection_and_polarity():
    paper, cfg, raw = data()
    for test, (cols, _, cmd) in enumerate(native.drives(cfg, raw, paper)):
        assert len(cols) == 2000 and cols[[0, 999, 1000, -1]].tolist() == [0, 120, 121, 241]
        assert max(abs(cmd)) <= paper["test1"]["torque_bounds_tests_1_to_3_pu"][test][0]
        assert cmd[0] > 0 and cmd[-1] > 0
    lo, hi, load, _ = graph.boxes(raw, cfg["chart"], paper)
    assert np.all(load[:120] == -205) and np.all(load[120:] == 123)
    good = graph.constrain(lo[0], hi[0], load, 241, 1, .203)
    assert good[-1] == 0 and good[-2] == 28680
    assert graph.constrain(lo[0], hi[0], load, 241, 1, 1.)[-1] > 0
    raw["tests"][0][1][:2] = [150, 130]
    with pytest.raises(ValueError, match="inverted"):
        graph.boxes(raw, cfg["chart"], paper)


def test_terminal_horizon_separation(tmp_path):
    paper, _, _ = data()
    result = horizon.forecast(tmp_path, paper)
    assert result["euler_w2_first_move_at_3"] == "5/4285736"
    assert result["euler_w2_second_move"] == 0 < result["zoh_w2_second_move_at_3"]
    rows = np.genfromtxt(tmp_path/"horizon.csv", names=True, delimiter=",")
    assert np.all((rows["tick"] < 3) == (rows["eq5_index"] == 1))
    assert result["max_native_analytic_pu"] < 1e-8
