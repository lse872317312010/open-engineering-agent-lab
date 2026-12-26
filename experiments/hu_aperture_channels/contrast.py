"""Cross-check the original exception and compare each intervention to both reference paths."""

import numpy as np
from study import CHANNELS, DIRECTIONS, check, inputs

PEAK = 179
LIMIT_A = 0.005
PERIOD = 50e-6
TICKS = 285


def midpoints(z):
    # End of half 0 drives tick 1. Ignore the unused final midpoint.
    halves = z["edge_half"]
    check(halves.ndim == 1 and len(halves) > 0, "empty half clock")
    ends = np.r_[np.flatnonzero(np.diff(halves)), len(halves) - 1]
    check(np.array_equal(halves[ends], np.arange(2 * TICKS)), "missing half")
    idx = ends[::2]
    times = z["edge_end_s"][idx]
    check(np.max(abs(times - (np.arange(TICKS) + 0.5) * PERIOD)) <= 2e-14, "shifted ADC")
    return idx[:-1]


def view(z, donor, group):
    target, source = midpoints(z), midpoints(donor)
    result = dict(z)
    for phase in CHANNELS[group]:
        key = f"edge_i{phase}_a"
        result[key] = z[key].copy()
        result[key][target] = donor[key][source]
    return result


def halves(x, y):
    changed = np.logical_or.reduce([x["compare_" + p] != y["compare_" + p] for p in "abc"])
    at = np.flatnonzero(changed)
    return dict(count=int(at.size), first=int(at[0]) if at.size else None)


def timing(a, b, x, y):
    from plan import prior

    delta = prior.diagnostics(x, y)
    actual = halves(a, b)
    check(
        actual["first"] == delta["first_applied_half"]
        and actual["count"] == delta["unequal_halves"],
        "applied half mismatch",
    )
    return delta


def residual(z, donor, peak):
    from independent import current

    error = np.abs(current(z) - current(donor))
    check(error.shape == (286,) and np.isfinite(error).all() and peak > 0, "endpoint data")
    largest = int(error.argmax())
    return dict(
        remaining_a=float(error[PEAK]),
        fraction=float(error[PEAK] / peak),
        peak_halved=bool(error[PEAK] <= 0.5 * peak),
        max_remaining_a=float(error[largest]),
        max_tick=largest,
        within_5ma=bool(error[largest] <= LIMIT_A),
    )


def baseline(pair):
    from contrasts import prefix, rail_difference
    from independent import check_donor, current, observed
    from read_shaft import load, swapped

    paths = inputs(pair)
    data = {k: load(p, pair[k].cell.n) for k, p in paths.items()}
    point = pair["A"].cell.point
    a, d = data["A"], data["D"]
    x, y = observed(a, point), observed(d, point)
    event = timing(a, d, x, y)
    check(
        event["first_input"] == 18
        and event["input_channels"] == ["adc_a"]
        and event["first_applied_half"] == 37
        and x["adc_time_ns"][18] == 875000,
        "registered timing",
    )
    gap = np.abs(current(a) - current(d))
    peak = float(gap[PEAK])
    check(int(gap.argmax()) == PEAK and peak > LIMIT_A, "known 5 mA negative")
    directions = {}
    for n, (own, other, all_sensors, first) in DIRECTIONS.items():
        z, donor, full, one = [data[k] for k in (own, other, all_sensors, first)]
        original = observed(z, point)
        single = observed(swapped(one, donor), point)
        one_event = timing(z, one, original, single)
        check(
            one_event["first_input"] == 18
            and one_event["input_channels"] == ["adc_a"]
            and one["adc_a"][18] == donor["adc_a"][18],
            "single ADC control",
        )
        prefix(z, one, one_event["first_applied_half"])
        check_donor(full, donor)
        all_event = timing(z, full, original, observed(donor, point))
        prefix(z, full, all_event["first_applied_half"])
        single_left = residual(one, donor, peak)
        check(not single_left["peak_halved"], "known single-point negative")
        directions[str(n)] = dict(
            single=single_left,
            whole_history=residual(full, donor, peak),
            single_timing=one_event,
            all_timing=all_event,
        )
    return data, dict(
        peak_tick=PEAK,
        peak_a=peak,
        passes_5ma=False,
        timing=event,
        input_codes=[int(k["adc_a"][18]) for k in (a, d)],
        raw_counts=[float(k["probe_ia"][18] * 1024) for k in (x, y)],
        rails=rail_difference(a, d),
        directions=directions,
    )


def compare(z, n, group, pair, data, peak, forecast):
    from contrasts import prefix
    from countercodes import validate
    from independent import observed

    own, other, all_sensors, _ = DIRECTIONS[n]
    source, donor, full = data[own], data[other], data[all_sensors]
    point = pair[own].cell.point
    sampled = view(z, donor, group)
    x = observed(source, point)
    y = observed(sampled, point)
    for phase in CHANNELS[group]:
        key = "adc_" + phase
        check(np.array_equal(z[key], donor[key]), "wrong donor channel " + key)
    event = timing(source, z, x, y)
    h = event["first_applied_half"]
    prefix(source, z, 2 * TICKS if h is None else h)
    all_delta = timing(full, z, observed(donor, point), y)
    h_full = all_delta["first_applied_half"]
    prefix(full, z, 2 * TICKS if h_full is None else h_full)
    first = validate(forecast, group, y, all_delta, TICKS)
    return dict(
        timing=event,
        prefix_match=True,
        versus_full=all_delta,
        full_prefix_match=True,
        first_input_check=first,
        **residual(z, donor, peak),
    )
