"""Read-only integrity and physics checks for the incremental A/B ledgers."""

import cmath
import math
from dataclasses import asdict, replace

from benchmarks import ab3_dong as dong
from benchmarks import ab3_hu as hu
from benchmarks import ab_hd as d
from benchmarks.ab3_gates import data
from oeal.current_control import radial_limit

LAYOUT = "07285743f4cf7ac5bc4b22beb10e078611dceed5c5a851f086eab8cc72f9b21a"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def near(x, y, tol=1e-9):
    require(abs(x - y) <= tol, f"inconsistent values {x}, {y}")


def vector(row, key):
    return complex(float(row[key + "_d"]), float(row[key + "_q"]))


def hu_trace(s, samples, slots):
    """Use the inverse time map of the FIFO, independently of the stage function."""
    c = s.plant()
    _, n, _, _, t0, last = hu.CLOCKS[s.figure]
    require(len(samples) == last + 1 and len(slots) == n * len(samples), "incomplete Hu trace")
    g, h, emf = c.substep()
    state = hu.INITIAL
    ff = hu.equilibrium(s)
    for k, r in enumerate(samples):
        require(int(r["k"]) == k and float(r["time_s"]) == k * c.ts, "wrong ADC epoch")
        near(vector(r, "ref"), hu.reference(s.figure, k))
        near(vector(r, "exact"), state)
        near(complex(float(r["id"]), float(r["iq"])), state, 1e-7)
        load = 20j if s.figure == 15 and k >= t0 else 0j
        near(float(r["load_q_v"]), load.imag)
        near(vector(r, "stored2") + load, vector(r, "u2"))
        if c.m == n:
            require(
                all(r[a + axis] == "" for a in ("u1", "raw1") for axis in ("_d", "_q")),
                "inactive u1 is not allowed",
            )
        elif s.mode in ("PI", "ab"):
            near(vector(r, "u1"), vector(r, "u2"))
        if s.mode != "PI":
            clipped = False
            for word in ("2",) if c.m == n else ("1", "2"):
                u = vector(r, "raw" + word)
                bounded = complex(*radial_limit(u.real, u.imag, hu.LIMIT))
                clipped |= bounded != u
                near(vector(r, "u" + word), bounded + load)
            require(int(r["clip"]) == clipped, "clip flag")
        for epoch in range(n * k, n * k + n):
            at = epoch * c.h
            row = slots[epoch]
            issue, serial = divmod(epoch - c.m, n)
            word = 1 if serial < n - c.m else 2
            phase = epoch - serial if s.mode == "ab" else epoch
            observed = tuple(
                int(row[a]) for a in ("epoch", "issued_k", "serial", "word", "projection_half")
            )
            require(
                observed == (epoch, issue, serial, word, phase) and float(row["time_s"]) == at,
                "Hu issue, projection or load epoch",
            )
            cmd = ff if issue < 0 else vector(samples[issue], "u" + str(word))
            ab = complex(float(row["alpha_v"]), float(row["beta_v"]))
            near(ab, cmd * cmath.exp(1j * c.w * phase * c.h))
            require(abs(ab) <= hu.LIMIT + 1e-9, "outside linear SVPWM disk")
            state = (
                g * state + (h * ab * cmath.exp(-1j * c.w * at) - emf * 1j * c.w * s.flux) / hu.L
            )
            gap = abs(state - complex(float(row["next_d_a"]), float(row["next_q_a"])))
            near(gap, float(row["gap_a"]))
            require(gap < 1e-7, "analytical plant disagreement")


def hu_metrics(folder, rec):
    metrics = rec["metrics"]
    require(set(metrics) == dict(hu.profiles()).keys(), "Hu profile set")
    require(
        rec["source_notes_sha256"] == rec["sources"][rec["protocol"]]
        and rec["source"] == hu.SOURCE,
        "Hu source",
    )
    for key, s in hu.profiles():
        m = metrics[key]
        ts, n, K, _, t0, _ = hu.CLOCKS[s.figure]
        require(all(m[field] == value for field, value in asdict(s).items()), "wrong Hu variant")
        require(
            m["L_actual_h"] == hu.L
            and m["L_estimated_h"] == hu.L * s.ratio
            and m["K"] == K
            and m["m"] == s.m
            and m["ts_s"] == ts
            and m["th_s"] == ts / n
            and m["first_load_offset"] == s.m
            and m["response_tick"] == 1 + (s.m == n),
            "Hu conditions",
        )
        samples, slots = data(folder, key), data(folder, key + "_slots")
        hu_trace(s, samples, slots)
        reduced = hu.command_reference(s, samples)
        if reduced is None:
            require(m["command_reference_gap_a"] is None, "out-of-domain reduction")
        else:
            near(reduced, m["command_reference_gap_a"], 1e-11)
            require(reduced < 1e-7, "independent reference disagreement")
        near(max(float(r["gap_a"]) for r in slots), m["max_native_exact_a"])
        delta = float(samples[t0 + 1]["iq"]) - float(samples[t0]["iq"])
        near(delta, m["first_delta_q_a"])
        require(
            m["eq18_vs_24_v"] < 1e-9 and sum(int(r["clip"]) for r in samples) == m["clips"],
            "incremental vs positional control",
        )
        if s.mode == "dual" and n != s.m:
            require(
                m["split_v"] > 0.01
                and any(abs(vector(r, "u1") - vector(r, "u2")) > 0.01 for r in samples),
                "collapsed dual commands",
            )
        if s.figure == 13 and s.mode == "dual":
            near(delta, m["algebraic_first_q_a"], 1e-7)
        if s.figure == 14:
            for label, value in hu.eq28(samples, t0, ts).items():
                near(value, m[label], 1e-11)
        if s.figure == 15 and s.mode == "dual" and s.variant == "nominal":
            rows, summary = hu.disturbance(s, samples)
            require(summary["max_complex_error_a_v"] < 1e-8, "inconsistent frequency response")
            for side in ("negative", "positive"):
                near(summary[side]["db_a_v"], m["spectrum"][side]["db_a_v"])
            for a, b in zip(rows, data(folder, key + "_frequency"), strict=True):
                require(int(b["hz"]) == a["hz"], "frequency grid")
                for col in ("native_a_v", "analytic_a_v", "complex_error_a_v", "db_a_v"):
                    if a[col] != "":
                        near(a[col], float(b[col]))
    fit = rec["parameters"]["bandwidth"]
    require(
        abs(fit["hu_hz"] - fit["pi_hz"]) < 0.001
        and metrics["f12_flux200"]["clips"] > 0
        and not metrics["f14_m1_L13_bw"]["linear_stable"],
        "Hu negative controls",
    )


def dong_trace(rows, policy, include, holdout):
    require(len(rows) == 90, "Dong horizon")
    motor = replace(d.M, d_inductance_h=1.1 * d.L, q_inductance_h=1.1 * d.L) if holdout else d.M
    exact = 0j
    i, prior = 0j, 0
    for k, r in enumerate(rows):
        ref = dong.target(k, holdout)
        active, trigger = dong.decision(policy, k, prior, i, ref)
        require(
            int(r["k"]) == k
            and float(r["ref_q_a"]) == ref.imag
            and tuple(map(int, r["active"].split())) == active
            and r["trigger"] == trigger,
            "Dong activation",
        )
        near(complex(float(r["before_d_a"]), float(r["before_q_a"])), i)
        require(len(active) == int(r["slope_calls"]) == int(r["first_scores"]), "slope call count")
        first, second, t = int(r["first"]), int(r["second"]), float(r["first_s"])
        require(first in active and 0 <= t <= d.T, "invalid first vector or dwell")
        near(t * 1e6, round(t * 1e6))

        def cost(j, i=i, ref=ref):
            e = i + d.T * ((d.VECTORS[j] - d.R * i) / d.L) - ref
            return abs(e.real) + abs(e.imag)

        require(min(active, key=cost) == first, "first rank")
        near(cost(first) - min(map(cost, dong.FULL)), float(r["omission_a"]))
        pairs = []
        for j in (0, (first - 2) % 6 + 1, first % 6 + 1):
            pair = d._q_pair(i, d.VECTORS[first], d.VECTORS[j], ref, include)
            if pair is not None:
                pairs.append((*pair, j))
        costs, time, choice = min(pairs, key=lambda p: p[0])
        near(cost(first), float(r["first_cost_a"]))
        near(costs[0], float(r["q_cost_a"]))
        near(costs[1], float(r["d_cost_a"]))
        for field, value in dong.audit(i, ref, r, include).items():
            near(float(r[field]), value, 1e-11)
        require(
            time == t and choice == second and len(pairs) == int(r["pairs"]),
            "pair selection or timer",
        )
        require(
            abs(float(r["grid_q_excess_a"])) < 1e-10 and float(r["reference_error_a"]) < 1e-8,
            "timer grid or hold disagreement",
        )
        i, prior = complex(float(r["d_a"]), float(r["q_a"])), first
        exact = d.exact(
            d.exact(exact, d.VECTORS[first], t, motor), d.VECTORS[second], d.T - t, motor
        )
        near(abs(i - exact), float(r["reference_error_a"]), 1e-11)
        near(abs(i - ref), float(r["error_a"]))


def dong_metrics(folder, rec, seed):
    archived, old = dong.archived(seed / "diagnosis")
    metrics = rec["metrics"]
    require({k + ".csv" for k in metrics} == set(rec["files"]), "Dong trace set")
    for key, item in old.items():
        require(
            item == metrics[key] and rec["files"][key + ".csv"]["sha256"] == item["sha256"],
            "prior diagnosis changed",
        )
    for key, m in metrics.items():
        if key in archived:
            continue
        prefix, branch, policy = key.split("_")
        require(
            (prefix == "test", branch == "tie", policy)
            == (m["holdout"], m["include_equal"], m["policy"]),
            "Dong policy",
        )
        rows = data(folder, key)
        dong_trace(rows, m["policy"], m["include_equal"], m["holdout"])
        require(sum(int(r["slope_calls"]) for r in rows) == m["derivative_calls"], "total slopes")
        near(math.sqrt(math.fsum(float(r["error_a"]) ** 2 for r in rows) / 90), m["dq_rms_a"])
        near(math.sqrt(math.fsum(float(r["d_a"]) ** 2 for r in rows) / 90), m["d_rms_a"])
        near(max(abs(float(r["d_a"])) for r in rows), m["peak_d_a"])
        for field in ("pairs", "first_scores", "pair_attempts", "offline_grid"):
            require(sum(int(r[field]) for r in rows) == m[field], "operation count")
        if m["policy"] == "direction":
            label = "tie" if m["include_equal"] else "skip"
            full = data(folder, ("test_" if m["holdout"] else "archive_") + label + "_full")
            for a, b in zip(rows, full, strict=True):
                require(
                    all(a[k] == b[k] for k in ("first", "second", "first_s", "d_a", "q_a")),
                    "direction gate differed from full search",
                )
    require(
        metrics["base_tie_event"]["delta_full_rms_a"] > 0
        and metrics["base_tie_direction"]["derivative_calls"]
        == metrics["archive_tie_full"]["min_slopes_for_same_primary"]
        == 531,
        "failure or resource floor lost",
    )


def check(name, folder, rec, seed):
    m = rec["metrics"]
    if name == "Hu":
        hu_metrics(folder, rec)
    elif name == "Dong":
        dong_metrics(folder, rec, seed)
    elif name == "Fang":
        require(m["threshold"] < m["lower"] < 1 and m["max_impulse_error"] < 1e-9, "Fang bound")
    elif name == "Yuan":
        require(
            m["500_short"]["k"] == m["-500_short"]["k"]
            and m["-500_short"]["stored_min_v"] < 1e-9
            and m["-500_short"]["first_clipped_triplet"]["stored_min_v"] > 10,
            "Yuan holdout",
        )
    elif name == "Wang":
        require(
            all(
                x["status"] == ("bounded" if k.endswith("above") else "blocked_limit")
                for k, x in m.items()
            ),
            "Wang voltage boundary",
        )
    elif name == "Lan":
        require(m["hits"] == 0 and m["changed"] == [0, 1], "Lan peak windows")
    elif name == "Huo":
        require(m["max_abs_delta_a"][1] < 1e-9 < 0.01 < m["max_abs_delta_a"][0], "Huo load edge")
    elif name == "Jiang":
        require({k + ".csv" for k in m} == set(rec["files"]), "Jiang trace set")
        for key, r in m.items():
            require(r["max_replay_a"] < 1e-6, "Jiang exact hold")
            old = (0.0, 0.0)
            for k, x in enumerate(data(folder, key)):
                require(
                    int(x["k"]) == k and (float(x["held_a"]), float(x["held_b"])) == old,
                    "Jiang issue vs load",
                )
                old = float(x["issue_a"]), float(x["issue_b"])
