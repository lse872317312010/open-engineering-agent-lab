"""Read-only gates on archive structure, epochs, physical words and reported failures."""

import cmath
import csv
import math
import re

from benchmarks import ab3_hu as h
from benchmarks import ab4_dong as dong
from benchmarks import ab4_hu as hu
from benchmarks import ab4_jiang as jiang
from benchmarks import ab4_wang as wang
from benchmarks import ab_hd as d
from benchmarks import ab_verify
from oeal.ir import document_hash

LAYOUT = "81b92263b3958efa87a0a3579eed895eb833f254364ec13309866feb61630cf6"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_layout(layout):
    digest = document_hash(layout)
    require(digest == LAYOUT, f"changed trace layout {digest}")


def read(folder, key, meta):
    require(re.fullmatch("[A-Za-z0-9_-]+[.]csv", key), "unsafe CSV name")
    path = folder / key
    require(path.is_file() and not path.is_symlink(), "missing or linked CSV")
    ab_verify.check_csv(path, meta)
    with path.open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    for r in rows:
        for field, s in r.items():
            if field in ("trigger", "active", "variant", "column") or not s:
                continue
            x = float(s)
            require(math.isfinite(x), "nonfinite data")
            r[field] = int(s) if s.lstrip("-").isdigit() else x
    return rows


def compare(rows, expected):
    for a, b in zip(rows, expected, strict=True):
        require(a.keys() == b.keys(), "wrong fields")
        for key, value in b.items():
            if isinstance(value, float):
                require(math.isclose(a[key], value, abs_tol=1e-8, rel_tol=1e-8), key)
            else:
                require(a[key] == value, key)


def slots(s, samples, words):
    c = s.plant()
    require(len(words) == len(samples) * c.n, "wrong Hu slot count")
    for epoch, row in enumerate(words):
        issue, serial = divmod(epoch - c.m, c.n)
        index = 1 if serial < c.n - c.m else 2
        angle = issue * c.n + c.m + (0 if s.mode == "ab" else serial)
        expected = (epoch, issue, serial, index, angle)
        fields = ("epoch", "issued_k", "serial", "word", "projection_half")
        require(tuple(row[x] for x in fields) == expected, "wrong Hu word or epoch")
        if issue < 0:
            dq = h.equilibrium(s)
        else:
            dq = complex(*(samples[issue][f"u{index}_" + axis] for axis in "dq"))
        voltage = dq * cmath.exp(1j * c.w * c.h * angle)
        require(abs(voltage - complex(row["alpha_v"], row["beta_v"])) < 1e-8, "Hu projection")
        require(row["gap_a"] < 1e-6 and row["time_s"] == epoch * c.h, "Hu integration")
        if (epoch + 1) % c.n == 0 and epoch + 1 < len(words):
            sample = samples[(epoch + 1) // c.n]
            require((sample["id"], sample["iq"]) == (row["next_d_a"], row["next_q_a"]), "Hu ADC")


def check_hu(m, files):
    require(abs(m["psi_wb"] - hu.flux(hu.FACTS["f12"][0][0][0])) < 1e-12, "wrong flux calibration")
    for key, v in m["cases"].items():
        s = h.Setup(**{k: v[k] for k in ("figure", "m", "mode", "ratio", "flux", "variant")})
        require(s.flux == m["psi_wb"] and v["L_actual_h"] == h.L, "changed physical machine")
        rows = files[key]
        for k, row in enumerate(rows):
            require(k == row["k"] and row["time_s"] == k * s.plant().ts, "Hu sample clock")
            require(complex(row["ref_d"], row["ref_q"]) == h.reference(s.figure, k), "Hu target")
        slots(s, rows, files[key + "_slots"])
        require(sum(r["clip"] for r in rows) == v["clips"], "Hu clip count")
        if s.figure == 14:
            for name, val in h.eq28(rows, 40, 0.001).items():
                require(val == v[name], "wrong Eq. 28 data")
    windows, freq = [], []
    for variant in hu.VARIANTS:
        currents = [files[f"f14_m1_dual_L{int(10 * x)}_{variant}"] for x in hu.RATIOS]
        bounds = hu.window_exclusion(currents)
        require(bounds["q07_margin"] > 0, "lost window exclusion")
        compare([{k: m["variants"][variant][k] for k in bounds}], [bounds])
        for origin in (1, 0):
            rr = hu.ratios(currents, variant, origin)
            require(not hu.scale_possible(rr), "lost q mismatch")
            require(m["variants"][variant][f"k{origin}"]["common_q_scale"] is False, "false match")
            windows.extend(rr)
        for delay in range(1, 5):
            s = h.Setup(15, delay, flux=m["psi_wb"], variant=variant)
            freq.extend(hu.spectrum(s, files[f"f15_m{delay}_dual_L10_{variant}"]))
    compare(files["fig14_windows"], windows)
    compare(files["fig14_chart"], hu.chart_iae())
    compare(files["fig15_signed"], freq)
    readings = []
    for j, case in enumerate(("m1_dual", "m1_ab", "m2_dual")):
        words = files[f"f12_{case}_L10_nominal_slots"]
        item = m["inset"][j]
        lag = (next(r["epoch"] for r in words if r["issued_k"] == 80) - 160) * 50
        require(item["lag_us"] == lag and item["chart_us"] == hu.FACTS["inset_us"][j], "Hu onset")
        readings.extend(hu.holdout(j, words))
    compare(files["fig12_voltage"], readings)
    require(len(files) == 2 * len(m["cases"]) + 4, "unknown Hu file")


def grid(case, i, ref, first):
    """Independent scalar enumeration. No precomputed coefficient intervals."""
    words = []
    vectors = case.vectors
    motor = case.motor
    for other in (0, (first - 2) % 6 + 1, first % 6 + 1):
        for n in range(51):
            mid = d.exact(i, vectors[first], n * 1e-6, motor)
            e = d.exact(mid, vectors[other], (50 - n) * 1e-6, motor) - ref
            words.append((other, n, abs(e.imag), abs(e.real)))
    q = min(v[2] for v in words)
    ties = [v for v in words if v[2] <= q + dong.TOL]
    direct = min(v[3] for v in ties)
    return next(v[:2] for v in ties if v[3] <= direct + dong.TOL)


def primary(case, active, i, ref):
    m = case.motor
    r, lq = m.stator_resistance_ohm, m.q_inductance_h
    e = {j: i + d.T * (case.vectors[j] - r * i) / lq - ref for j in active}
    scores = {j: abs(v.real) + abs(v.imag) for j, v in e.items()}
    best = min(scores.values())
    winner = min(j for j, v in scores.items() if v <= best + dong.TOL)
    return scores[winner], winner


def check_dong(name, metrics, rows):
    angle, shift, policy = name.split("_")
    case = dong.Case(int(angle[3:]), shift == "m1", angle in ("deg-15", "deg5"))
    actual = dong.scaled(case.motor, 1.2, 0.8) if case.mismatch else case.motor
    i, previous = 0j, 0
    vs = case.vectors
    for k, row in enumerate(rows):
        ref = dong.target(k, case)
        require(k == row["k"] and complex(row["before_d_a"], row["before_q_a"]) == i, "Dong state")
        require(
            abs(ref) <= case.cap and abs(ref - complex(row["ref_d_a"], row["ref_q_a"])) < 1e-10,
            "Dong target",
        )
        active, reason = dong.shortlist(case, policy, previous, i, ref)
        require(
            row["trigger"] == reason
            and row["slopes"] == len(active)
            and row["active"] == " ".join(map(str, active)),
            "Dong shortlist",
        )
        first, second, n = row["first"], row["second"], row["us"]
        require(first in active and 0 <= n <= 50 and type(n) is int, "Dong timer")
        best, winner = primary(case, dong.FULL, i, ref)
        local, selected = primary(case, active, i, ref)
        require(first == selected and abs(local - best - row["primary_gap_a"]) < 1e-9, "Dong Euler")
        other, ticks = grid(case, i, ref, winner)
        require(
            (winner, other, ticks) == (row["audit_first"], row["audit_second"], row["audit_us"]),
            "Dong full search",
        )
        changed = dong.word(first, second, n) != dong.word(winner, other, ticks)
        require(changed == row["changed"], "wrong physical action")
        require(
            (second, n, row["predicted_bound_a"], row["admissible"])
            == dong.choose(case, first, i, ref, policy),
            "Dong decision",
        )
        mid = d.exact(i, vs[first], n * 1e-6, actual)
        end = d.exact(mid, vs[second], (50 - n) * 1e-6, actual)
        audit = d.exact(
            d.exact(i, vs[winner], ticks * 1e-6, actual), vs[other], (50 - ticks) * 1e-6, actual
        )
        require(abs(abs(end - audit) - row["action_gap_a"]) < 1e-8, "Dong physical gap")
        peak = max(abs(i), abs(mid), abs(end))
        require(abs(max(0.0, peak - case.cap) - row["excess_a"]) < 1e-8, "Dong excess")
        require(
            abs(peak - row["peak_a"]) < 1e-8
            and abs(mid - complex(row["mid_d_a"], row["mid_q_a"])) < 1e-8,
            "Dong internal peak",
        )
        if policy == "box":
            require(peak <= row["predicted_bound_a"] + 1e-8 <= case.cap + 2e-8, "current envelope")
        if policy in ("certified", "full"):
            require(first == winner and not changed, "failed action certificate")
        previous = first
        i = complex(row["d_a"], row["q_a"])
        require(abs(i - end) < 1e-8, "Dong hold")
    compare([metrics], [dong.summary(case, rows, policy)])


def delayed(rows, issue_key):
    for k, r in enumerate(rows):
        require(r["k"] == k and r[issue_key] == k - 1, "delay epoch")
        if k:
            old = rows[k - 1]
            for a in ("alpha", "beta"):
                require(r[f"held_{a}_v"] == old[f"staged_{a}_v"], "wrong applied voltage")
            require((r["d_a"], r["q_a"]) == (old["next_d_a"], old["next_q_a"]), "ADC dependency")


def check_case(name, key, m, rows):
    if name == "Dong":
        check_dong(key, m, rows)
    if name == "Wang":
        delayed(rows, "applied_issue")
        tap = "raw" if m["mode"] == "raw" else "vs"
        for r in rows:
            require(
                all(r["recalled_" + x] == r[tap + "_" + x] for x in ("d_v", "q_v")), "Wang history"
            )
            require(r["exact_gap_a"] < 1e-7 and r["realization_gap_v"] < 1e-9, "Wang reference")
        start = wang.PRE + 2 * wang.LENGTH
        iae = 0.1 * math.fsum(r["error_a"] for r in rows[start : start + wang.LENGTH])
        require(abs(iae - m["release_iae_ams"]) < 1e-9, "release IAE")
        require(sum(r["clipped"] for r in rows) == m["clips"], "Wang clip count")
    if name == "Jiang":
        delayed(rows, "held_issue")
        for axis in "dq":
            mean = math.fsum(r[axis + "_a"] for r in rows[jiang.PRE :]) / jiang.COUNT
            require(mean == m[f"mean_{axis}_a"], "Jiang mean")
        require(
            m.get("fixed_gap_a", 0.0) < 1e-5 and max(r["gap_a"] for r in rows) < 1e-6,
            "Jiang independent reference",
        )
    if name == "Fang":
        require(
            m.get("closed_gap_a", 0.0) < 1e-7 and m["max_reference_error_a"] < 1e-7,
            "Fang reference",
        )
        for k, r in enumerate(rows):
            require(r["ref_q_a"] == (0.2 if k >= 800 else 0), "Fang step")
            if k:
                old = rows[k - 1]
                require(
                    all(r[f"prior_{a}_v"] == old[f"command_{a}_v"] for a in "dq"), "Fang memory"
                )


def check(folder, item, record):
    files = record["files"]
    require(type(item["traces"]) is int and len(files) == item["traces"], "wrong trace count")
    require({p.name for p in folder.iterdir()} == set(files) | {"ledger"}, "file inventory")
    rows = {k[:-4]: read(folder, k, v) for k, v in files.items()}
    name = item["name"]
    metrics = record["metrics"]
    if name == "Hu":
        check_hu(metrics, rows)
    elif rows:
        require(metrics.keys() == rows.keys(), "case mismatch")
        for key, data in rows.items():
            check_case(name, key, metrics[key], data)
    return {key: [meta["rows"], meta["columns"]] for key, meta in files.items()}
