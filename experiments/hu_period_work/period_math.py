"""Signed zero-current virtual work. Use SI internally and independently solved endpoints."""

import math
import sys

import numpy as np
from period_scope import BUDGET, CHECKS, DRIVE, ENGINE, HISTORY, OLD, PLAN, files, require
from scipy.integrate import cumulative_trapezoid

sys.path.insert(0, str(OLD))
from compare_work import build_map, derivative, load_scan, mesh_check  # noqa: E402

CHANNELS = ("stress", "gap")
CLOSED = PLAN["end_deg"]
PITCH = PLAN["pitch_deg"]


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def peak(x):
    i = int(np.argmax(np.abs(x)))
    return dict(index=i, abs=float(abs(x[i])), signed=float(x[i]))


def integrate(theta, t):
    """Mechanical radians, full endpoint weights on adjacent intervals."""
    sum_t = cumulative_trapezoid(t, x=theta, initial=0)
    manual = math.fsum(
        float(d) * float(a + b) * 0.5 for d, a, b in zip(np.diff(theta), t[:-1], t[1:], strict=True)
    )
    require(abs(float(sum_t[-1]) - manual) <= CHECKS["spline_j"], "work summation")
    return sum_t


def table_check():
    table = files()[1]
    require(table["xfemm_sha256"] == ENGINE["solver_sha256"], "P9 build")
    spline = build_map(table)
    baseline = load_scan(HISTORY, table)
    prior = mesh_check(spline, baseline)
    t = np.array([x["values"][3] for x in table["points"] if x["id_a"] == x["iq_a"] == 0])
    x = np.arange(CLOSED + 1)
    raw = integrate(np.radians(x), t)
    y = spline(x)[:, 1, 1]
    mid = spline(x[:-1] + 0.5)[:, 1, 1]
    cubic = math.radians(float(spline.integrate(0, CLOSED)[1, 1]))
    simpson = math.radians(math.fsum((y[:-1] + 4 * mid + y[1:]) / 6))
    work = DRIVE["period_work_j"]
    error = max(abs(work - v) for v in (cubic, simpson, raw[-1]))
    seam = float(y[0] - t[0])
    require(abs(seam + (y[-1] - t[-1])) < 1e-14, "asymmetric seam surgery")
    return (
        dict(
            registered_j=work,
            raw_j=float(raw[-1]),
            spline_j=cubic,
            simpson_j=simpson,
            raw_first_nm=float(t[0]),
            raw_last_nm=float(t[-1]),
            seam_change_nm=seam,
            interpolation_j=work - float(raw[-1]),
            max_difference_j=float(error),
            same_integral=bool(error <= CHECKS["spline_j"]),
            previous=prior,
        ),
        t,
        baseline,
    )


def pitch_checks(idx, work, potential):
    """Only complete 15-degree sectors with both endpoints in this dataset."""
    out = []
    for j in range(CLOSED // PITCH):
        a, b = j * PITCH, (j + 1) * PITCH
        if a not in idx or b not in idx:
            continue
        start, end = idx[a], idx[b]
        v = work[start : end + 1] - work[start]
        du = potential[start : end + 1] - potential[start]
        resid = v + du
        out.append(
            dict(
                start_deg=a,
                end_deg=b,
                work_j=float(v[-1]),
                energy_change_j=float(du[-1]),
                defect_j=float(resid[-1]),
                max_abs_prefix_j=float(np.max(np.abs(resid))),
            )
        )
    return out


def delta_work(a, b):
    v = float(a - b)
    return dict(change_j=v, passes=abs(v) <= BUDGET)


def decision(work, du, max_defect, torque_rms, closed):
    enough = torque_rms is not None
    tests = dict(
        net_work=abs(work) <= BUDGET if closed else None,
        stored_change=abs(du) <= BUDGET if closed else None,
        prefix=max_defect <= BUDGET,
        torque_rms=torque_rms <= CHECKS["torque_rms_nm"] if enough else None,
    )
    tests["consistent"] = bool(all(tests.values())) if closed and enough else None
    return tests


def curve(rows):
    require(len(rows) >= 2, "need two field points")
    g = rows[0]["grid"]
    require(all(r["grid"] == g for r in rows), "mixed grids")
    x = np.array([r["angle_deg"] for r in rows], float)
    step = float(x[1] - x[0])
    require(step in PLAN["subsets_deg"] and np.all(np.diff(x) == step), "angle sequence")
    theta = np.radians(x)
    full = bool(x[0] == 0 and x[-1] == CLOSED)
    index = {angle: i for i, angle in enumerate(x)}
    a = {
        k: np.array([r[k] for r in rows], float)
        for k in ("stress_nm", "gap_nm", "domain_j", "band_j")
    }
    require(all(np.isfinite(y).all() for y in a.values()), "nonfinite readout")
    potential = a["domain_j"] + a["band_j"]
    du = potential - potential[0]
    vwork = -du
    # The frozen P7 differential stencil assumes 0.5 degrees. Rescale its
    # denominator for the other spacings, preserving the original sign.
    vd = derivative(potential) * (0.5 / step) if len(x) >= 5 else np.array([])
    if vd.size:
        alternative = (
            np.lib.stride_tricks.sliding_window_view(potential, 5)
            @ np.array([-1.0, 8.0, 0.0, -8.0, 1.0])
            / (12 * math.radians(step))
        )
        require(max(abs(vd - alternative)) < 1e-11, "derivative sign or scale")
    out = dict(
        grid=g,
        step_deg=step,
        count=len(rows),
        start_deg=float(x[0]),
        end_deg=float(x[-1]),
        full=full,
        energy_change_j=float(du[-1]),
        domain_change_j=float(a["domain_j"][-1] - a["domain_j"][0]),
        band_change_j=float(a["band_j"][-1] - a["band_j"][0]),
        energy_span_j=float(np.ptp(potential)),
        torque_pair_rms_nm=rms(a["stress_nm"] - a["gap_nm"]),
        derivative_samples=int(vd.size),
        channels={},
    )
    series = dict(angle_deg=x, **a, virtual_j=vwork, virtual_nm=vd)
    for name in CHANNELS:
        torque = a[name + "_nm"]
        w = integrate(theta, torque)
        defect = w + du
        wr = integrate(theta, np.abs(torque))
        err = torque[2:-2] - vd
        peakdef = peak(defect)
        prior_rms = rms(err) if vd.size else None
        sectors = pitch_checks(index, w, potential)
        first = float(w[-1])
        loop = dict(
            work_j=first,
            mean_nm=first / float(theta[-1] - theta[0]),
            absolute_integral_j=float(wr[-1]),
            end_defect_j=float(defect[-1]),
            prefix=peakdef,
            span_nm=float(np.ptp(torque)),
            endpoint_difference_nm=float(torque[-1] - torque[0]),
            torque_rms_nm=prior_rms,
            torque_max_error_nm=float(np.max(abs(err))) if vd.size else None,
            pitch=sectors,
            screen=decision(first, float(du[-1]), peakdef["abs"], prior_rms, full),
        )
        if full:
            require(
                len(sectors) == 6
                and abs(math.fsum(s["work_j"] for s in sectors) - first) < CHECKS["spline_j"],
                "six-sector closure",
            )
            count = round(PITCH / step)
            panels = np.stack([torque[j * count : (j + 1) * count + 1] for j in range(6)])
            loop["max_sector_rms_nm"] = max(rms(panel - panels[0]) for panel in panels[1:])
            loop["sector_work_spread_j"] = float(np.ptp([s["work_j"] for s in sectors]))
        out["channels"][name] = loop
        series[name + "_j"] = w
        series[name + "_defect_j"] = defect
    out["extraction_change"] = delta_work(
        out["channels"]["gap"]["work_j"], out["channels"]["stress"]["work_j"]
    )
    return out, series


def decomposition(p9, raw, stress_1, stress_025, fine_stress, coarse_gap, fine_gap, du):
    common = {
        "interpolation": p9 - raw,
        "knot_replay": raw - stress_1,
        "angle_step": stress_1 - stress_025,
    }
    last = {"gap_defect": fine_gap + du, "negative_delta_u": -du}
    first = dict(**common, mesh=stress_025 - fine_stress, extraction=fine_stress - fine_gap, **last)
    second = dict(**common, extraction=stress_025 - coarse_gap, mesh=coarse_gap - fine_gap, **last)

    def inspect(v):
        err = math.fsum(v.values()) - p9
        require(abs(err) <= CHECKS["spline_j"], "order does not reconstruct the target")
        winner = [
            k
            for k, x in v.items()
            if x * p9 > 0 and abs(x) > math.fsum(abs(a) for j, a in v.items() if j != k)
        ]
        return dict(joules=v, residual_j=err, dominant=winner[0] if winner else None)

    a, b = inspect(first), inspect(second)
    cross = first["mesh"] - second["mesh"]
    require(
        abs(cross - (second["extraction"] - first["extraction"])) <= CHECKS["spline_j"],
        "interaction",
    )
    return dict(
        mesh_first=a,
        extraction_first=b,
        interaction_j=cross,
        dominant=a["dominant"] if a["dominant"] == b["dominant"] else None,
    )


def compare_known(all_rows, raw, prior):
    def take(g):
        return {x["angle_deg"]: x for x in all_rows if x["grid"] == g}

    coarse = take(0)
    stored = np.array([coarse[i]["stress_nm"] for i in range(91)])
    dif = stored - raw
    history = {}
    for mesh, name in enumerate(("original", "refined"), 1):
        selected = take(mesh)
        points = [selected[j / 2] for j in range(31)]
        errors = {}
        for method in CHANNELS:
            y = np.array([x[method + "_nm"] for x in points])
            errors[method + "_nm"] = float(np.max(np.abs(y - prior[name][method])))
        # P7 load_scan returns the derivative only. Re-read absolute energy
        # from its independently archived raw logs to detect a constant shift.
        historic = old_energy(name)
        new = np.array([x["domain_j"] + x["band_j"] for x in points])
        errors.update(
            energy_j=float(np.max(np.abs(historic - new))),
            work_nm=float(np.max(np.abs(derivative(new) - prior[name]["work"]))),
        )
        history[name] = dict(
            errors=errors,
            points=31,
            matches=errors["energy_j"] <= CHECKS["prior_energy_j"]
            and max(errors[k + "_nm"] for k in CHANNELS) <= CHECKS["prior_torque_nm"],
        )
    return dict(
        p9_points=91,
        p9_peak=peak(dif),
        matches_table=bool(max(abs(dif)) <= CHECKS["stress_knot_nm"]),
        prior=history,
        matches_prior=all(x["matches"] for x in history.values()),
    )


def old_energy(mode):
    import tarfile

    vals = []
    with tarfile.open(HISTORY) as z:
        for i in range(31):
            f = z.extractfile(f"evidence/no-load/{mode}/{i / 2:.9f}/last-solver.log")
            (record,) = [line.split() for line in f if line.startswith(b"NOLOAD ")]
            vals.append((float(record[6]) + float(record[7])) * ENGINE["stack_m"])
    return np.asarray(vals)


def study(rows, local=None):
    source, t, prior = table_check()
    base = dict(
        table=source, budget_j=BUDGET, points=len(rows), retained=sum(x["retained"] for x in rows)
    )
    if local is not None:
        require(
            len(rows) >= 2
            and rows[0]["angle_deg"] == local["start_deg"]
            and rows[-1]["angle_deg"] == local["end_deg"]
            and rows[0]["grid"] == local["grid"]
            and rows[1]["angle_deg"] - rows[0]["angle_deg"] == local["step_deg"],
            "local interval",
        )
        return dict(**base, scans=[curve(rows)[0]])
    require(len(rows) == PLAN["count"], "full registered matrix")
    groups = {}
    for g in range(3):
        batch = [x for x in rows if x["grid"] == g]
        require(
            len(batch) == 361 and all(x["angle_deg"] == i / 4 for i, x in enumerate(batch)),
            "all distinct mechanical angles",
        )
        for step in PLAN["subsets_deg"]:
            groups[g, step] = curve(batch[:: int(4 * step)])[0]
    known = compare_known(rows, t, prior)

    def w(g, h, k):
        return groups[g, h]["channels"][k]["work_j"]

    shifts = []
    for method in CHANNELS:
        for g in range(3):
            for old in [1, 0.5]:
                shifts.append(
                    dict(
                        axis="step",
                        grid=g,
                        method=method,
                        original=old,
                        final=old / 2,
                        **delta_work(w(g, old / 2, method), w(g, old, method)),
                    )
                )
        for h in PLAN["subsets_deg"]:
            for old in [0, 1]:
                shifts.append(
                    dict(
                        axis="mesh",
                        step_deg=h,
                        method=method,
                        original=old,
                        final=old + 1,
                        **delta_work(w(old + 1, h, method), w(old, h, method)),
                    )
                )
    du = groups[2, 0.25]["energy_change_j"]
    effects = decomposition(
        source["registered_j"],
        source["raw_j"],
        w(0, 1, "stress"),
        w(0, 0.25, "stress"),
        w(2, 0.25, "stress"),
        w(0, 0.25, "gap"),
        w(2, 0.25, "gap"),
        du,
    )
    last = groups[2, 0.25]["channels"]
    outcomes = dict(
        integral=source["same_integral"],
        preserved=known["matches_table"] and abs(w(0, 0.25, "stress")) > BUDGET,
        gap=abs(last["gap"]["work_j"]) < abs(last["stress"]["work_j"])
        and last["gap"]["screen"]["consistent"],
        matches_prior=known["matches_prior"],
        consistent=sum(
            c["screen"]["consistent"] for v in groups.values() for c in v["channels"].values()
        ),
        adjacent=sum(r["passes"] for r in shifts),
    )
    return dict(
        **base,
        known=known,
        scans=list(groups.values()),
        adjacent=shifts,
        attribution=effects,
        outcomes=outcomes,
    )
