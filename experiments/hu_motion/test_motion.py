"""Reject tampering across the control, switching and coupled physical interfaces."""

import argparse
import math
from pathlib import Path

import numpy as np
from audit import MapCheck, Reference, audit_case  # noqa: E402
from common import BIAS, CFG, SCENARIOS, check, filename, read


def mutations(results, sources):
    case = ("midangle", 0.8, BIAS["candidate"], 2, SCENARIOS["midangle"]["deadtime_s"])
    tuning = read(results / "report.json")["tuning"]["midangle"]
    table = MapCheck(sources / "plant.json.gz", CFG)
    with np.load(results / filename(case), allow_pickle=False) as data:
        z = dict(data)

    def inspect(raw):
        hz = 4 * SCENARIOS["midangle"]["initial_rad_s"] / (2 * math.pi)
        ref = Reference(CFG, hz, 1, "hu_return_edge", tuning["pi_rate"])
        ref.back_calculation = 0.0
        return audit_case(raw, case, table, ref)

    check(inspect(z)["joint_pass"], "registered unseen operating point")
    for key, idx, delta in [
        ("u2a", 8, 1),
        ("word_tick", 16, 1),
        ("compare_b", 19, 1),
        ("bias_q_v", 55, 0.04),
        ("edge_end_s", 62, 2e-8),
        ("edge_blank", 18, 2),
        ("edge_rails", 57, 1),
        ("edge_vdc_v", 61, 0.05),
        ("edge_tw_c", 45, 0.01),
        ("edge_speed_rad_s", 100, 0.01),
        ("edge_flux_beta_wb", 74, 5e-6),
        ("edge_torque_nm", 80, 0.002),
        ("edge_r_ohm", 49, 0.01),
    ]:
        altered = {**z, key: z[key].copy()}
        altered[key][idx] += delta
        try:
            inspect(altered)
        except ValueError:
            continue
        raise AssertionError("tampering accepted: " + key)
    print("Rejected 13 independent raw-channel mutations")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("--sources", type=Path, required=True)
    a = p.parse_args()
    mutations(a.results, a.sources)
