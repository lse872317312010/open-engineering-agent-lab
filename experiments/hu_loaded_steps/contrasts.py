"""Pair exact clocks, both orders of intervention, and the signed peak contrast."""

import numpy as np
from independent import current, observed
from plan import STUDY, check, prior

# isort: split
from audit import close
from design import TICKS, TS
from review import EDGE_FIELDS, SCORES, first

# Integer time base spans 25 us / 4096 / 8 and every integer ns / 8.
TIME = 1e-9 / 4096


def endpoints(z):
    ends = np.rint(z["edge_end_s"] / TIME).astype("<i8")
    check(np.all(np.diff(ends, prepend=0) > 0), "nonpositive edge duration")
    close(ends * TIME, z["edge_end_s"], 2e-15, "off-lattice edge")
    return ends


def rail_difference(x, y):
    a, b = endpoints(x), endpoints(y)
    check(a[-1] == b[-1], "different clocks")
    ends = np.union1d(a, b)
    xi, yi = np.searchsorted(a, ends), np.searchsorted(b, ends)
    changed = x["edge_rails"][xi] != y["edge_rails"][yi]
    left = np.r_[0, ends[:-1]]
    k = first(changed)
    return dict(
        intervals=int(changed.sum()),
        first_s=None if k is None else float(left[k] * TIME),
        total_s=float((ends - left)[changed].sum() * TIME),
    )


def prefix(x, y, h):
    for k in EDGE_FIELDS:
        u, v = (q[k][q["edge_half"] < h] for q in (x, y))
        check(np.array_equal(u, v), "unexplained difference before latch " + k)


def timing(a, d, p):
    x, y = observed(a, p), observed(d, p)
    event = prior.diagnostics(x, y)
    changed = np.logical_or.reduce([a[k] != d[k] for k in ("compare_a", "compare_b", "compare_c")])
    check(
        first(changed) == event["first_applied_half"] and changed.sum() == event["unequal_halves"],
        "applied half clock",
    )
    return dict(
        **event,
        thresholds=prior.threshold(x, y, np.zeros((TICKS, 4)), event),
        rails=rail_difference(a, d),
    )


def ordering(step, history):
    if step > abs(history) + 1e-10:
        return "fixed"
    if history > abs(step) + 1e-10:
        return "words"
    return "mixed"


def peak(x, y):
    gap = np.abs(y - x)
    k = int(np.argmax(gap))
    return k, float(gap[k])


def signed(values, k):
    a, r, b, c, d = [values[key][k] for key in "ARBCD"]
    delta = d - a
    if delta == 0:
        return {"screen": "zero", "grid_first": "zero", "history_first": "zero"}
    axis = delta / abs(delta)
    q = prior.split(*(float((z * axis.conjugate()).real) for z in (a, r, b, c, d)))
    close([q["total"]], [abs(delta)], 2e-14, "projection")
    q.update(
        axis_d=float(axis.real),
        axis_q=float(axis.imag),
        grid_first=ordering(q["quadrature"] + q["diode"], q["feedback"]),
        history_first=ordering(q["grid_last"], q["words_first"]),
    )
    return q


def replay(z, h, k):
    a, r, b, c, d = (z[key] for key in "ARBCD")
    before = 2 * TICKS if h is None else h
    prefix(a, c, before)
    prefix(b, d, before)
    close(a["edge_end_s"], r["edge_end_s"][1::2], 2e-15, "paired subdivision clock")
    close(d["edge_end_s"][1::2], c["edge_end_s"], 2e-15, "reverse subdivision clock")
    # B and R see identical words. Only directions of blanked legs can differ.
    for key in ("edge_cmd", "edge_half", "edge_blank", "edge_end_s"):
        check(np.array_equal(r[key], b[key]), "diode comparison clock " + key)
    masks = b["edge_rails"] ^ r["edge_rails"]
    check(not np.any(masks & (7 ^ b["edge_blank"])), "unblanked leg changed")
    first_mask = first(masks != 0)
    for key in EDGE_FIELDS:
        check(np.array_equal(b[key][:first_mask], r[key][:first_mask]), "diode prefix " + key)
    values = {role: current(q) for role, q in z.items()}
    peaks = {}
    for start, finish in ("AR", "RB", "AB", "CD", "AC", "BD"):
        index, amp = peak(values[start], values[finish])
        peaks[start + finish] = dict(tick=index, peak_a=amp)
    return dict(
        before_halves=before,
        first_mask=first_mask,
        changed_diodes=rail_difference(b, r),
        fixed_D_diodes=rail_difference(c, d),
        peaks=peaks,
        signed=signed(values, k),
    )


def compare(p, arm, n, roles, rows, loaded):
    path = {role: trial.key for role, trial in roles.items()}
    a, d = [rows[path[k]] for k in "AD"]
    natural = all(row["status"] == "complete" for row in (a, d))
    diagnostic = len(path) > 2
    available = diagnostic and all(rows[key]["status"] == "complete" for key in path.values())
    answer = dict(
        input=p.key,
        arm=arm,
        n=n,
        m=2 * n,
        paths=path,
        complete=natural,
        diagnostic=diagnostic,
        available=available,
        resolution_pass=False,
        disagree=None,
    )
    if not natural:
        return answer
    z = {role: loaded[key] for role, key in path.items() if key in loaded}
    k, amp = peak(current(z["A"]), current(z["D"]))
    event = timing(z["A"], z["D"], p)
    disagree = [score for score in SCORES if a[score] != d[score]]
    answer.update(
        peak_tick=k,
        peak_s=k * TS,
        peak_a=amp,
        disagree=disagree,
        event=event,
        resolution_pass=bool(
            not disagree
            and amp <= STUDY["decisions"]["resolution_a"]
            and (available or not diagnostic)
        ),
    )
    if available:
        answer["replay"] = replay(z, event["first_applied_half"], k)
    return answer
