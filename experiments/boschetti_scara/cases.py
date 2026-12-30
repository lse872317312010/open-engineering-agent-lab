"""Fixed interventions, separate from physical claims and from presentation."""

import csv
import math
from statistics import mean, median

from benchmarks import paper_replay_evidence as evidence
from oeal.paper_source import read_json

from . import model as m
from . import reference as ref
from .model import H, P
from .reference import close, require

CHART_SHA256 = "ab2d9bb114d694856ef225412c546b9f927e5336eb366d354d38e75d53262b49"
# SI motor rad/s, motor rad/s, N downward, Nm twist. Synthetic basis/sign cases,
# counter-rotation for each convention and three reported masses as axial loads.
PORTS = (
    (0.0, 0.0, -12.0166, 0.0),
    (1.0, 0.0, 1.0, 0.0),
    (0.0, 1.0, 1.0, 0.0),
    (0.0, 1.0, 0.0, 1.0),
    (-0.375, 12.5, -12.0166, 0.0),
    (-1.0, 0.03, -12.0166, 0.0),
    (0.375, -12.5, 12.0166, -0.1),
    (0.375, 12.5, -2.24 * 9.80665, 0.1),
    (-0.375, -12.5, -3.32 * 9.80665, -0.1),
)


def port_run(root, name):
    inputs = [m.sample(*row) for row in PORTS]
    folder = root / name
    receipt, cols, raw = evidence.replay(folder, m.PAPER, m.source(), m.specification(name), inputs)
    rows, errors = [], []
    for case, sample, row in zip(PORTS, inputs, raw, strict=True):
        out = {k[7:]: v for k, v in zip(cols, row, strict=True) if k.startswith("output.")}
        checks, err = ref.ports(name, P, sample, out)
        close(case[2], checks[2], "reduced force conversion")
        rows.append(checks)
        errors.append(err)
    with (folder / "independent.csv").open("x", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(
            [
                (
                    "down_m_s spin_rad_s axial_n twist_nm t3_nm t4_nm "
                    "power_w residual_w omit_cross_w"
                ).split(),
                *rows,
            ]
        )
    # Match the measured torque to the independent transpose, on a common force.
    t0, target, g, mass = P["Gravity"]
    t3, t4 = rows[0][4:6]
    force = t0 * target / t3
    fit = abs(force - target) <= 0.00005 and abs(-force / g - mass) <= 0.00005
    require(fit == (name == "reciprocal"), "gravity discrimination")
    require(abs(rows[4 if fit else 5][0]) < 1e-16, "counter-rotation failed")
    require(abs(rows[2][8]) > 1e-6, "missing reaction not detected")
    return dict(
        receipt=receipt,
        errors_by_signal={k: max(e[k] for e in errors) for k in errors[0]},
        work_error_w=max(abs(r[7]) for r in rows),
        missing_cross_max_w=max(abs(r[8]) for r in rows),
        eq41_implied_n=force,
        implied_kg=-force / g,
        matches_42_43=fit,
        motors_at_reported_force_nm=[t3, t4],
        projected_rotor=ref.inertia(name, P),
    )


def _bracket(p):
    """Decimal signs bracket a counterexample boundary. Only near-zero behavior."""
    lo, hi = 1e-10, 0.001
    if ref.friction(p, lo) > 0:
        return None
    require(ref.friction(p, hi) > 0, "no positive endpoint")
    for _ in range(38):
        mid = (lo + hi) / 2
        if ref.friction(p, mid) < 0:
            lo = mid
        else:
            hi = mid
    require(ref.friction(p, lo) < 0 <= ref.friction(p, hi), "root signs")
    return [lo, hi]


def angular(i):
    p, q = P[f"T3.{i}"], P[f"T7.{i}"]
    d = p[-1]
    x = {d * k / 64 for k in range(1, 65)}
    x.update((p[7], math.nextafter(d, 0.0), d, math.nextafter(d, math.inf), 1.05 * d))
    # Include ±limits and adjacent binary64 values. No interpolation at the jumps.
    broad = []
    for v in sorted(x | {-v for v in x} | {0.0}):
        t = m.friction(i, v)
        dec = ref.friction(p, v)
        close(t, dec, "Eq45")
        close(t, -m.friction(i, -v), "odd symmetry")
        require(v * t >= 0, "negative dissipation")
        broad.append([v, t, dec, t / P["N"][i - 1], v * t])
    micro = []
    near = {1e-10, 1e-5, *(k * 1.25e-6 for k in range(1, 101))}
    for v in sorted(near | {-v for v in near} | {0.0}):
        t, u = m.friction(i, v), m.optimized_probe(i, v)
        r, s = ref.friction(p, v), ref.friction(q, v)
        close(t, r, "Table 3 low-speed")
        close(u, s, "Table 7 low-speed")
        micro.append([v, t, u, r, s, v * t, v * u])
    # At one Stribeck scale, (exp(-x))**k is a discriminating negative
    # control unless k=1. Do not infer exponent placement from chart agreement.
    delta = m.friction(i, p[7]) - ref.friction(p, p[7], wrong_exponent=True)
    require((abs(delta) > 1e-5) == (i != 4), "wrong exponent sensitivity")
    bracket = _bracket(q)
    require((bracket is None) == (i == 3), "Table 7 sign diagnostic")
    results = dict(
        bound_factor=ref.passive_bound(p),
        limit_rad_s=d,
        t3_zero_jump_nm=2 * p[6] - p[0],
        t7_zero_jump_nm=2 * q[6] - q[0],
        positive_tail_jump_nm=p[9] - m.friction(i, d),
        exponent_difference_nm=delta,
        t7_root_rad_s=bracket,
        t7_min_probe_w=min(r[-1] for r in micro),
        decimal_max_nm=max(
            [abs(r[1] - r[2]) for r in broad]
            + [abs(r[j] - r[j + 2]) for r in micro for j in (1, 2)]
        ),
    )
    return results, {
        f"curve{i}": ("speed_rad_s t3_nm decimal_nm divided_nm resisting_w", broad),
        f"near{i}": ("speed_rad_s t3_nm t7_nm decimal3_nm decimal7_nm power3_w power7_w", micro),
    }


def coupled():
    """Two placements under reciprocal gearing. Compare to a matrix per hypothesis."""
    rows = []
    g = ref.motor_map("reciprocal", P)
    for w3, w4, _, _ in PORTS:
        pair = []
        for key in ("axial", "nut"):
            r = m.coupled_friction(w3, w4, coordinate=key)
            matrix = g.copy()
            matrix[0] *= math.tau / 0.020
            if key == "nut":
                matrix[0, 1] = 0
            v = matrix @ [w3, w4]
            # At exact counter-rotation analytical speed is zero. Floating
            # multiplication order must not select the sign of a discontinuity.
            if key == "axial" and w3 * 100 == -3 * w4:
                close(v[0], 0.0, "counter-rotation residual")
                v[0] = 0.0
            f = [ref.friction(P["T3.3"], float(v[0])), ref.friction(P["T3.4"], float(v[1]))]
            tm = matrix.T @ f
            for k, x in zip(
                ("v3_rad_s", "v4_rad_s", "motor3_nm", "motor4_nm", "resisting_w", "motor_w"),
                [*v, *tm, v @ f, tm @ [w3, w4]],
                strict=True,
            ):
                close(r[k], float(x), key + " " + k)
            require(r["resisting_w"] >= 0, "drag power")
            pair.extend(
                [r["v3_rad_s"], r["motor3_nm"], r["motor4_nm"], r["resisting_w"], r["motor_w"]]
            )
        rows.append([w3, w4, *pair])
    require(
        rows[1][3] == rows[1][8]
        and rows[1][6] == rows[1][11]
        and rows[1][4] > rows[1][9]
        and rows[4][3] == 0
        and rows[4][8] < 0,
        "friction placement witness",
    )
    columns = "w3_rad_s w4_rad_s " + " ".join(
        k + "_" + a
        for k in ("axial", "nut")
        for a in ("v3_rad_s", "t3_nm", "t4_nm", "required_w", "motor_w")
    )
    return columns, rows


def payload():
    t0, _, g, _ = P["Gravity"]
    eta, k = P["Offsets"]
    masses = P["Payload"]
    rows = []
    for mass in masses:
        t3, t4 = m.holding(mass)
        close(t3, -0.0255 - mass * 9.80665 / (0.8237 * 1.5 * math.tau / 0.020), "Eq48")
        close(t4, -0.0039 * mass, "Eq49")
        rows.append(
            [mass * g, t3, t4, t3 - t0, -mass * g * H / P["N"][2], -mass * g * H / P["N"][3]]
        )
    increments = [(masses[i + 1] - masses[i]) * g * H / P["N"][2] for i in range(2)]

    def ratios(delta):
        return [a / (b + delta) for a, b in zip(increments, P["Steps3"], strict=True)]

    bounds = [mean(ratios(d)) for d in [0.00005, -0.00005]]
    require(
        bounds[0] < eta < bounds[1] and abs(mean(ratios(0)) - eta) > 0.00005, "rounded efficiency"
    )
    steps4 = [rows[i + 1][2] - rows[i][2] for i in range(2)]
    require(steps4[1] < 0 < P["Steps4"][1], "Eq49 sign")
    # Negative intervention. Treating empirical *static* offsets as a moving
    # two-port would imply sign-reversing work at zero vertical speed.
    w3, w4 = -P["N"][2], P["N"][3]
    spurious = (rows[1][1] - t0) * w3 + rows[1][2] * w4
    require(spurious < 0, "offset as moving loss")
    close(w3 * rows[1][4] + w4 * rows[1][5], 0.0, "ideal load has zero pure-spin power")
    results = dict(
        pure_spin_offset_misuse_w=[spurious, -spurious],
        eta_increments=ratios(0),
        mean_eta=mean(ratios(0)),
        printed_eta=eta,
        eta_rounding_interval=bounds,
        k4_nm_kg=k,
        steps4_nm=steps4,
        signed_printed_steps4_nm=P["Steps4"],
        predicted_steps3_nm=[-x / eta for x in increments],
        measured_step3_magnitudes_nm=P["Steps3"],
    )
    return results, ("weight_n hold3_nm hold4_nm offset3_nm ideal3_nm ideal4_nm", rows)


def charts():
    path = m.HERE / "figures.json"
    require(evidence.digest(path) == CHART_SHA256, "figure readings changed")
    raw = read_json(path)
    f7 = {i: [] for i in range(1, 5)}
    f8 = {}
    for panel, deg, channel, x, low, high, y, count in raw["picks"]:
        x0, dx, vmax, y0, scale = raw["grid"][panel]
        require(
            round(x0 + dx * deg / vmax) == x and count > 0 and low <= y <= high, "grid calibration"
        )
        v = math.radians(deg)
        value = (y0 - y) / scale
        if panel < 8:
            i = panel % 4 + 1
            t = m.friction(i, v)
            close(t, ref.friction(P[f"T3.{i}"], v), "Fig7 model evaluation")
            n = P["N"][i - 1]
            f7[i].append([v, value, t / n, t, m.friction(i, v / n) / n, 1 / scale])
        else:
            f8.setdefault((panel - 5, v), {})[channel] = value
    streams, metrics = {}, {}
    for i, rows in f7.items():
        errs = [mean(abs(r[1] - r[k]) for r in rows) for k in (2, 3, 4)]
        require(errs[0] < min(errs[1:]), "scaling contrast")
        metrics[f"fig7_{i}"] = dict(
            n=len(rows),
            divided_mae_nm=errs[0],
            unscaled_mae_nm=errs[1],
            motor_velocity_mae_nm=errs[2],
            worst_nm=max(abs(r[1] - r[2]) for r in rows),
        )
        streams[f"fig7_{i}"] = (
            "speed_rad_s blue_nm divided_nm unscaled_nm motor_rate_nm pixel_nm",
            rows,
        )
    for i in (3, 4):
        a, b, c = [m.holding(mp)[i - 3] for mp in P["Payload"]]
        rows = [
            [v, d[2], d[0], d[1], d[0] - d[2], d[1] - d[0], b - a, c - b]
            for (j, v), d in f8.items()
            if i == j
        ]
        require(len(rows) == 8 and all(r[4] < 0 and r[5] < 0 for r in rows), "payload contrast")
        metrics[f"fig8_{i}"] = dict(
            n=len(rows),
            first_median_nm=median(r[4] for r in rows),
            second_median_nm=median(r[5] for r in rows),
            second_negative=sum(r[5] < 0 for r in rows),
        )
        streams[f"fig8_{i}"] = (
            "speed_rad_s blue_nm red_nm green_nm first_nm second_nm first_model_nm second_model_nm",
            rows,
        )
    return metrics, streams


def numeric_controls():
    # Table 2 / Eq. 2 angular reflection, compared with printed rounded entries.
    rotor = [j * n**2 for j, n in zip(P["J"], P["N"], strict=True)]
    for k in ("A6", "A7"):
        for i, j, tol in ((1, 3, 5e-5), (2, 5, 5e-7), (3, 7, 5e-5)):
            require(abs(rotor[i] - P[k][j]) <= tol + 1e-16, "angular inertia rounding")
    si = ref.inertia("reciprocal", P)
    close(rotor[2] / H**2, si["m33_kg"], "axial inertia")
    close(-rotor[2] / H, si["m34_kg_m"], "rotor cross term")
    close(rotor[2] + rotor[3], si["m44_kg_m2"], "coupled angular term")
    return dict(
        angular_rotor_kg_m2=rotor,
        appendix=ref.appendix(P),
        clock=dict(hz=1000, nyquist_hz=500, printed_cutoff_hz=5000, usable=False),
    )


def cancellation():
    """Same nominal spin, distinct arithmetic or inputs near a discontinuity."""
    rows = []
    for w3, w4 in [
        (math.nextafter(-0.375, -math.inf), 12.5),
        (-0.375, 12.5),
        (math.nextafter(-0.375, math.inf), 12.5),
        (-0.3, 10.0),
    ]:
        r = m.coupled_friction(w3, w4, coordinate="axial")
        v = r["v3_rad_s"]
        # Evaluate the ordered binary64 branch and the same ratios reassociated.
        grouped = (100 * w3 + 3 * w4) / 150
        t3 = ref.friction(P["T3.3"], v) / 1.5
        close(t3, r["motor3_nm"], "cancellation branch")
        rows.append([w3, w4, v, grouped, t3, ref.friction(P["T3.3"], grouped) / 1.5])
    require(rows[1][4] == 0 and rows[2][4] > 0.009 and rows[3][5] == 0, "rest discontinuity")
    return "w3_rad_s w4_rad_s ordered_rad_s grouped_rad_s ordered_nm grouped_nm", rows
