"""Re-run four frozen startup cases with a quantized, center-aligned two-level bridge."""

import argparse
import csv
import hashlib
import json
import math
from itertools import groupby
from pathlib import Path

import numpy as np
from p9_target_loop import BUS, TRIP, TS, R, field_step, prepare, trial
from p9_target_startup import CASES_STARTUP, POLICY_FIELDS, build

from oeal.transforms import clarke

LEVELS = 4096
EDGE_COLUMNS = (
    "tick",
    "start_s",
    "end_s",
    "gate_abc",
    "ia_a",
    "ib_a",
    "ic_a",
    "v_alpha_v",
    "v_beta_v",
)


def dwells(carrier, duty):
    """Two half-carriers per control period; merge intervals with identical gate states."""
    pieces = []
    for _ in range(2):
        durations, vectors = carrier(TS / 2, duty)
        pieces.extend(
            (tuple(map(int, gates)), float(dt))
            for dt, gates in zip(durations, vectors, strict=True)
            if dt > 0
        )
    spans = [
        (gates, math.fsum(v for _, v in items))
        for gates, items in groupby(pieces, key=lambda x: x[0])
    ]
    realized = sum(np.asarray(gates) * (dt / TS) for gates, dt in spans)
    expected = np.rint(LEVELS * np.asarray(duty)) / LEVELS
    if not math.isclose(sum(dt for _, dt in spans), TS, rel_tol=1e-12) or not np.allclose(
        realized, expected, atol=2e-14, rtol=0
    ):
        raise ValueError("PWM dwell durations do not reproduce the quantized per-phase duty")
    return spans, realized


class SwitchedInterval:
    def __init__(self, carrier, writer):
        self.carrier, self.writer = carrier, writer
        self.edge_count = 0
        self.peak_a = 0.0
        self.peak_time_s = None
        self.first_over_s = None
        self.last_edge_s = 0.0
        self.max_duty_difference = 0.0
        self.copper_energy_j = 0.0

    def __call__(self, table, state, t, applied, load, tangent, substeps):
        spans, realized = dwells(self.carrier, applied)
        self.max_duty_difference = max(
            self.max_duty_difference, float(np.max(abs(realized - applied)))
        )
        flux_error = speed_error = 0.0
        tick = round(t / TS)
        elapsed = t
        for gates, duration in spans:
            voltage = np.asarray(clarke(*(BUS * x for x in gates))[:2])
            for _ in range(substeps):
                dt = duration / substeps
                before = state.field.current_abc_a
                state, fr, wr = field_step(table, state, elapsed, dt, voltage, load, tangent)
                after = state.field.current_abc_a
                self.copper_energy_j += dt * R * (np.dot(before, before) + np.dot(after, after)) / 2
                flux_error, speed_error = max(fr, flux_error), max(wr, speed_error)
                elapsed += dt
            curr = state.field.current_abc_a
            peak = float(max(abs(curr)))
            if self.peak_time_s is None or peak > self.peak_a:
                self.peak_a, self.peak_time_s = peak, elapsed
            if self.first_over_s is None and peak >= TRIP:
                self.first_over_s = elapsed
            self.writer.writerow(
                (tick, self.last_edge_s, elapsed, "".join(map(str, gates)), *curr, *voltage)
            )
            self.last_edge_s = elapsed
            self.edge_count += 1
        return state, flux_error, speed_error, np.asarray(clarke(*(BUS * realized))[:2])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score_pair(averaged, switched):
    count = min(len(averaged), len(switched))
    if not count or any(
        int(a["tick"]) != s["tick"] for a, s in zip(averaged[:count], switched[:count], strict=True)
    ):
        raise ValueError("incompatible control clocks")
    ticks = range(1, count)

    def rmse(name):
        return (
            math.sqrt(
                math.fsum((float(averaged[k][name]) - switched[k][name]) ** 2 for k in ticks)
                / len(ticks)
            )
            if ticks
            else None
        )

    return dict(
        steps=count - 1,
        duration_ms=(count - 1) * TS * 1000,
        speed_rmse_rad_s=rmse("speed_rad_s"),
        torque_rmse_nm=rmse("torque_nm"),
        phase_a_rmse_a=rmse("i_a_a"),
    )


def run(table_path, upstream, primary, output):
    reference = json.loads((primary / "report.json").read_bytes())
    if reference["sample_s"] != TS or reference["integration_substeps"] != 1:
        raise ValueError("expected the normal-step averaged bridge startup study")
    table, core, tuned = prepare(table_path, output)
    results = []
    for key, angle, load, sign in CASES_STARTUP:
        if key not in ("nominal", "blind_positive"):
            continue
        case = next(c for c in reference["cases"] if c["key"] == key)
        folder = output / key
        folder.mkdir(exist_ok=True)
        for arm in ("target_gain", "alignment_guard"):
            policy = build(arm, upstream)
            # build() verifies the pinned package before its carrier comparator is imported.
            from motulator.common.model import CarrierComparison

            carrier = CarrierComparison(N=LEVELS, return_complex=False)
            edges_path = folder / (arm + "-edges.tsv")
            with edges_path.open("w", newline="") as stream:
                writer = csv.writer(stream, delimiter="\t")
                writer.writerow(EDGE_COLUMNS)
                bridge = SwitchedInterval(carrier, writer)
                rows, record = trial(
                    table,
                    upstream,
                    core,
                    tuned,
                    key,
                    angle,
                    load,
                    sign,
                    arm,
                    1,
                    output,
                    controller_instance=policy,
                    advance_interval=bridge,
                    diagnostic_fields=POLICY_FIELDS if arm == "alignment_guard" else (),
                )
            avg = case["controllers"][arm]
            path = primary / avg["trace_path"]
            if (
                sha(path) != avg["trace_sha256"]
                or record["controller_config"] != avg["controller_config"]
            ):
                raise ValueError("reference trace or controller differs from paired run")
            with path.open(newline="") as stream:
                paired = score_pair(list(csv.DictReader(stream, delimiter="\t")), rows)
            results.append(
                dict(
                    case=key,
                    arm=arm,
                    average_status=avg["status"],
                    average_stop_ms=avg["stop_ms"],
                    average_sample_peak_a=avg["metrics"]["peak_phase_a"],
                    status=record["status"],
                    stop_ms=record["stop_ms"],
                    event=record["event"],
                    sampled_peak_a=record["metrics"]["peak_phase_a"],
                    edge_peak_a=bridge.peak_a,
                    edge_peak_time_s=bridge.peak_time_s,
                    first_edge_ge_trip_s=bridge.first_over_s,
                    copper_energy_j=bridge.copper_energy_j,
                    bridge_observed_s=bridge.last_edge_s,
                    dwell_count=bridge.edge_count,
                    max_duty_quantization=bridge.max_duty_difference,
                    common_window=paired,
                    edges_path=edges_path.relative_to(output).as_posix(),
                    edges_sha256=sha(edges_path),
                    waveform=record["trace_path"],
                    waveform_sha256=record["trace_sha256"],
                )
            )
    report = dict(
        schema="oeal.p9.startup-switching.v1",
        frequency_hz=1 / TS,
        resolution_levels=LEVELS,
        dc_bus_v=BUS,
        sampled_trip_a=TRIP,
        average_report_sha256=sha(primary / "report.json"),
        runs=results,
    )
    (output / "switching.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "upstream", "primary", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    run(args.table, args.upstream, args.primary, args.output)
