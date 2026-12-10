"""Run matched 250-ms closed-loop experiments using independent electrical commissioning."""

import argparse
import json
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p9_deadtime_bridge import PROTOCOL, SPEC, measurements
from p9_hold_experiment import speed_score
from p9_pitch_experiment import arrays
from p9_pmsm_preflight import COMMIT, TREE_SHA256
from p9_resistance_commission import make_bridge, observations
from p9_resistance_commission import run as commission
from p9_sparse_encoder import FLUX_FIELDS, FluxEncoder, ShaftCode
from p9_target_loop import MODEL_ZERO, TABLE_SHA, TS, prepare, sha, trial
from p9_tracking_controller import ENCODER_FIELDS, EncoderTracking, TorqueMap
from p9_tracking_plan import reference

from oeal.transforms import clarke

SENSOR_FIELDS = (
    "recon_alpha_v",
    "recon_beta_v",
    "adc_bus_v",
    *(f"adc_{p}_a" for p in "abc"),
    *(f"observed_duty_{p}" for p in "abc"),
)


ACTUATION_FILE = PROTOCOL.with_name("p9-deadtime-compensation.json")
ACTUATION = json.loads(ACTUATION_FILE.read_bytes())


def matrix():
    for c in SPEC["cases"]:
        if c["key"].startswith(SPEC["core_sector"]):
            for t, blank, policies in (
                (25, SPEC["deadtime_ns"], SPEC["policies"]),
                (65, SPEC["deadtime_ns"], ("prior_pole", "fitted_sign", "fitted_pole")),
                (25, 0, ("prior_pole", "fitted_pole")),
            ):
                for method in policies:
                    yield c, t, blank, method
        else:
            for temperature in SPEC["temperatures_c"]:
                yield c, temperature, SPEC["deadtime_ns"], "fitted_pole"


def compensation_matrix():
    by_key = {c["key"]: c for c in SPEC["cases"]}
    for key in ACTUATION["cases"]:
        for temp in ACTUATION["temperatures_c"]:
            yield by_key[key], temp, ACTUATION["deadtime_ns"], ACTUATION["method"]


def select_estimates(policy, fit):
    if policy == ACTUATION["method"]:
        return fit["pole_resistance_ohm"], fit["joint_deadtime_s"] / TS
    if policy not in SPEC["policies"]:
        raise ValueError("unsupported feedback policy")
    if policy.startswith("prior_"):
        return SPEC["prior_resistance_ohm"], 0.0
    if policy == "fitted_sign":
        return fit["joint_resistance_ohm"], fit["joint_deadtime_s"] / TS
    return fit["pole_resistance_ohm"], 0.0


class MeasuredFeedback:
    def __init__(self, inner, observer, policy, coefficient, capture):
        self.inner, self.estimator = inner, observer
        self.policy, self.coefficient, self.capture = policy, coefficient, capture
        self.previous_phase = None
        self.config = {
            **inner.config,
            "sensor": "14-bit shaft code and 12-bit phase/bus ADC",
            "voltage_channel": policy.split("_")[-1],
            "observer_resistance_ohm": observer.resistance,
        }
        self.diagnostics = {}

    def step(
        self, *, i_abc_a, dc_bus_v, speed_ref_rad_s, encoder_position_rad, encoder_speed_rad_s
    ):
        phases, bus = measurements(i_abc_a, dc_bus_v)
        observer = self.estimator
        duty = observer.applied
        if self.policy.endswith("_pole"):
            duty = self.capture.last
        elif self.policy == "fitted_sign" and self.previous_phase is not None:
            duty = tuple(
                d - self.coefficient * np.sign(i + j)
                for d, i, j in zip(duty, phases, self.previous_phase, strict=True)
            )
        mean_bus = (bus + observer.bus) / 2 if observer.bus is not None else bus
        va, vb, _ = clarke(*duty)
        angle, speed = observer.step(encoder_position_rad, phases, bus, measured_duty=duty)
        issued = self.inner.step(
            i_abc_a=phases,
            dc_bus_v=bus,
            speed_ref_rad_s=speed_ref_rad_s,
            encoder_position_rad=angle,
            encoder_speed_rad_s=speed,
        )
        if self.policy == ACTUATION["method"]:
            issued = tuple(
                float(np.clip(d + self.coefficient * np.sign(i), 0, 1))
                for d, i in zip(issued, phases, strict=True)
            )
        observer.record_duty(issued)
        self.previous_phase = phases
        self.diagnostics = {
            **self.inner.diagnostics,
            "code_angle_rad": encoder_position_rad,
            "raw_flux_speed_rad_s": observer.raw_speed,
            "flux_slope_wb_per_rad": observer.flux_slope,
            "reconstructed_u_v": observer.u_magnitude,
            **dict(
                zip(SENSOR_FIELDS, (va * mean_bus, vb * mean_bus, bus, *phases, *duty), strict=True)
            ),
        }
        return issued


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2, allow_nan=False) + "\n")


def single(job):
    table, upstream, output, c, temp, blank, method, sub = job
    folder = output / {1: "primary", 2: "refined", 4: "quarter"}[sub]
    key = f"{c['key']}-{temp}C-{blank}ns-{method}"
    target = folder / key
    target.mkdir(parents=True, exist_ok=False)
    fit_path = output / f"commissioning/{temp}C-{min(sub, 2)}/fit.json"
    fit = json.loads(fit_path.read_bytes())
    if fit["field_sha256"] != TABLE_SHA or fit["protocol_sha256"] != sha(PROTOCOL):
        raise ValueError("incompatible commissioning evidence")
    r, k = select_estimates(method, fit)
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        work = Path(tmp)
        plant, core, tuned = prepare(table, work)
        bridge, log = make_bridge(upstream, temp, blank)
        observer = FluxEncoder(CyclePlant(table, MODEL_ZERO), resistance=r)
        control = MeasuredFeedback(
            EncoderTracking(core, tuned, TorqueMap.from_file(table)),
            observer,
            method,
            k,
            bridge.capture,
        )
        case = {**c, "partition": "held_out", "speed_magnitude_rad_s": SPEC["speed_rad_s"]}
        t = np.arange(round(SPEC["horizon_s"] / TS) + 1) * TS
        _, speed, _, load, _ = reference(case, t)

        def profile(time):
            tick = round(time / TS)
            return speed[tick], load[tick]

        rows, rec = trial(
            plant,
            upstream,
            core,
            tuned,
            key,
            c["initial_deg"],
            c["load_magnitude_nm"],
            c["direction"],
            "measured_encoder",
            sub,
            work,
            controller_instance=control,
            diagnostic_fields=(*ENCODER_FIELDS, *FLUX_FIELDS, *SENSOR_FIELDS),
            advance_interval=bridge,
            sampled_bus=bridge.sampled_voltage,
            interval_observations=lambda: observations(bridge),
            reference_profile=profile,
            encoder_feedback=True,
            encoder_adapter=ShaftCode(),
            horizon_s=SPEC["horizon_s"],
        )
        data = arrays(rows)
    np.savez_compressed(target / "signals.npz", **data)
    log.save(target / "edges.npz")
    done = rec["status"] == "completed"
    hold = speed_score(rows, SPEC["speed_rad_s"], SPEC["score_after_s"], done)
    steady = speed_score(rows, SPEC["speed_rad_s"], SPEC["steady_after_s"], done)
    sampled = max(np.abs(data[f"i_{p}_a"]).max() for p in "abc")
    electrical = (
        max(sampled, bridge.peak_a) < SPEC["phase_cap_a"] and bridge.max_v <= SPEC["dc_cap_v"]
    )
    voltage_error = (data["recon_alpha_v"][2:] - data["v_alpha_v"][1:-1]) + 1j * (
        data["recon_beta_v"][2:] - data["v_beta_v"][1:-1]
    )
    grade = dict(
        key=key,
        case=c["key"],
        temperature_c=temp,
        deadtime_ns=blank,
        method=method,
        substeps=sub,
        partition="transfer" if c["key"].startswith("C") else "core",
        direction=c["direction"],
        initial_deg=c["initial_deg"],
        load_nm=c["load_magnitude_nm"],
        fit_sha256=sha(fit_path),
        observer_resistance_ohm=r,
        inferred_deadtime_ns=k * TS * 1e9,
        true_initial_ohm=data["resistance_ohm"][0],
        true_final_ohm=data["resistance_ohm"][-1],
        completed=done,
        status=rec["status"],
        ticks=len(rows) - 1,
        sampled_phase_a=sampled,
        peak_phase_a=bridge.peak_a,
        peak_bus_v=bridge.max_v,
        final_winding_c=data["winding_c"][-1],
        voltage_rms_v=float(np.sqrt(np.mean(abs(voltage_error) ** 2)))
        if len(voltage_error)
        else None,
        blank_phase_steps=int(bridge.blank_phase_steps),
        zero_cross_blank_phases=int(bridge.zero_cross_blank_phases),
        electrical_pass=bool(electrical),
        hold=hold,
        steady=steady,
        passed=bool(electrical and hold["passed"]),
        signals_sha256=sha(target / "signals.npz"),
        edges_sha256=sha(target / "edges.npz"),
    )
    write_json(target / "score.json", grade)
    return grade


def run(table, upstream, output, jobs=3):
    output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        requests = [
            pool.submit(
                commission, table, upstream, output / f"commissioning/{t}C-{s}", float(t), s
            )
            for s in (1, 2)
            for t in SPEC["temperatures_c"]
        ]
        for req in requests:
            req.result()
        track_matrix(pool, table, upstream, output)


def track_matrix(pool, table, upstream, output):
    schedule = [
        (table, upstream, output, c, t, b, m, s)
        for s in (1, 2)
        for c, t, b, m in (*matrix(), *compensation_matrix())
    ]
    all_scores = list(pool.map(single, schedule))
    report(output, all_scores)


def report(output, all_scores):
    for sub, folder in enumerate(("primary", "refined"), 1):
        write_json(
            output / folder / "report.json",
            dict(
                schema="oeal.p9.resistance-runs.v1",
                substeps=sub,
                field_sha256=TABLE_SHA,
                protocol_sha256=sha(PROTOCOL),
                actuation_sha256=sha(ACTUATION_FILE),
                upstream_commit=COMMIT,
                upstream_python_tree_sha256=TREE_SHA256,
                runs=[s for s in all_scores if s["substeps"] == sub],
            ),
        )
    write_json(
        output / "commissioning/report.json",
        dict(
            schema="oeal.p9.commissioning.v1",
            protocol_sha256=sha(PROTOCOL),
            fits=[
                json.loads((output / f"commissioning/{t}C-{s}/fit.json").read_bytes())
                for s in (1, 2)
                for t in SPEC["temperatures_c"]
            ],
        ),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("table", "upstream", "output"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=3)
    a = cli.parse_args()
    run(a.table, a.upstream, a.output, a.jobs)
