"""Input-affine predictions on the stated horizons. No guessed controller weights."""

from fractions import Fraction as Q
from itertools import product

import numpy as np

from experiments.track_f.wrobel.model import Mechanics, _csv
from experiments.track_f.wrobel.reference import mechanical


def exact_euler(initial, moves, case, stand, h):
    """Apply Eq. (1) to the old state at each tick. The held second command is explicit."""
    w1, w2, shaft, load = (Q(str(x)) for x in initial)
    t1, t2, tc = (Q(str(stand[k])) for k in ("t1_s", "t2_s", "tc_s"))
    step = Q(str(h))
    yield w1, w2, shaft
    for i in range(case["N"]):
        u = Q(str(moves[min(i, len(moves)-1)]))
        w1, w2, shaft = (w1+step*(u-shaft)/t1, w2+step*(shaft-load)/t2,
                         shaft+step*(w1-w2)/tc)
        yield w1, w2, shaft


def _three_paths(initial, moves, case, stand, h, plant):
    euler, zoh, native = list(exact_euler(initial, moves, case, stand, h)), [], []
    analytic = np.array(initial, dtype=float)
    si, load = plant.to_si(analytic), analytic[-1]
    for i in range(case["N"]+1):
        zoh.append(analytic[:3])
        native.append(plant.from_si(si, load)[:3])
        if i < case["N"]:
            command = moves[min(i, len(moves)-1)]
            analytic = mechanical(stand, analytic, command, h)
            si = plant.advance(si, command, load, h)
    return np.array([euler, zoh, native], dtype=float)


def forecast(output, paper):
    """Base plus two Markov columns for the absolute moves u0,u1, all output choices."""
    case, stand, h = paper["test1"], paper["stand"], paper["period_s"]
    if (case["N"], case["Nc"]) != (3, 2):
        raise ValueError("test 1 horizons")
    plant = Mechanics(stand)
    initial = case["initial_pu"]
    base = _three_paths(initial, [0, 0], case, stand, h, plant)
    h0, h1 = [_three_paths(initial, u, case, stand, h, plant)-base for u in ([1, 0], [0, 1])]
    step = Q(str(h))
    product_t = Q(str(stand["t1_s"]))*Q(str(stand["t2_s"]))*Q(str(stand["tc_s"]))
    exact = [list(exact_euler(initial, u, case, stand, h))
             for u in ([0, 0], [1, 0], [0, 1])]
    w2 = [[x[1]-z[1] for x, z in zip(t, exact[0], strict=True)] for t in exact[1:]]
    if w2 != [[0, 0, 0, step**3/product_t], [0]*4]:
        raise ArithmeticError("Euler input delay")
    rows, peak, native_error = [], 0., 0.
    for test, (limit, shaft) in enumerate(case["torque_bounds_tests_1_to_3_pu"], 1):
        limits = [case["speed_bound_pu"]]*2+[shaft]
        for m, i, j in product(range(3), range(case["N"]+1), range(3)):
            d = limit*(abs(h0[m, i, j])+abs(h1[m, i, j]))
            point = base[m, i, j]
            rows.append([test, m, i, i*h, j, point, h0[m, i, j], h1[m, i, j],
                         point-d, point+d, limits[j], int(i < case["N"])])
        for u, v in product([-limit, limit], repeat=2):
            x = _three_paths(initial, [u, v], case, stand, h, plant)
            peak = max(peak, float(np.max(abs(x-(base+h0*u+h1*v)))))
            native_error = max(native_error, float(np.max(abs(x[2]-x[1]))))
    _csv(output/"horizon.csv",
         ["test", "method", "tick", "time_s", "state", "base", "first", "second",
          "move_box_min", "move_box_max", "bound", "eq5_index"], rows)
    return {"euler_w2_first_move_at_3": str(w2[0][3]), "euler_w2_second_move": 0,
            "zoh_w2_second_move_at_3": float(h1[1, 3, 1]),
            "max_affine_reconstruction_pu": peak, "max_native_analytic_pu": native_error}
