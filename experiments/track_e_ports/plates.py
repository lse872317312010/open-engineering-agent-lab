"""Independent pole-plate comparison, Zhang Figs. 5, 7–9 and Tables 1–5."""

import math
from pathlib import Path

import numpy as np

from benchmarks.track_e import zhang
from oeal.paper_source import read_json

PLATES = read_json(Path(__file__).with_name("poles.json"))
DAMPING = (0.75, 0.85, 0.95)
RATIO = {5: 0.75, 7: 0.5, 8: 0.75, 9: 1.0}
TABLES = {
    # R, Table 1 pair, Table 2 lower endpoint, Table 4 in printed order, Table 5 pair.
    1: ((0.354, 0.5), 0.707, (0.667, 0.333, 0.596, 0.294, 0.544, 0.263), (1.189, 1)),
    0.75: ((0.265, 0.375), 0.595, (0.480, 0.250, 0.434, 0.221, 0.399, 0.197), (1.150, 1)),
    0.5: ((0.177, 0.25), 0.466, (0.308, 0.167, 0.282, 0.147, 0.262, 0.132), (1.107, 1)),
}


def table_checks():
    values = []

    def row(table, ratio, a, key, ink, v):
        values.append(
            dict(
                table=table,
                R=ratio,
                a=a,
                key=key,
                ink=ink,
                equation=v,
                within_0005=abs(ink - v) <= 0.0005,
            )
        )

    for r, (ip, lo, pairs, radii) in TABLES.items():
        for a, y in zip((0.707, 0.5), ip, strict=True):
            row(1, r, a, "b_ip", y, r / (4 * a))
        row(2, r, None, "a_min", lo, (math.sqrt(1 + r) + math.sqrt(r) - 1) / 2)
        for j, a in enumerate(DAMPING):
            for s, ipf in enumerate((True, False)):
                law = "ipf" if ipf else "ip"
                m = zhang.design(r, a, 1.0, 1.0, ipf)
                if ipf and r == 0.75:
                    for k, ink in zip(
                        ("zeta2", "radius_rad_s", "td_s", "ki_nm_per_rad", "kp_nms_per_rad"),
                        zhang.TABLE3[a],
                        strict=True,
                    ):
                        row(3, r, a, k, ink, m[k])
                row(4, r, a, "b_" + law, pairs[2 * j + s], m["zeta2"])
                if not j:
                    row(5, r, None, "q_" + law, radii[s], m["radius_rad_s"])
    return values


def roots(r, a, ipf, mode):
    """Characteristic denominator directly from the torque port with wa=Jm=1."""
    g = zhang.design(r, a, 1.0, 1.0, ipf)
    td, ki, kp = g["td_s"], g["ki_nm_per_rad"], g["kp_nms_per_rad"]
    if mode != "equations" and ipf:
        if r != 0.75 or mode not in ("printed", "kp_only"):
            raise ValueError("unsupported printed design")
        kp = zhang.TABLE3[a][-1]
        if mode == "printed":
            td, ki = zhang.TABLE3[a][2:4]
    return np.roots([td, 1.0, td * (1 + r) + kp, 1 + r + ki, kp, ki])


def plate(n, mode):
    meta = PLATES[str(n)]
    left, right, top, bottom = meta["frame"]
    series = [(a, True) for a in DAMPING] if n == 5 else [(0.95, False), (0.95, True)]
    z = np.concatenate([roots(RATIO[n], a, ipf, mode) for a, ipf in series])
    xy = np.column_stack(
        (right + (right - left) * z.real / 1.5, (bottom + top) / 2 - (bottom - top) * z.imag / 3)
    )
    # Only one ink mark for all three coincident real roots in Fig. 5.
    dist = np.max(abs(xy[:, None, :] - np.asarray(meta["xy"])[None, :, :]), axis=2)
    fwd, back = dist.min(axis=1), dist.min(axis=0)
    return dict(
        figure=n,
        mode=mode,
        root_count=len(z),
        marker_count=len(back),
        matched_roots=int(np.sum(fwd <= 4)),
        matched_markers=int(np.sum(back <= 4)),
        max_linf_px=float(max(max(fwd), max(back))),
        root_pixels_xy=xy.tolist(),
        nearest_px=fwd.tolist(),
    )


def report():
    return dict(
        tables=table_checks(),
        plates=[
            plate(n, mode)
            for n, r in RATIO.items()
            for mode in (("equations", "kp_only", "printed") if r == 0.75 else ("equations",))
        ],
        budget_px=4,
        rule="two-sided support at max norm. Fig.5 real poles overprint.",
    )
