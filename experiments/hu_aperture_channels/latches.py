"""Digital prefix check on archived B/C, stopping when a changed word would take effect."""

import math
from itertools import combinations

import numpy as np
from contrast import PERIOD, TICKS, midpoints
from countercodes import SIGNALS
from study import DIRECTIONS, check

REGISTER = "16e7ea154e299e0fd2f6e726f31ac6f74b9e4225"
KEYS = ("adc_bus", "encoder")


def sites(full, donor):
    from plan import prior

    at = midpoints(full)
    inputs = {key: np.r_[donor[key][0], full[field][at]] for key, field, _ in SIGNALS.values()}
    codes = prior.analog_codes(inputs, np.zeros((TICKS, 4)))
    return sorted(
        (int(i), key, int(codes[key][i]))
        for key in KEYS
        for i in np.flatnonzero(codes[key] != donor[key])
    )


def observation(full, donor, subset):
    """Make a private input view. Leave the stored donor commands unchanged."""
    src, dest = midpoints(full), midpoints(donor)
    z = dict(donor)
    for name in KEYS:
        field = SIGNALS[name][1]
        z[field] = donor[field].copy()
        z[name] = donor[name].copy()
    for k, name, code in subset:
        check(name in KEYS and 0 < k < TICKS, "unexpected site")
        field = SIGNALS[name][1]
        z[field][dest[k - 1]] = full[field][src[k - 1]]
        z[name][k] = code
    return z


def first_change(k, first, second, reference):
    for slot, compare in enumerate((first, second), start=1):
        changed = [
            p for p, v in zip("abc", compare, strict=True) if v != reference[f"u{slot}{p}"][k]
        ]
        if changed:
            h = 2 * k + slot
            tags = ["latch_" + p if slot == 1 else "u2" + p for p in changed]
            applied = h < 2 * TICKS
            return dict(
                first_issue=k,
                first_applied_half=h if applied else None,
                applied_channels=tags if applied else [],
            )
    return None


def prefix(z, cell, zero):
    """Specialization of hu_motion/audit.words to the frozen return mode, no tracking."""
    from audit import BIAS, abc, clip
    from review import CFG, Reference, measurements

    check(
        cell.case[2] == BIAS["candidate"] and not cell.tracking and cell.profile == "predict",
        "controller scope",
    )
    ref = Reference(CFG, cell.hz, 1, "hu_return_edge", 0.0)
    # measurements uses only the previous U1. It stays valid through the first changed
    # issue, where this replay stops. Later vectorized values are never used.
    seen = measurements(z, cell.point.setup, cell.profile, zero, ref)
    release = CFG["pre_ticks"] + CFG["pulse_ticks"]
    state = np.zeros(4, dtype=complex)
    pending = ref.eq
    rot = np.exp(2j * np.pi * np.arange(3) / 3)
    previous = np.array([z["compare_" + key][0] for key in "abc"])
    bias = 0j
    prediction = None
    decay = math.exp(-PERIOD / BIAS["time_constant_s"])
    limited = returning = False
    for k in range(TICKS):
        bus = seen["bus_v"][k]
        ref.limit = bus / math.sqrt(3)
        state[0] = complex(seen["id_a"][k], seen["iq_a"][k])
        if prediction is not None:
            estimate = (prediction - state[0]) / (ref.b * (1 + ref.g))
            bias = clip(decay * bias + (1 - decay) * estimate, BIAS["bias_limit_v"])
        goal = 1j * z["ref_q_a"][k]
        one, two, memory = ref.issued(state, goal)
        saturated = max(abs(one[0]), abs(two[0])) > ref.limit + 1e-10
        if goal:
            limited |= saturated
        elif k >= release:
            returning |= limited or saturated
        if returning:
            rr = ref.nominal_return
            rr.limit = ref.limit
            rr.radii = rr.limit * np.cumsum(rr.norm)[::2]
            equilibrium = clip(ref.eq + bias, ref.limit)
            rr.bias = np.array([equilibrium.real, equilibrium.imag])
            rr.bias_at = -np.cumsum(rr.maps @ rr.bias, axis=0)[::2]
            v1, v2, *_ = rr.allocate(state[0], clip(pending, ref.limit))
            memory = 0j
        else:
            v1, v2 = one[1], two[1]
        frame = zero + CFG["pole_pairs"] * seen["theta_rad"][k]
        lead = CFG["pole_pairs"] * seen["speed_rad_s"][k] * PERIOD / 2
        words = []
        for slot, v in enumerate((v1, v2), start=1):
            phase = abc(clip(v, ref.limit) * np.exp(1j * (frame + slot * lead)))
            center = (max(phase) + min(phase)) / 2
            words.append(np.rint(CFG["counter_levels"] * (0.5 + (phase - center) / bus)))
        change = first_change(k, *words, z)
        if change is not None:
            return change
        a = 2 / 3 * bus * (previous @ rot) / CFG["counter_levels"] * np.exp(-1j * frame)
        b = 2 / 3 * bus * (words[0] @ rot) / CFG["counter_levels"] * np.exp(-1j * (frame + lead))
        prediction = ref.g**2 * state[0] + ref.b * (ref.g * (a - ref.eq) + b - ref.eq)
        previous = words[1]
        pending = v2
        state[1:] = memory, 0j if returning else goal - state[0], pending
    return dict(first_issue=None, first_applied_half=None, applied_channels=[])


def enumerate_paths(n, data, pair, sources):
    from independent import observed
    from review import field

    own, other, replay, _ = DIRECTIONS[n]
    cell = pair[own].cell
    full, donor = data[replay], data[other]
    points = sites(full, observed(donor, cell.point))
    check(len(points) == {4: 2, 8: 3}[n], "unexpected site count")
    zero = field(sources).zero
    trials = []
    for size in range(len(points) + 1):
        for subset in combinations(points, size):
            event = prefix(observation(full, donor, subset), cell, zero)
            if not subset:
                check(event["first_issue"] is None, "donor does not reproduce")
            label = [i for i, point in enumerate(points) if point not in subset]
            trials.append(dict(donor_corrections=label, **event))
    same = [r["donor_corrections"] for r in trials if r["first_applied_half"] is None]
    minimum = min(map(len, same))
    return dict(
        sites=[
            dict(tick=k, channel=key, receiver=code, donor=int(donor[key][k]))
            for k, key, code in points
        ],
        trials=trials,
        minimum=minimum,
        solutions=[s for s in same if len(s) == minimum],
    )


def crosscheck(trials, record):
    expected = trials[-1]
    check(not expected["donor_corrections"], "wrong both prediction")
    if record["status"] != "complete":
        return None
    actual = record["versus_full"]
    return all(
        expected[k] == actual[k] for k in ("first_issue", "first_applied_half", "applied_channels")
    )
