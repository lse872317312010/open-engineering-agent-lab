"""Enclose all of Zhang's continuous equal-radius families for Tables 6–7.

Independent analytic check on the uninterrupted reference *before* any load.
Integer interval arithmetic only. NumPy object arrays are a layout for unbounded
Python integers. No paper gains or trajectories are inferred from Table 7.
"""
import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

# A midpoint and a radius are stored in units of 2^-60. The serialized
# certificates use decimal strings for large integers to also round-trip in JS.
Q = 1 << 60
K = Fraction(233, 100)
JL = Fraction(130, 10**6)
# Bound hypotheses chosen after an exploratory scan. Test them with inclusions
# across all damping choices and times. Channel order is motor then load.
# Jm in micro kg m^2, Table 7 in ms, lower and upper candidate pairs in ms.
CASES = {
    "100_ip": (130, 150, (50, 69), (61, 75)),
    "100_ipf": (130, 57, (44, 37), (49, 42)),
    "073_ip": (178, 155, (50, 72), (80, 93)),
    "073_ipf": (178, 62, (41, 35), (59, 55)),
    "056_ip": (232, 160, (50, 93), (82, 115)),
    "056_ipf": (232, 63, (41, 46), (62, 56)),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def ceildiv(a, b):
    return -((-a)//b)


def enclose_root(r, n=2):
    require(r > 0 and n in (2, 4), "invalid root")
    num = r.numerator * Q**n
    x = math.isqrt(num//r.denominator)
    if n == 4:
        x = math.isqrt(x)
    require(x**n*r.denominator <= num < (x+1)**n*r.denominator, "root isolation")
    return x, x+1


@dataclass
class Box:
    m: np.ndarray
    r: np.ndarray

    def __matmul__(self, other):
        product = self.m @ other.m
        uncertainty = abs(self.m) @ other.r + self.r @ other.mag
        return Box(product//Q, ceildiv(uncertainty + product % Q, Q))

    def __add__(self, other):
        return Box(self.m+other.m, self.r+other.r)

    def divide(self, scale):
        require(scale > 0, "nonpositive scale")
        return Box(self.m//scale, ceildiv(self.r+self.m % scale, scale))

    @property
    def mag(self):
        return abs(self.m) + self.r

    def extend(self, other):
        return Box(np.hstack((self.m, other.m)), np.hstack((self.r, other.r)))


def point(data):
    a = np.array(data, dtype=object)
    require(all(type(v) is int for v in a.flat), "noninteger box")
    return Box(a, np.zeros_like(a))


def set_range(x, i, j, lo, hi):
    require(type(lo) is int and type(hi) is int and lo <= hi, "invalid endpoints")
    x.m[i, j] = (lo+hi)//2
    x.r[i, j] = hi-x.m[i, j]


def operator_norm(x):
    return max(x.mag.sum(axis=1))


def system_key(key):
    jm_micro, reference, low, high = CASES[key]
    r = JL/Fraction(jm_micro, 10**6)
    ipf = key.endswith("_ipf")
    root = enclose_root(r)
    q2 = enclose_root(1+r) if ipf else (Q, Q)
    omega = enclose_root((K/JL)**2 * (1+r if ipf else 1), 4)
    start = (root[0]+q2[0]-Q)//2
    return r, q2, omega, start, reference, low, high


def pair_bounds(r, q2, lo, hi):
    # b=R/(4a) for IP. For IPF, d=q^2-1, b=d(a+1)/(2a-d).
    # The latter decreases in a and increases in d under 2a>d>0.
    d0, d1 = q2[0]-Q, q2[1]-Q
    require(0 < lo <= hi <= Q and 2*lo > d1, "outside damping domain")
    if d1 == 0:
        return (Q*Q*r.numerator//(4*hi*r.denominator),
                ceildiv(Q*Q*r.numerator, 4*lo*r.denominator))
    return d0*(hi+Q)//(2*hi-d0), ceildiv(d1*(lo+Q), 2*lo-d1)


def cascade(r, q2, lo, hi):
    """Dimensionless errors x=([e0], e1,e1',eL,eL'), tau=omega*t."""
    ipf = q2[0] != Q
    n = 5 if ipf else 4
    b0, b1 = pair_bounds(r, q2, lo, hi)
    a = point(np.zeros((n, n), dtype=object))
    x = point([[Q], [0], [Q], [0]])
    if ipf:
        x = point([[Q], [Q], [0], [Q], [0]])
        a.m[0, 0], a.m[-3, 0] = -Q, Q
    a.m[-4, -3], a.m[-3, -4] = Q, -Q
    a.m[-2, -1], a.m[-1, -2], a.m[-1, -4] = Q, -Q, Q
    set_range(a, -3, -3, -2*hi, -2*lo)
    set_range(a, -1, -1, -2*b1, -2*b0)
    c = point(np.zeros((2, n), dtype=object))
    # eM=eL+q^2 eL'' = q^2 e1+(1-q^2)eL-2 q^2 b eL'.
    set_range(c, 0, -4, *q2)
    set_range(c, 0, -2, Q-q2[1], Q-q2[0])
    set_range(c, 0, -1, -ceildiv(2*q2[1]*b1, Q), -(2*q2[0]*b0//Q))
    c.m[1, -2] = Q
    require(operator_norm(a) <= 5*Q, "norm exceeds Taylor premise")
    return a, c, x, (b0, b1)


def powers(a):
    # Enclose exp(A/128) by Horner to degree 12. Induced infinity norm
    # remainder <= 2(5/128)^13/13! < 1/Q since exp(5/128) <= 128/123.
    require(operator_norm(a) <= 5*Q and 2*5**13*Q < 128**13*math.factorial(13),
            "Taylor premise")
    ident = point(np.eye(len(a.m), dtype=object)*Q)
    result = ident
    for k in range(12, 0, -1):
        result = ident + (a @ result).divide(128*k)
    result = Box(result.m, result.r+1)
    seq = [result]
    for _ in range(12):
        seq.append(seq[-1] @ seq[-1])
    return seq  # exp(A 2^k/128), k=0..12


def advance(seq, x, j):
    require(type(j) is int and 0 <= j < 1 << len(seq), "unsupported time")
    for bit, matrix in enumerate(seq):
        if j & (1 << bit):
            x = matrix @ x
    return x


def grid(seq, x, start, count_exponent):
    # 1/8 spacing. Build by doubling the number of enclosed columns.
    values = advance(seq, x, start)
    for k in range(count_exponent):
        values = values.extend(seq[k+4] @ values)
    return values


def derivative_rows(a, c):
    row = c
    terms = [row]
    for k in range(1, 6):
        row = (row @ a).divide(16*k)
        terms.append(row)
    return terms


def upper_certificate(seq, x, terms, start, idx):
    # Radius 1/16 around each of the 256 centers covers exactly 32 normalized
    # seconds. Enclose the first 6 Taylor terms in time, then the remainder.
    values = grid(seq, x, start+8, 8)
    bound = 0
    for mat in terms:
        row = Box(mat.m[idx:idx+1], mat.r[idx:idx+1])
        bound += (row @ values).mag[0]
    c_norm = sum(terms[0].mag[idx])
    x_max = values.mag.max()
    remainder = ceildiv(c_norm*x_max*2*5**6, Q*math.factorial(6)*16**6)
    finite = max(bound)+remainder
    # Every later strip is the same strip multiplied by exp(A*32)^j.
    # ||exp(A*u)||∞ <= exp(5/16) < 2 for |u| <= 1/16.
    block = operator_norm(seq[12])
    tail = ceildiv(2*c_norm*x_max*block, Q*Q)
    if block >= Q or 20*max(finite, tail) >= Q:
        return None
    return dict(start_128=start, covered_bound_Q=str(finite), later_bound_Q=str(tail),
                block_norm_Q=str(block), max_center_state_Q=str(x_max))


def lower_certificate(seq, x, c, start, idx):
    # One certified point outside 5% suffices for each cell and output.
    row = Box(c.m[idx:idx+1], c.r[idx:idx+1])
    values = row @ grid(seq, x, start, 6)
    gap = (abs(values.m)-values.r)[0]
    j = int(gap.argmax())
    if 20*gap[j] <= Q:
        return None
    return dict(time_128=start+16*j, abs_min_Q=str(gap[j]))


def certify_cell(key, lo, hi):
    r, q2, omega, _, _, low, high = system_key(key)
    a, c, x, b = cascade(r, q2, lo, hi)
    seq = powers(a)
    terms = derivative_rows(a, c)
    checks = {}
    for idx, name in enumerate(("motor", "load")):
        start = 128*omega[0]*high[idx]//(1000*Q)
        point_at = ceildiv(128*omega[1]*low[idx], 1000*Q)
        lower = lower_certificate(seq, x, c, point_at, idx)
        if lower is None:
            return None
        upper = upper_certificate(seq, x, terms, start, idx)
        if upper is None:
            return None
        checks[name] = dict(lower=lower, upper=upper)
    return dict(a_Q=[str(lo), str(hi)], b_Q=list(map(str, b)), **checks)


def cover(key, limit=14):
    _, _, _, start, _, _, _ = system_key(key)

    def visit(lo, hi, depth):
        cert = certify_cell(key, lo, hi)
        if cert is not None:
            yield cert
        else:
            require(depth < limit, f"unresolved damping cell {key} {lo/Q} {hi/Q}")
            cut = (lo+hi)//2
            yield from visit(lo, cut, depth+1)
            yield from visit(cut, hi, depth+1)

    return list(visit(start, Q, 0))


def check_cover(key, cells, *, recompute=True):
    _, _, omega, start, reported, low, high = system_key(key)
    position = start
    for cell in cells:
        lo, hi = map(int, cell["a_Q"])
        require(lo == position and lo < hi <= Q, "gap or overlap")
        position = hi
        if recompute:
            require(cell == certify_cell(key, lo, hi), "certificate disagreement")
        for i, out in enumerate(("motor", "load")):
            upper, lower = cell[out]["upper"], cell[out]["lower"]
            require(upper["start_128"]*1000*Q <= high[i]*128*omega[0]
                    and lower["time_128"]*1000*Q >= low[i]*128*omega[1],
                    "incorrect time rounding")
            require(20*max(int(upper[k]) for k in ("covered_bound_Q", "later_bound_Q")) < Q
                    and int(upper["block_norm_Q"]) < Q < 20*int(lower["abs_min_Q"]),
                    "threshold not isolated")
    require(position == Q and max(high) < reported, "incomplete cover or no separation")
    result = {}
    for i, out in enumerate(("motor", "load")):
        result[out] = [low[i], high[i]]
    result["both"] = [max(low), max(high)]
    return dict(table7_reference_ms=reported, ideal_settling_ms_open_closed=result,
                cells=len(cells), omega_Q=list(map(str, omega)), a_min_floor_Q=str(start),
                gap_at_least_ms=reported-max(high))


if __name__ == "__main__":
    import time

    for name in CASES:
        before = time.monotonic()
        data = cover(name)
        print(name, check_cover(name, data, recompute=False), round(time.monotonic()-before, 2),
              flush=True)
