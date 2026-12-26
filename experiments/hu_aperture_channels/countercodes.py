"""Supplementary prediction of the first changed input relative to full replay."""

import numpy as np
from contrast import TICKS, midpoints
from study import CHANNELS, DIRECTIONS, check

REGISTER = "28893fbe19c60359d253a7a5613fe8426a957984"
SIGNALS = {
    "adc_a": ("probe_ia", "edge_ia_a", "A"),
    "adc_b": ("probe_ib", "edge_ib_a", "A"),
    "adc_bus": ("probe_bus", "edge_vdc_v", "V"),
    "encoder": ("nominal_theta", "edge_theta_rad", "rad"),
}


def differences(full, donor):
    from plan import prior

    pos = midpoints(full)
    analog = {key: np.r_[donor[key][0], full[field][pos]] for key, field, _ in SIGNALS.values()}
    codes = prior.analog_codes(analog, np.zeros((TICKS, 4)))
    changes = {}
    for name, (key, _, unit) in SIGNALS.items():
        at = np.flatnonzero(codes[name] != donor[name])
        first = None
        if len(at):
            k = int(at[0])
            first = dict(
                tick=k,
                stamp_ns=int(donor["adc_time_ns"][k]),
                receiver_input=float(analog[key][k]),
                donor_input=float(donor[key][k]),
                unit=unit,
                receiver_code=int(codes[name][k]),
                donor_code=int(donor[name][k]),
            )
        changes[name] = dict(count=len(at), first=first)
    return changes


def predict(changes, group, length):
    check(0 <= length <= TICKS, "unexpected observation window")
    replaced = {"adc_" + key for key in CHANNELS[group]}
    first = {
        k: r["first"]
        for k, r in changes.items()
        if k not in replaced and r["first"] is not None and r["first"]["tick"] < length
    }
    tick = min((r["tick"] for r in first.values()), default=None)
    return dict(
        first_input=tick,
        input_channels=[k for k, r in first.items() if r["tick"] == tick],
    )


def projections(n, pair, data):
    from independent import observed

    own, other, all_sensors, _ = DIRECTIONS[n]
    donor = observed(data[other], pair[own].cell.point)
    delta = differences(data[all_sensors], donor)
    return dict(
        by_channel=delta,
        external_codes_for_exact_input=[k for k, row in delta.items() if row["count"]],
        on_recorded_path={g: predict(delta, g, TICKS) for g in CHANNELS},
    )


def validate(changes, group, y, event, length):
    forecast = predict(changes, group, length)
    check(all(event[k] == v for k, v in forecast.items()), "different first input")
    k = forecast["first_input"]
    for name in forecast["input_channels"]:
        check(y[name][k] == changes[name]["first"]["receiver_code"], "wrong receiver code")
    return dict(ticks=length, **forecast, verified=True)
