"""Independent endpoint bounds for [queued,] u, v, v at 5 ms with a held load.

The objective is the minimum of all speed and shaft margins after each step.
The pre-state is excluded. Relaxing u,v to [-1,1] does not vary hold times or
the queue. Nothing here bounds intersample peaks or unrestricted later inputs.
"""

from fractions import Fraction as Q
from itertools import product
from math import factorial, inf, isfinite, nextafter

LEVELS = tuple(Q(k, 2) for k in range(-2, 3))
LIMITS = Q(4, 5), Q(4, 5), Q(3, 5)


def _affine(x, queue, matched, same_end=False):
    # Independent decimal anchors: track_f/wrobel/input.json stand, track_f_synthetic.py.
    t1, t2, tc = (Q(".203"), Q(".203"), Q(".0026")) if matched else (Q(".25"), Q(".30"), Q(".01"))
    h = Q(".005")
    g, r = h * (1 / t1 + 1 / t2), h / tc
    z = g * r
    # Cosine and sinc at sqrt(z). Alternating tails are bounded by z^9 / 18!.
    c, s = (sum((-z) ** k / factorial(2 * k + j) for k in range(9)) for j in (0, 1))
    # Each exact/approximate map has infinity norm <= 8 and their difference
    # <= 6 * tail since g<=.05, r<=2, |w1-w2| and |shaft-center|<=2 for unit inputs.
    # Telescoping for <=4 steps bounds every state for the entire command box.
    radius = 4 * 8**3 * 6 * z**9 / factorial(18) * max(1, *map(abs, x))

    def path(u, v):
        a, b, shaft, load = x
        immediate = (u, v, v, v) if same_end else (u, v, v)
        for me in immediate if queue is None else (queue, u, v, v):
            mean = (t1 * a + t2 * b + h * (me - load)) / (t1 + t2)
            center = (t2 * me + t1 * load) / (t1 + t2)
            diff = (a - b) * c - g * s * (shaft - center)
            shaft = center + c * (shaft - center) + r * s * (a - b)
            a, b = mean + t2 * diff / (t1 + t2), mean - t1 * diff / (t1 + t2)
            yield from (a, b, shaft)

    rows = []
    for j, (y, a, b) in enumerate(zip(path(0, 0), path(1, 0), path(0, 1), strict=True)):
        # Each signed slack has form rhs - au - bv. Order +w1,-w1,+w2,-w2,+ms,-ms.
        for sign in (1, -1):
            rows.append((LIMITS[j % 3] - sign * y, sign * (a - y), sign * (b - y)))
    return rows, radius


def _margin(rows, u, v):
    return min(rhs - a * u - b * v for rhs, a, b in rows)


def _relax(rows, radius, certificate, order):
    """Use the LP only to suggest witnesses, then evaluate both in rational arithmetic."""
    from scipy.optimize import linprog

    result = linprog(
        [0, 0, -1],
        [[float(a), float(b), 1] for _, a, b in rows],
        [float(y) for y, _, _ in rows],
        bounds=[(-1, 1), (-1, 1), (None, None)],
        method="highs-ds",
        options={"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10},
    )
    if not result.success:
        raise ValueError("missing amplitude witnesses")
    u, v = (Q(min(1.0, max(-1.0, float(k)))) for k in result.x[:2])
    lower = _margin(rows, u, v) - radius
    # For any probability vector p the minimum slack cannot exceed the weighted
    # average. Maximizing that average on the box adds the L1 norm of both slopes.
    weights = [Q(max(0.0, -float(m))) for m in result.ineqlin.marginals]
    total = sum(weights)
    if total <= 0:
        raise ValueError("empty dual witness")
    rhs, a, b = (
        sum(w * y for w, y in zip(weights, col, strict=True)) / total
        for col in zip(*rows, strict=True)
    )
    upper = rhs + abs(a) + abs(b) + radius
    if not 0 <= upper - lower < Q("1e-8"):
        raise ValueError("inconclusive amplitude enclosure")
    bracket = dict(
        lower_pu=nextafter(float(lower), -inf),
        upper_pu=nextafter(float(upper), inf),
        relaxed_u_pu=float(u),
        relaxed_v_pu=float(v),
    )
    if certificate is not None:
        support = [j for j, w in enumerate(weights) if w > 0]
        certificate.update(
            **bracket,
            dual_support=support,
            dual_weights=[float(weights[j]) for j in support],
            normalise="Divide binary64 weights by their exact rational sum.",
            inequality_order=f"0-based by endpoint {order} then +w1,-w1,+w2,-w2,+ms,-ms.",
            dual_rhs_pu=float(rhs),
            residual_uv_pu=[float(a), float(b)],
            box_penalty_pu=float(abs(a) + abs(b)),
            map_error_pu=nextafter(float(radius), inf),
            method="Rational degree-8 cos/sinc series in z. Use 4*8^3*6*z^9/18!*max(1,||x||∞). "
            "Lower = witness min slack - error. Upper = weighted RHS + |a|+|b| + error "
            "for slacks RHS-a*u-b*v. Round endpoints one binary64 step outward.",
        )
    return bracket


def evaluate(state, queue, *, matched=True, same_end=False, certificate=None):
    """Mask bit i marks a feasible first free u at index i of the ascending alphabet.

    If supplied, the certificate dict receives the sparse dual and primal witness.
    Bounds refer to the binary64 pre-state with the exact decimal time constants.
    same_end extends the no-queue comparator to u,v,v,v to match four endpoints.
    """
    if (
        len(state) != 4
        or not all(map(isfinite, state))
        or (queue is not None and (queue not in LEVELS or same_end))
    ):
        raise ValueError("expected four states and an optional five-level command")
    x = tuple(Q(float(s)) for s in state)
    rows, radius = _affine(x, None if queue is None else Q(float(queue)), matched, same_end)
    stages = [rows[j:j+6] for j in range(0, len(rows), 6)]
    paths = [([_margin(stage, u, v) for stage in stages], u, v)
             for u, v in product(LEVELS, repeat=2)]
    if any(abs(s) <= radius for seq, _, _ in paths for s in seq):
        raise ValueError("unresolved discrete constraint boundary")
    scores = [(min(seq), u, v) for seq, u, v in paths]
    alive = [sum(min(seq[:i+1]) > 0 for seq, _, _ in paths) for i in range(len(stages))]
    if certificate is not None:
        certificate["prefix_counts"] = alive
    feasible = [u for value, u, _ in scores if value > 0]
    mask = sum(1 << i for i, u in enumerate(LEVELS) if u in feasible)
    value, u, v = max(scores, key=lambda row: row[0])
    rhs, a, _ = rows[4]
    order = "(queue,u,v,v)" if queue is not None else "(u,v,v,v)" if same_end else "(u,v,v)"
    return dict(
        feasible_pairs=len(feasible),
        pair_mask=sum(1 << j for j, (score, _, _) in enumerate(scores) if score > 0),
        first_empty_stage=alive.index(0)+1 if 0 in alive else 0,
        first_mask=mask,
        discrete_pu=float(value),
        u_pu=float(u),
        v_pu=float(v),
        **_relax(rows, radius, certificate, order),
        first_min_pu=nextafter(float(LIMITS[2] - rhs - abs(a) - radius), -inf),
        first_max_pu=nextafter(float(LIMITS[2] - rhs + abs(a) + radius), inf),
        first_best_margin_pu=float(max(_margin(rows[:6], m, 0) for m in LEVELS)),
    )
