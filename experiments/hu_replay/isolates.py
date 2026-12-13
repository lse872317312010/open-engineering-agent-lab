"""Independent digital comparisons and matched contrasts, always in base SI units."""

import hashlib
import math

import numpy as np

SENSORS = ("adc_a", "adc_b", "adc_bus", "encoder")
WORDS = tuple("u" + j + p for j in "12" for p in "abc")
LATCH = ("latch_a", "latch_b", "latch_c")
PINNED = SENSORS + WORDS + LATCH + ("owner", "slot", "ref", "ff", "adc_time_ns")
ADJACENT = [(1, 2), (2, 4), (4, 8)]
N = 40860
UNIT = 25e-6 / 819200


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def interventions(n):
    if n is None:
        return ADJACENT.copy()
    require(type(n) is int and n in (1, 2, 4), "unregistered grid pair")
    return [(n, 2 * n)]


def split(a, r, b, c, d):
    require(all(math.isfinite(v) for v in (a, r, b, c, d)), "non-finite contrast")
    total = d - a
    step = r - a
    diode = b - r
    fixed = b - a, d - c
    words = c - a, d - b

    def dominates(x, y):
        return (min(x) > 0 and total > 0 or max(x) < 0 and total < 0) and min(map(abs, x)) > max(
            map(abs, y)
        ) + 1e-10

    result = "mixed"
    if dominates(fixed, words):
        result = "fixed"
    if dominates(words, fixed):
        result = "words"
    err = max(
        abs(total - (step + diode + words[1])),
        abs(total - (words[0] + fixed[1])),
        abs(total - (sum(fixed) / 2 + sum(words) / 2)),
    )
    require(err <= 1e-11 * max(1, abs(a), abs(b), abs(c), abs(d), abs(r)), "split residual")
    return dict(
        total=total,
        quadrature=step,
        diode=diode,
        feedback=words[1],
        words_first=words[0],
        grid_last=fixed[1],
        fixed_symmetric=sum(fixed) / 2,
        words_symmetric=sum(words) / 2,
        interaction=words[1] - words[0],
        residual=err,
        screen=result,
    )


def measured(z, noise):
    angle = z["nominal_theta"] + noise[:, 3] * math.tau / 262144
    return {
        "adc_a": z["probe_ia"] * 1024 + noise[:, 0],
        "adc_b": z["probe_ib"] * 1024 + noise[:, 1],
        "adc_bus": z["probe_bus"] * 256 + noise[:, 2],
        "encoder": angle * 262144 / math.tau,
    }


def analog_codes(z, noise):
    """Round the actual apertures before any use of a donor history."""
    q = measured(z, noise)
    require(all(np.isfinite(x).all() for x in q.values()), "nonfinite aperture")
    rounded = {k: np.rint(v) for k, v in q.items()}
    return {
        "adc_a": np.clip(rounded["adc_a"], -2048, 2047).astype("<i4"),
        "adc_b": np.clip(rounded["adc_b"], -2048, 2047).astype("<i4"),
        "adc_bus": np.clip(rounded["adc_bus"], 0, 4095).astype("<i4"),
        "encoder": (rounded["encoder"] % 262144).astype("<i4"),
    }


def rails_expected(source, natural, blank):
    require(
        len(source) * 2 == len(natural) == len(blank)
        and all(v.ndim == 1 and v.dtype.kind in "iu" for v in (source, natural, blank))
        and all(np.all((v >= 0) & (v <= 7)) for v in (source, natural, blank)),
        "rail mask shape or range",
    )
    forced = np.repeat(source, 2)
    require(not np.any((natural ^ forced) & (7 ^ blank)), "nonblanked state changed")
    return forced


def discrepancy(x, y, end):
    require(
        x.ndim == y.ndim == end.ndim == 1
        and x.shape == y.shape == end.shape
        and end.dtype.kind == "i"
        and len(end) > 0,
        "different rail grids",
    )
    widths = np.diff(end, prepend=0)
    require(np.all(widths > 0), "time not increasing")
    at = np.flatnonzero(x != y)
    n = int(widths[at].sum())
    return dict(
        substeps=len(at),
        first=int(at[0]) if len(at) else None,
        units=n,
        duration_s=n * UNIT,
    )


def assert_pinned(a, b):
    for k in PINNED:
        require(np.array_equal(a[k], b[k]), "replay drift: " + k)


def diagnostics(x, y):
    """Tick ownership is zero-based. The first half uses the preceding U2."""
    length = len(x["encoder"])

    def changes(keys):
        require(
            all(x[k].shape == y[k].shape == (length,) for k in keys),
            "digital channel length",
        )
        return np.logical_or.reduce([x[k] != y[k] for k in keys])

    def first(mask):
        return int(np.argmax(mask)) if mask.any() else None

    inp = changes(SENSORS)
    issue = changes(WORDS)
    latch = changes(LATCH)
    applied = np.empty(2 * length, dtype=bool)
    applied[::2] = np.r_[False, changes(WORDS[3:])[:-1]]
    applied[1::2] = latch
    i, j, h = first(inp), first(issue), first(applied)
    require(j is None or (i is not None and j >= i), "word change before sensor difference")
    require(h is None or (j is not None and 2 * j < h), "latch before issue")
    fields = [] if i is None else [k for k in SENSORS if x[k][i] != y[k][i]]
    phase = (
        []
        if h is None
        else [
            k for k in (LATCH if h % 2 else WORDS[3:]) if x[k][(h - 1) // 2] != y[k][(h - 1) // 2]
        ]
    )
    return dict(
        first_input=i,
        first_adc=first(changes(SENSORS[:3])),
        first_encoder=first(changes(SENSORS[3:])),
        first_issue=j,
        first_latch=first(latch),
        first_applied_half=h,
        input_channels=fields,
        applied_channels=phase,
        input_ticks=int(inp.sum()),
        issued_ticks=int(issue.sum()),
        unequal_halves=int(applied.sum()),
    )


def threshold(x, y, noise, event):
    """Unwrapped pre-quantizer values in LSB, including the common injected noise."""
    i = event["first_input"]
    if i is None:
        return []
    a, b = measured(x, noise), measured(y, noise)
    records = []
    for k in event["input_channels"]:
        j = SENSORS.index(k)
        u, v = float(a[k][i]), float(b[k][i])
        lo = min(round(u), round(v))
        boundary = lo + 0.5
        require(min(u, v) <= boundary <= max(u, v), "missing code boundary")
        records.append(
            dict(
                channel=k,
                left_lsb=u,
                right_lsb=v,
                left_code=int(x[k][i]),
                right_code=int(y[k][i]),
                boundary_lsb=boundary,
                error_lsb=int(noise[i, j]),
                stamp_ns=int(x["adc_time_ns"][i]) if j < 3 else max(0, 50000 * i - 25000),
            )
        )
    return records
