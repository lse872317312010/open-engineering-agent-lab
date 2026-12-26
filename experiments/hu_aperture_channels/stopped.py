"""Post-stop diagnostics. Never score or extrapolate a truncated path."""

import math
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from contrast import PEAK, PERIOD
from study import CHANNELS, DIRECTIONS, check, inputs


def replay_stop(n, group, pair, sources, data, record, detail, forecast):
    """Observe the same replay until it hits the original numerical domain guard."""
    import drive
    import produce

    codes, readings, currents, words = [], [], [], []
    normal_compare = drive.compare
    normal_receiver = produce.receiver(group)

    class Monitor(normal_receiver):
        def sample(self, k, state, bus, zero):
            from oeal.transforms import park

            if k == 0:
                readings.append((*state.field.current_abc_a[:2], bus, state.theta_rad))
            currents.append(complex(*park(*state.current_ab_a, zero + 4 * state.theta_rad)))
            result = super().sample(k, state, bus, zero)
            codes.append(self.raw_codes[-1])
            return result

        def capture_half(self, k, state, bus, first):
            readings.append((*state.field.current_abc_a[:2], bus, state.theta_rad))
            super().capture_half(k, state, bus, first)

    def count(*args):
        result = normal_compare(*args)
        words.append(result.copy())
        return result

    with tempfile.TemporaryDirectory() as tmp:
        with (
            patch.object(produce, "receiver", lambda requested: Monitor),
            patch.object(drive, "compare", count),
        ):
            row = produce.execute(n, group, pair, inputs(pair), sources, Path(tmp))
            check(row == record, "domain stop not reproduced")
    # Retain complete ticks only. No claim that the incomplete physical trajectory passed.
    length = math.floor(detail["last_in_domain_ms"] / (1000 * PERIOD) + 1e-10)
    if length == 0:
        return dict(complete_ticks=0)
    return inspect(n, group, pair, data, length, readings, codes, words, currents, forecast)


def inspect(n, group, pair, data, length, readings, codes, words, currents, forecast):
    from countercodes import validate
    from independent import current, observed
    from plan import prior

    own, other, full, _ = DIRECTIONS[n]
    point = pair[own].cell.point
    base = observed(data[own], point)
    donor = observed(data[other], point)
    check(
        0 < length < 285 and length <= min(len(readings), len(codes), len(currents)),
        "completed tick coverage",
    )
    analog = dict(
        zip(
            ("probe_ia", "probe_ib", "probe_bus", "nominal_theta"),
            np.asarray(readings[:length]).T,
            strict=True,
        )
    )
    for key in CHANNELS[group]:
        analog["probe_i" + key] = donor["probe_i" + key][:length]
    y = prior.analog_codes(analog, np.zeros((length, 4)))
    for key, column in zip(prior.SENSORS, np.asarray(codes[:length]).T, strict=True):
        check(np.array_equal(y[key], column), "stopped prefix ADC " + key)
    # The initializer precedes u1[0], u2[0], u1[1], u2[1], ...
    issued = np.asarray(words)
    check(issued.shape[1:] == (3,) and len(issued) >= 2 * length + 1, "missing compare words")
    for j, phase in enumerate("abc"):
        y["u1" + phase] = issued[1 : 2 * length : 2, j]
        y["u2" + phase] = issued[2 : 2 * length + 1 : 2, j]
        y["latch_" + phase] = y["u1" + phase]
        check(issued[0, j] == data[own]["compare_" + phase][0], "initial word changed")
    x = {key: values[:length] for key, values in base.items()}
    event = prior.diagnostics(x, y)
    h = event["first_applied_half"]
    before = length if h is None else 1 + h // 2
    check(np.array_equal(currents[:before], current(data[own])[:before]), "early current change")
    full_x = {key: values[:length] for key, values in donor.items()}
    reference = prior.diagnostics(full_x, y)
    h_full = reference["first_applied_half"]
    matched = length if h_full is None else 1 + h_full // 2
    check(np.array_equal(currents[:matched], current(data[full])[:matched]), "full prefix")
    forecast_check = validate(forecast, group, y, reference, length)
    return dict(
        complete_ticks=length,
        versus_full=reference,
        full_matched_tick_starts=matched,
        first_input_check=forecast_check,
        timing=event,
        matched_tick_starts=before,
        at_179_remaining_a=(
            float(abs(currents[PEAK] - current(data[other])[PEAK])) if PEAK < length else None
        ),
    )
