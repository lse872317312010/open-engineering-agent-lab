"""Identify phase resistance and effective blanking from bipolar locked-rotor electrical tests."""

import argparse
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from p9_deadtime_bridge import PROTOCOL, SPEC, DeadtimeBridge, EdgeLog, measurements
from p9_pitch_experiment import arrays
from p9_startup_switching import LEVELS
from p9_target_controller import _read_upstream
from p9_target_loop import MODEL_ZERO, TABLE_SHA, TS, P, prepare, sha, trial
from p9_target_verify import stationary
from p9_tracking_controller import EncoderTracking

from oeal.transforms import clarke, park

PLATEAU = round(SPEC["plateau_s"] / TS)
WINDOW = round(SPEC["measurement_window_s"] / TS)


def make_bridge(upstream, temperature, deadtime_ns, locked=False):
    _read_upstream(upstream)
    from motulator.common.model import CarrierComparison

    log = EdgeLog()
    bridge = DeadtimeBridge(
        CarrierComparison(N=LEVELS, return_complex=False),
        log,
        temperature,
        deadtime_ns,
        locked=locked,
    )
    return bridge, log


class CommissionCurrent(EncoderTracking):
    def __init__(self, core, tuned):
        super().__init__(core, tuned)
        self.tick = 0

    def step(self, *, i_abc_a, dc_bus_v, **_unused):
        currents, bus = measurements(i_abc_a, dc_bus_v)
        frame = MODEL_ZERO + P * math.radians(SPEC["locked_angle_deg"])
        d, q = park(*clarke(*currents)[:2], frame)
        iq = SPEC["commission_iq_a"][self.tick // PLATEAU]
        vd, vq, duty = self.current_command(d, q, iq, 0.0, frame, bus)
        self.diagnostics = dict(iq_reference_a=iq, vd_command_v=vd, vq_command_v=vq)
        self.tick += 1
        return duty


def plateau_fit(currents, command_v, pole_v, polarity_v):
    """Only electrical measurements and fixed window numbers enter the regressions."""
    expected = len(SPEC["commission_iq_a"]) * PLATEAU
    channels = tuple(
        np.asarray(v, dtype=complex) for v in (currents, command_v, pole_v, polarity_v)
    )
    if any(v.shape != (expected,) or not np.isfinite(v).all() for v in channels):
        raise ValueError("calibration requires a complete finite locked-rotor measurement record")
    records = []
    for j in range(len(SPEC["commission_iq_a"])):
        end = (j + 1) * PLATEAU
        region = slice(end - WINDOW, end)
        records.append([x[region].mean() for x in channels])
    means = np.asarray(records)
    chosen = means[SPEC["fit_plateaus"]]
    centered = chosen - chosen.mean(axis=0)
    i, cmd, pole, drop = centered.T

    def xy(z):
        return np.r_[z.real, z.imag]

    design = np.column_stack((xy(i), xy(drop)))
    if np.linalg.matrix_rank(design) != 2 or np.linalg.cond(design) > 1e4:
        raise ValueError("electrical calibration is not identifiable")
    paired = np.linalg.lstsq(design, xy(cmd), rcond=None)[0]
    fitted = float(np.vdot(i, pole).real / np.vdot(i, i).real)
    apparent = float(np.vdot(i, cmd).real / np.vdot(i, i).real)
    off_pole = np.mean(chosen[:, 2] - fitted * chosen[:, 0])
    off_cmd = np.mean(chosen[:, 1] - paired[0] * chosen[:, 0] - paired[1] * chosen[:, 3])
    residual = means[:, 2] - fitted * means[:, 0] - off_pole
    cmd_residual = means[:, 1] - paired[0] * means[:, 0] - paired[1] * means[:, 3] - off_cmd
    if min(fitted, paired[0]) <= 0:
        raise ValueError("electrical calibration is not identifiable")
    samples = []
    for j, (ref, row) in enumerate(zip(SPEC["commission_iq_a"], means, strict=True)):
        samples.append(
            dict(
                index=j,
                iq_ref_a=ref,
                fit=j in SPEC["fit_plateaus"],
                sample_count=WINDOW,
                current_ab_a=[row[0].real, row[0].imag],
                command_ab_v=[row[1].real, row[1].imag],
                pole_ab_v=[row[2].real, row[2].imag],
                polarity_ab_v=[row[3].real, row[3].imag],
                pole_residual_v=abs(residual[j]),
                command_residual_v=abs(cmd_residual[j]),
            )
        )
    return dict(
        pole_resistance_ohm=fitted,
        command_apparent_ohm=apparent,
        joint_resistance_ohm=float(paired[0]),
        joint_deadtime_s=float(paired[1] * TS),
        condition=float(np.linalg.cond(design)),
        samples=samples,
        validation_pole_error_v=max(abs(residual[SPEC["validation_plateaus"]])),
        validation_joint_error_v=max(abs(cmd_residual[SPEC["validation_plateaus"]])),
    )


def measured_signals(data):
    abc = np.column_stack([data[f"i_{p}_a"] for p in "abc"])
    readings = [measurements(i, v) for i, v in zip(abc, data["bus_v"], strict=True)]
    phase = np.array([r[0] for r in readings])
    bus = np.array([r[1] for r in readings])
    measured_current = stationary((phase[1:] + phase[:-1]) / 2)
    dc_mid = (bus[1:] + bus[:-1]) / 2
    delayed = np.column_stack([data["applied_duty_" + p][1:] for p in "abc"])
    pole = np.column_stack([data["pole_duty_" + p][1:] for p in "abc"])
    cmd = stationary(np.rint(LEVELS * delayed) / LEVELS) * dc_mid
    measured_pole = stationary(pole) * dc_mid
    sign = stationary(np.sign(phase[1:] + phase[:-1])) * dc_mid
    return measured_current, cmd, measured_pole, sign


def observations(bridge):
    return {
        **bridge.observations(),
        **dict(
            zip(("pole_duty_a", "pole_duty_b", "pole_duty_c"), bridge.capture.last, strict=True)
        ),
    }


def run(table_path, upstream, target, temperature, substeps, deadtime_ns=SPEC["deadtime_ns"]):
    target.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        work = Path(tmp)
        plant, core, tuned = prepare(table_path, work)
        bridge, log = make_bridge(upstream, temperature, deadtime_ns, locked=True)
        controller = CommissionCurrent(core, tuned)
        rows, rec = trial(
            plant,
            upstream,
            core,
            tuned,
            "fixture",
            SPEC["locked_angle_deg"],
            0.0,
            1,
            "dc_injection",
            substeps,
            work,
            controller_instance=controller,
            diagnostic_fields=("iq_reference_a", "vd_command_v", "vq_command_v"),
            advance_interval=bridge,
            sampled_bus=bridge.sampled_voltage,
            interval_observations=lambda: observations(bridge),
            reference_profile=lambda _t: (0.0, 0.0),
            horizon_s=TS * PLATEAU * len(SPEC["commission_iq_a"]),
        )
        if rec["status"] != "completed" or any(r["speed_rad_s"] != 0 for r in rows):
            raise ValueError("the independent locked-rotor experiment did not finish at rest")
        data = arrays(rows)
    fit = plateau_fit(*measured_signals(data))
    np.savez_compressed(target / "signals.npz", **data)
    log.save(target / "edges.npz")
    info = dict(
        schema="oeal.p9.resistance-fit.v1",
        field_sha256=TABLE_SHA,
        protocol_sha256=sha(PROTOCOL),
        initial_winding_c=temperature,
        substeps=substeps,
        deadtime_ns=deadtime_ns,
        angle_deg=SPEC["locked_angle_deg"],
        true_initial_ohm=float(data["resistance_ohm"][0]),
        true_final_ohm=float(data["resistance_ohm"][-1]),
        peak_phase_a=bridge.peak_a,
        peak_bus_v=bridge.max_v,
        signals_sha256=sha(target / "signals.npz"),
        edges_sha256=sha(target / "edges.npz"),
        **fit,
    )
    (target / "fit.json").write_text(json.dumps(info, indent=2, allow_nan=False) + "\n")
    return info


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "output"):
        cli.add_argument("--" + k, type=Path, required=True)
    cli.add_argument("--temperature", type=float, required=True)
    cli.add_argument("--substeps", type=int, choices=(1, 2), default=1)
    a = cli.parse_args()
    run(a.table, a.upstream, a.output, a.temperature, a.substeps)
