"""Reconstruct feedback, field outputs, switching clocks and both acceptance decisions."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from p9_hold_verify import verify_sensor
from p9_pitch_drive import PROTOCOL
from p9_pitch_experiment import matrix
from p9_target_verify import PERIOD, TABLE_SHA, field_reader, stationary
from p9_tracking_plan import digest
from p9_tracking_verify import checked


def audit_feedback(wave, method, phase, applied, field, zero):
    theta = wave["theta_rad"][:-1]
    position = wave["encoder_angle_rad"][1:]
    speed = wave["encoder_speed_rad_s"][1:]
    if method in ("direct", "rolling", "swing", "ols14"):
        verify_sensor(
            14 if method == "ols14" else None, theta, wave["speed_rad_s"][:-1], position, speed
        )
        return 0.0
    lsb = math.tau / (1 << 14)
    codes = np.mod(np.rint(theta / lsb), 1 << 14)
    centers = codes * lsb
    checked("quantized input angle", wave["code_angle_rad"][1:], centers)
    i = phase[:-1]
    bus = wave["bus_v"][:-1]
    if method in ("adc12", "combined"):
        i = np.clip(np.rint(i * 1024), -2048, 2047) / 1024
        bus = np.clip(np.rint(bus * 4096 / 20), 0, 4095) * 20 / 4096
    ab = stationary(i)
    issued = stationary(np.rint(applied[1:-1] * 4096) / 4096)
    voltage = issued * (bus[:-1] + bus[1:]) / 2
    checked("voltage reconstructed from delayed PWM", wave["reconstructed_u_v"][2:], abs(voltage))
    r = 0.315 if method in ("rplus5", "combined") else 0.3
    gain = 1.02 if method == "combined" else 1.0

    return audit_flux_equation(wave, field, zero, ab, voltage, r, gain, codes, centers)


def audit_flux_equation(wave, field, zero, ab, voltage, r, gain, codes, centers):
    """Reconstruct the commissioned magnetic observer from its externally measured inputs."""
    lsb = math.tau / (1 << 14)
    position = wave["encoder_angle_rad"][1:]
    speed = wave["encoder_speed_rad_s"][1:]

    def magnetic(curr, angle):
        dq = curr * np.exp(-1j * (4 * angle + zero))
        return gain * field(angle, dq.real, dq.imag)[0]

    a = position[:-1]
    grad = (magnetic(ab[1:], a + 1e-5) - magnetic(ab[1:], a - 1e-5)) / 2e-5
    checked("independent linkage gradient", wave["flux_slope_wb_per_rad"][2:], abs(grad), 1e-9)
    faraday = (voltage - r * (ab[1:] + ab[:-1]) / 2) * PERIOD
    diff = faraday - (magnetic(ab[1:], a) - magnetic(ab[:-1], a))
    raw = np.real(np.conj(grad) * diff) / (abs(grad) ** 2 * PERIOD)
    residual = checked(
        "independent reconstructed raw speed", wave["raw_flux_speed_rad_s"][2:], raw, 1e-7
    )
    checked("initial feedback", speed[0], 0.0)
    expected = speed[:-1] + (-np.expm1(-PERIOD * 1600.0)) * (raw - speed[:-1])
    checked("causal low-pass speed", speed[1:], expected, 1e-8)
    delta = (np.diff(codes) + (1 << 13)) % (1 << 14) - (1 << 13)
    rel = (a + raw * PERIOD - centers[1:] + np.pi) % (2 * np.pi) - np.pi
    rel = np.where(delta != 0, -np.sign(delta) * lsb / 2 + speed[1:] * PERIOD / 2, rel)
    checked("initial encoder angle", position[0], centers[0])
    checked("subcode angle", position[1:], centers[1:] + np.clip(rel, -lsb / 2, lsb / 2), 1e-10)
    return residual


def inspect(root, r, field, zero):
    folder = root / r["key"]
    for file in ("signals", "edges"):
        if digest(folder / (file + ".npz")) != r[file + "_sha256"]:
            raise ValueError("evidence digest mismatch")
    with np.load(folder / "signals.npz") as archive:
        wave = {k: archive[k] for k in archive.files}
    t, w, theta = (wave[k] for k in ("t_s", "speed_rad_s", "theta_rad"))
    ticks = len(t) - 1
    checked("clock", t, np.arange(ticks + 1) * PERIOD)
    checked("sample index", wave["tick"], np.arange(ticks + 1), 0)
    checked("start angle", theta[0], np.deg2rad(r["angle_deg"]))
    checked("initial shaft speed", w[0], r["direction"] * 12 if r["method"] == "rolling" else 0)
    phase = np.column_stack([wave[f"i_{p}_a"] for p in "abc"])
    request = np.column_stack([wave[f"requested_duty_{p}"] for p in "abc"])
    applied = np.column_stack([wave[f"applied_duty_{p}"] for p in "abc"])
    checked("initial neutral actuation", applied[0], 0.5)
    checked("one-sample actuation delay", applied[1:], request[:-1])
    checked("three-wire currents", phase.sum(axis=1), 0)
    if np.any((request < 0) | (request > 1)) or np.any(
        abs(wave["iq_reference_a"][1:]) > 0.5 + 1e-12
    ):
        raise ValueError("PWM or reference exceeds range")
    dq = stationary(phase) * np.exp(-1j * (zero + 4 * theta))
    checked("current axes", wave["id_a"] + 1j * wave["iq_a"], dq)
    flux, torque = field(theta, dq.real, dq.imag)
    checked("independent field torque", wave["torque_nm"], torque)
    checked("independent field flux", wave["flux_alpha_wb"] + 1j * wave["flux_beta_wb"], flux)
    observer_error = audit_feedback(wave, r["method"], phase, applied, field, zero)
    with np.load(folder / "edges.npz") as e:
        start, end, k, gate = (e[col] for col in ("start_s", "end_s", "tick", "gate_bits"))
        if np.any(end <= start) or np.any(gate > 7) or np.any((np.diff(k) < 0) | (np.diff(k) > 1)):
            raise ValueError("invalid PWM order or duration")
        checked("contiguous dwells", start, np.r_[0.0, end[:-1]])
        if r["substeps"] == 2:
            checked("gates at both half steps", gate[::2], gate[1::2], 0)
            checked("half dwell timing", (end - start)[::2], (end - start)[1::2])
        idx = np.r_[np.flatnonzero(np.diff(k)), len(k) - 1][:ticks]
        checked("clock at final dwell", end[idx], t[1:])
        currents = np.column_stack([e["i" + p + "_a"] for p in "abc"])
        actual_gates = np.column_stack([(gate >> bit) & 1 for bit in (2, 1, 0)])
        weights = (end - start) / PERIOD
        for j in range(3):
            duty = np.bincount(k, weights=weights * actual_gates[:, j], minlength=ticks)[:ticks]
            checked("carrier duty integral", duty, np.rint(4096 * applied[1:, j]) / 4096, 2e-10)
        terminal = stationary(actual_gates.astype(float)) * e["bus_mid_v"] * weights
        volts = (
            np.bincount(k, weights=terminal.real)[:ticks]
            + 1j * np.bincount(k, weights=terminal.imag)[:ticks]
        )
        checked(
            "terminal voltage from physical gates",
            volts,
            wave["v_alpha_v"][1:] + 1j * wave["v_beta_v"][1:],
            2e-9,
        )
        checked("physical current endpoints", currents[idx], phase[1:])
        checked("bus endpoints", e["bus_v"][idx], wave["bus_v"][1:])
        checked("winding endpoints", e["winding_c"][idx], wave["winding_c"][1:])
        peak_i = float(np.max(abs(currents)))
        peak_v = float(max(10.8, np.max(e["bus_v"])))
        gate_count = len(end)
    checked("physical current peak", peak_i, r["peak_phase_a"])
    checked("bus voltage peak", peak_v, r["peak_bus_v"])
    safe = peak_i < 0.95 and peak_v <= 16
    signed = r["direction"]
    if r["group"] == "precision":
        ref = 0.03 * signed * (1 - np.cos(np.pi * np.minimum(t / 0.024, 1))) / 2
        checked("speed reference", wave["speed_ref_rad_s"], ref)
        load = (
            signed
            * r["load_nm"]
            * (1 - np.cos(np.pi * np.clip((t[:-1] - 0.0075) / 0.0025, 0, 1)))
            / 2
        )
        checked("signed load ramp", wave["load_nm"][1:], load)
        for group, start_at in (("hold", 0.03), ("steady", 0.05)):
            err = abs(w - ref)[round(start_at / PERIOD) + 1 :]
            if err.size:
                checked("physical peak speed error", r[group]["peak_error_rad_s"], err.max())
                checked(
                    "physical rms speed error", r[group]["rmse_rad_s"], np.sqrt(np.mean(err**2))
                )
            if r[group]["in_band_samples"] != np.count_nonzero(err <= 0.003):
                raise ValueError("in-band count differs")
        passed = ticks == 5000 and safe and r["hold"]["in_band_samples"] == 4400
    else:
        checked("signed external load", wave["load_nm"][1:], signed * r["load_nm"])
        travel = np.rad2deg(theta - theta[0]) * signed
        hit = np.flatnonzero(travel >= 15)
        first = int(hit[0]) if hit.size else None
        if (None if first is None else first * PERIOD * 1000) != r["first_ms"]:
            raise ValueError("full-pitch passage time differs")
        passed = safe and ticks == 9000 and first is not None and travel[: first + 1].min() > -15
        checked("final directed angle", travel[-1], r["final_directed_deg"])
    if bool(passed) != r["passed"] or safe != r["electrical_pass"]:
        raise ValueError("independent performance decision differs")
    return gate_count, observer_error, wave


def audit_work(root, field):
    from scipy.integrate import cumulative_simpson

    record = json.loads((root / "authority/report.json").read_bytes())
    if record["field_sha256"] != TABLE_SHA or record["protocol_sha256"] != digest(PROTOCOL):
        raise ValueError("authority input differs from experiment")
    maximum = 0.0
    x = np.linspace(0, 15, 15001)
    for case in record["cases"]:
        sign = case["direction"]
        theta = np.deg2rad(case["start_deg"] + sign * x)
        zero = np.zeros_like(theta)
        low, high = (field(theta, zero, np.full_like(theta, q))[1] for q in (-0.5, 0.5))
        net = sign * (high if sign == 1 else low) - case["load_nm"]
        work = cumulative_simpson(net, x=np.deg2rad(x), initial=0.0)
        maximum = max(
            maximum,
            checked(
                "independent energy barrier", case["energy_barrier_j"], -min(0, work.min()), 2e-8
            ),
        )
        checked("net work over full pitch", case["full_pitch_net_work_j"], work[-1], 1e-10)
        demand = sign * (case["load_nm"] + 1e-5 * 0.03)
        feasible = (low <= demand) & (demand <= high)
        checked(
            "length of constant-speed sectors",
            case["constant_speed_feasible_deg"],
            np.trapezoid(feasible.astype(float), x),
            0.003,
        )
    return maximum


def audit(table, root):
    zero, field = field_reader(table)
    pair = [
        json.loads((root / name / "report.json").read_bytes()) for name in ("primary", "refined")
    ]
    keys = ["-".join(job) for job in matrix()]
    steps = 0
    tick_count = 0
    max_observer = 0.0
    pairs = []
    for i, report in enumerate(pair, 1):
        if (
            report["protocol_sha256"] != digest(PROTOCOL)
            or report["field_sha256"] != TABLE_SHA
            or report["substeps"] != i
            or [r["key"] for r in report["runs"]] != keys
        ):
            raise ValueError("unexpected result matrix, input or resolution")
    for a, b in zip(*(d["runs"] for d in pair), strict=True):
        coarse, fine = (
            inspect(root / folder, r, field, zero) for folder, r in (("primary", a), ("refined", b))
        )
        for count, error, wave in (coarse, fine):
            steps += count
            tick_count += len(wave["tick"]) - 1
            max_observer = max(max_observer, error)
        n = min(len(coarse[2]["tick"]), len(fine[2]["tick"]))
        peaks = {
            k: float(np.max(abs(coarse[2][k][:n] - fine[2][k][:n])))
            for k in ("speed_rad_s", "torque_nm", "iq_a", "bus_v", "winding_c", "theta_rad")
        }
        pairs.append(
            dict(
                key=a["key"],
                decision_agrees=a["passed"] == b["passed"],
                both_complete=a["completed"] and b["completed"],
                peak_differences=peaks,
                passage_difference_ms=(
                    abs(a["first_ms"] - b["first_ms"])
                    if a.get("first_ms") is not None and b.get("first_ms") is not None
                    else None
                ),
            )
        )
    return dict(
        schema="oeal.p9.pitch-audit.v1",
        audited_runs=len(keys) * 2,
        control_ticks=tick_count,
        switch_endpoints=steps,
        max_observer_reconstruction_rad_s=max_observer,
        primary_sha256=digest(root / "primary/report.json"),
        refined_sha256=digest(root / "refined/report.json"),
        authority_sha256=digest(root / "authority/report.json"),
        work_reconstruction_error_j=audit_work(root, field),
        comparisons=pairs,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--table", type=Path, required=True)
    cli.add_argument("--results", type=Path, required=True)
    a = cli.parse_args()
    (a.results / "verification.json").write_text(
        json.dumps(audit(a.table, a.results), indent=2, allow_nan=False) + "\n"
    )
