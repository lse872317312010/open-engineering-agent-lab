"""Dong. Certify the pending word first, then the next quantized action."""

import math
from functools import cache
from itertools import product

from benchmarks import ab4_dong as dg
from benchmarks import ab5_locked as old
from benchmarks import ab_hd as d

# First failure in the delivered AB5 constrained_shift trace. At sample 26
# only this current and the previous pending word are available to a controller.
SOURCE = "01f2a018624cea1535560d0789dc83f019690856160eedb88b62a58c08f6e1e0"
START, STOP = 26, 51
INITIAL = complex(0.32526270688587927, 1.560146796866404)
PENDING = (3, 0, 2)
CASE, MOTOR = old.field("shift")
V = CASE.vectors
CAP = CASE.cap
CORNERS = tuple(dg.scaled(d.M, r, lq) for r, lq in product((0.8, 1.2), repeat=2))
EPS = 1e-10


def down(x):
    return math.nextafter(x, -math.inf)


def up(x):
    return math.nextafter(x, math.inf)


@cache
def weights(us, region=None):
    # OEAL's monotonic R,L envelopes. Widen the last few floating bits.
    if type(us) is not int or not 0 <= us <= dg.TIMER:
        raise ValueError("invalid timer")
    if region is not None:
        r0, r1, l0, l1 = region

        def decay(r, lq):
            return math.exp(-us * 1e-6 * d.R * r / (d.L * lq))

        return (
            decay(r1, l0) - 1e-13,
            decay(r0, l1) + 1e-13,
            (1 - decay(r1, l1)) / (d.R * r1) - 1e-13,
            (1 - decay(r0, l0)) / (d.R * r0) + 1e-13,
        )
    _, _, amin, amax, bmin, bmax = dg.coefficients(d.M)[0]
    return (
        float(amin[us]) - 1e-13,
        float(amax[us]) + 1e-13,
        float(bmin[us]) - 1e-13,
        float(bmax[us]) + 1e-13,
    )


def box_step(box, vector, us, region=None):
    a, b, c, e = weights(us, region)
    if not us:
        return box

    def axis(lo, hi, v):
        lower = down(down(min(a * lo, b * lo)) + down(min(c * v, e * v)))
        upper = up(up(max(a * hi, b * hi)) + up(max(c * v, e * v)))
        return lower, upper

    return (*axis(*box[:2], vector.real), *axis(*box[2:], vector.imag))


def peak(box):
    return up(math.hypot(max(map(abs, box[:2])), max(map(abs, box[2:]))))


def point(i):
    if not math.isfinite(abs(i)):
        raise ValueError("nonfinite current")
    return i.real, i.real, i.imag, i.imag


def envelope(box, word, region=None):
    a, b, n = word
    if any(type(x) is not int or not 0 <= x <= 6 for x in (a, b)):
        raise ValueError("invalid vector")
    mid = box_step(box, V[a], n, region)
    end = box_step(mid, V[b], 50 - n, region)
    return end, max(peak(x) for x in (box, mid, end))


def refine(i, pending, word):
    """Cover every R,L pair, only subdividing boxes with inconclusive bounds."""
    todo = [((0.8, 1.2, 0.8, 1.2), 0)]
    upper = leaves = 0
    while todo:
        region, depth = todo.pop()
        entry, before = envelope(point(i), pending, region)
        _, after = envelope(entry, word, region)
        bound = max(before, after)
        if bound <= CAP - EPS or depth == 14:
            upper = max(upper, bound)
            leaves += 1
            continue
        r, s, lq, h = region
        a, b = (r + s) / 2, (lq + h) / 2
        # Split L first as long as its fractional width dominates R*T/L.
        pair = (
            ((r, s, lq, b), (r, s, b, h))
            if h - lq > d.R * d.T / d.L * (s - r)
            else ((r, a, lq, h), (a, s, lq, h))
        )
        todo.extend((region, depth + 1) for region in pair)
    return upper, leaves


def propagate(i, word, m=d.M, *, native=False):
    return old.pair(i, word, V, m, d.hold if native else d.exact)


def corner_peak(i, *words):
    worst = abs(i)
    for m in CORNERS:
        z = i
        for word in words:
            mid, z = propagate(z, word, m)
            worst = max(worst, abs(mid), abs(z))
    return worst


def pending_gate(i, pending):
    box, bound = envelope(point(i), pending)
    if bound <= CAP - EPS:
        return "certified", box, bound
    if corner_peak(i, pending) > CAP + EPS:
        return "infeasible", box, bound
    return "unresolved", box, bound


def decide(i, pending, ref, *, audit=False):
    status, entry, prior = pending_gate(i, pending)
    if status != "certified":
        raise ValueError(status + " pending word")
    _, pred = propagate(i, pending)
    _, a = dg.primary(CASE, dg.FULL, pred, ref)
    choices, grid = [], []
    for b in (0, (a - 2) % 6 + 1, a % 6 + 1):
        for n in range(51):
            word = (a, b, n)
            _, upper = envelope(entry, word)
            _, end = propagate(pred, word)
            error = end - ref
            safe = upper <= CAP - EPS
            if safe:
                choices.append((abs(error.imag), abs(error.real), word, upper))
            if audit:
                worst = corner_peak(i, pending, word)
                if worst > max(upper, prior) + EPS:
                    raise ArithmeticError("corner not enclosed")
                tight, leaves = (max(upper, prior), 1)
                if not safe and worst <= CAP + EPS:
                    tight, leaves = refine(i, pending, word)
                grid.append(
                    dict(
                        first=a,
                        second=b,
                        us=n,
                        d_error_a=abs(error.real),
                        q_error_a=abs(error.imag),
                        upper_a=max(upper, prior),
                        corner_a=worst,
                        online=int(safe),
                        tight_a=tight,
                        boxes=leaves,
                        certified=int(tight <= CAP - EPS),
                        violated=int(worst > CAP + EPS),
                    )
                )
    if not choices or choices[0][2] != (a, 0, 0):
        raise ArithmeticError("passive action not certified")
    q = min(x[0] for x in choices)
    shortlist = [x for x in choices if x[0] <= q + dg.TOL]
    direct = min(x[1] for x in shortlist)
    _, _, word, bound = next(x for x in shortlist if x[1] <= direct + dg.TOL)
    return word, bound, prior, len(choices), grid


def local_ref(k):
    return old.clip(old.request(k), CAP)


def run():
    ref = local_ref(START)
    _, pred = propagate(INITIAL, PENDING)
    old_word = old.choose("constrained", CASE, pred, ref)[:3]
    if old_word != (1, 2, 34):
        raise ArithmeticError("AB5 action changed")
    _, old_nom = propagate(pred, old_word)
    _, nominal_peak = envelope(point(INITIAL), PENDING)
    counter = []
    x = z = INITIAL
    for k, word in enumerate((PENDING, old_word), START):
        status, _, bound = pending_gate(x, word)
        mid, end = propagate(x, word, MOTOR, native=True)
        exact, z = propagate(z, word, MOTOR)
        counter.append(
            dict(
                k=k,
                d_a=x.real,
                q_a=x.imag,
                applied_1=word[0],
                applied_2=word[1],
                applied_us=word[2],
                upper_a=bound,
                infeasible=int(status == "infeasible"),
                mid_d_a=mid.real,
                mid_q_a=mid.imag,
                next_d_a=end.real,
                next_q_a=end.imag,
                peak_a=max(abs(x), abs(mid), abs(end)),
                gap_a=max(abs(mid - exact), abs(end - z)),
            )
        )
        x = end
    if not counter[-1]["infeasible"] or counter[-1]["peak_a"] <= CAP:
        raise ArithmeticError("no unavoidable violation")
    rows = []
    x = z = INITIAL
    pending = PENDING
    for k in range(START, STOP):
        ref = local_ref(k)
        word, bound, upper, count, detail = decide(x, pending, ref, audit=k == START)
        if k == START:
            grid = detail
        mid, end = propagate(x, pending, MOTOR, native=True)
        exact, z = propagate(z, pending, MOTOR)
        peak_x = max(abs(x), abs(mid), abs(end))
        if (
            peak_x > upper + EPS
            or peak_x > CAP
            or (rows and upper > rows[-1]["next_bound_a"] + EPS)
        ):
            raise ArithmeticError("robust invariant failed")
        rows.append(
            dict(
                k=k,
                time_s=k * d.T,
                d_a=x.real,
                q_a=x.imag,
                ref_d_a=ref.real,
                ref_q_a=ref.imag,
                applied_1=pending[0],
                applied_2=pending[1],
                applied_us=pending[2],
                issued_1=word[0],
                issued_2=word[1],
                issued_us=word[2],
                applied_from=k - 1,
                admissible=count,
                pending_bound_a=upper,
                next_bound_a=bound,
                mid_d_a=mid.real,
                mid_q_a=mid.imag,
                next_d_a=end.real,
                next_q_a=end.imag,
                peak_a=peak_x,
                gap_a=max(abs(mid - exact), abs(end - z)),
            )
        )
        x, pending = end, word
    certified = sum(g["certified"] for g in grid)
    violated = sum(g["violated"] for g in grid)
    return dict(
        source_csv=SOURCE,
        start=START,
        stop=STOP,
        nominal_next_a=abs(old_nom),
        pending_bound_a=nominal_peak,
        old_peak_a=counter[-1]["peak_a"],
        certified=certified,
        online=sum(g["online"] for g in grid),
        violated=violated,
        unresolved=len(grid) - certified - violated,
        peak_a=max(r["peak_a"] for r in rows),
        min_options=min(r["admissible"] for r in rows),
        max_error_a=max(r["gap_a"] for r in rows + counter),
    ), dict(words=grid, guard=rows, counter=counter)
