"""Eq. 25 necessary bounds independent of the direct comparator and command smoothing."""

from itertools import combinations, product

import numpy as np
from benchmarks.track_e import kahsay as k

from transfer import OBSERVERS, separated, variation

# Rows of Tables 2-4 in [motor speed, load speed, shaft torque, motor torque] order.
TABLES = {
    "f5": [[.0031, .0042, .0305, .0398], [.0016, .0019, .0199, .0206],
           [.0045, .0060, .0812, .0856]],
    "f7": k.TABLES,
    "f9": [[.0033, .0044, .0282, .0368], [.0031, .0032, .0177, .0217],
           [.0062, .0070, .0725, .0791]],
}
GAINS = {"f5": k.F5, "f7": k.F7, "f9": k.F9}
MODES = {"state" if p is None else f"p{int(p)}": (p, False) for p in OBSERVERS}
MODES["drawn90"] = (k.P, True)
N = k.LAST+1


def pair(left, right, minimum):
    """Any common nondecreasing request from 0 to <= 0.5, even between grid points."""
    r, load, model = left
    r2, load2, model2 = right
    speed_term = np.abs(r-r2).mean(axis=0)
    load_term = np.abs(load-load2).mean(axis=0)
    correction, residual, abscissa = variation(model, model2)
    total = speed_term + load_term + correction/N
    return dict(step_term_pu=speed_term.tolist(), load_term_pu=load_term.tolist(),
                off_grid_allowance_pu=(correction/N).tolist(), upper_pu=total.tolist(),
                missing_pu=np.maximum(0, minimum-total).tolist(),
                lyapunov_residual=float(residual), pole_abscissa_per_s=float(abscissa))


def assess():
    """Conditional numeric bounds. No fit, step timing, panel calibration, or comparator gains."""
    result = dict(doi=k.DOI, order=k.COLUMNS[5:9], published_pu=TABLES,
                  rounded_table_entry_radius_pu=.00005, samples=N,
                  command="common nondecreasing, zero to at most 0.5 p.u.",
                  opposing_load="0.65 p.u. at 1.5 s, held",
                  scope="Continuous LTI hypotheses and zero state at Table 5 printed gains. "
                        "Numerical variation bound, no interval guarantee.",
                  raw_layout="rows t_k=0.0005*k seconds. R is 0.5 step only, "
                             "L is load only. Columns in order, numerical p.u.",
                  cases={})
    arrays = {}
    for j, t2 in enumerate(k.T2_CASES):
        models = {}
        for label, gains in GAINS.items():
            for mode, (p, drawn) in MODES.items():
                inputs = separated(t2, gains, p, 0., printed=drawn)
                models[label, mode] = inputs
                key = f"{j+1}x_{label}_{mode}"
                arrays[key+"_R"], arrays[key+"_L"] = inputs[:2]
        for a, b in combinations(GAINS, 2):
            # Reverse triangle after allowing half a unit in the last place on each MAE.
            gap = abs(np.array(TABLES[a][j])-TABLES[b][j])
            minimum = np.maximum(gap - 2*result["rounded_table_entry_radius_pu"], 0.)
            cases = {x+"_"+y: pair(models[a, x], models[b, y], minimum)
                     for x, y in product(MODES, repeat=2)}
            shared = [cases[x+"_"+x]["upper_pu"] for x in MODES]
            mixed = [v["upper_pu"] for v in cases.values()]
            result["cases"][f"{j+1}x_{a}_{b}"] = dict(
                t2_s=t2, printed_difference_pu=gap.tolist(), minimum_pu=minimum.tolist(),
                max_shared_pu=np.max(shared, axis=0).tolist(),
                max_any_pair_pu=np.max(mixed, axis=0).tolist(), pairs=cases,
            )
    return result, arrays
