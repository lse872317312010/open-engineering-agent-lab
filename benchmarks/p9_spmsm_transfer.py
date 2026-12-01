"""Check the scope of an IM-to-SPMSM transfer and replay the shared linear PWM interface."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

CASES = ((0.28, 0.042), (5.28, 0.084), (7.78, 0.063), (10.28, 0.042), (3.0, 0.075), (8.5, 0.05))
PERIOD_S = 50e-6
END_S = 0.104
DUTY_TOL = 1e-7


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def centered_linear_duties(vd, vq, electrical_rad, bus):
    """Eqs. 16a,b,d of Tiitinen et al. (2023) for already attainable command vectors."""
    if bus <= 0 or not all(map(math.isfinite, (vd, vq, electrical_rad, bus))):
        raise ValueError("invalid modulation inputs")
    v = complex(vd, vq) * complex(math.cos(electrical_rad), math.sin(electrical_rad))
    half_beta = math.sqrt(3) / 2 * v.imag
    phases = (v.real, -v.real / 2 + half_beta, -v.real / 2 - half_beta)
    span = (max(phases) - min(phases)) / bus
    if span > 1 + 1e-12:
        raise ValueError("command outside the tested phase-span region of Eq. 16")
    center = 0.5 * (max(phases) + min(phases))
    return tuple(0.5 + (phase - center) / bus for phase in phases), span


def magnetic_check(model):
    path = model / "cycle-plant.json"
    native = read(path)
    geometry = read(model / "SPMSM_001.json")
    if geometry["name"] != "SPMSM_001" or native["schema"] != "oeal.cycle-plant.v1":
        raise ValueError("expected public SPMSM_001 cycle table")
    points = []
    for r in native["points"]:
        if r["id_a"] == 0 and r["iq_a"] == 0:
            d, q = r["values"][:2]
            if not math.isfinite(d) or not math.isfinite(q):
                raise ValueError("nonfinite field solution")
            points.append(
                dict(
                    angle_deg=r["angle_deg"], psi_d_wb=d, psi_q_wb=q, psi_dq_abs_wb=math.hypot(d, q)
                )
            )
    points.sort(key=lambda p: p["angle_deg"])
    if [p["angle_deg"] for p in points] != list(range(91)):
        raise ValueError("incomplete 0–90 degree zero-current FEM sweep")
    magnet = geometry["rotor"]["magnet"]["mat_type"]
    return dict(
        model_name=geometry["name"],
        pole_pairs=geometry["stator"]["winding"]["p"],
        rotor_class=geometry["rotor"]["__class__"],
        magnet=magnet["name"],
        magnet_br20_t=magnet["mag"]["Brm20"],
        magnet_hc_am=magnet["mag"]["Hc"],
        fem_points=len(points),
        min_flux_wb=min(p["psi_dq_abs_wb"] for p in points),
        max_flux_wb=max(p["psi_dq_abs_wb"] for p in points),
        paper_unexcited_initial_stator_flux_wb=0.0,
        paper_unexcited_initial_rotor_flux_wb=0.0,
        im_observer_direct_transfer=False,
        geometry_sha256=sha(model / "SPMSM_001.json"),
        table_sha256=sha(path),
        flux_sweep=points,
    )


def replay(folder, angle, load, machine):
    protocol, meta = read(folder / "effective-protocol.json"), read(folder / "startup.json")
    if (
        abs(math.degrees(protocol["initial_theta_mechanical_rad"]) - angle) > 1e-8
        or protocol["load_schedule"][-1][1] != load
        or protocol["sample_period_s"] != PERIOD_S
        or protocol["duty_delay_samples"] != 1
        or meta["end_s"] != END_S
        or meta["off_tick"] is not None
        or meta["field_substeps"] != 1
        or meta["table_sha256"] != machine["table_sha256"]
        or meta["protocol_sha256"] != sha(folder / "effective-protocol.json")
    ):
        raise ValueError("unexpected source trajectory, field table or control clock")
    count = limited = 0
    peak = radial_peak = worst_span = 0.0
    worst_tick = None
    with (folder / "control.csv").open() as f, (folder / "sensor-angle.csv").open() as g:
        for i, (r, s) in enumerate(zip(csv.DictReader(f), csv.DictReader(g), strict=True)):
            if (
                int(r["tick"]) != i
                or int(s["tick"]) != i
                or any(abs(float(t) - i * PERIOD_S) > 1e-9 for t in (r["start_s"], s["time_s"]))
            ):
                raise ValueError("mismatched control and sampled sensor clocks")
            vd, vq, bus, theta = map(
                float,
                (r["vd_command_v"], r["vq_command_v"], r["bus_read_v"], s["read_electrical_rad"]),
            )
            duties, span = centered_linear_duties(vd, vq, theta, bus)
            archived = tuple(float(r["duty_" + p]) for p in "abc")
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in archived):
                raise ValueError("invalid archived duties")
            discrepancy = max(abs(a - b) for a, b in zip(duties, archived, strict=True))
            ratio = max(1, math.sqrt(3) * math.hypot(vd, vq) / bus)
            native, _ = centered_linear_duties(vd / ratio, vq / ratio, theta, bus)
            radial_peak = max(
                radial_peak, *(abs(a - b) for a, b in zip(native, archived, strict=True))
            )
            if discrepancy > peak:
                peak, worst_tick = discrepancy, i
            worst_span = max(worst_span, span)
            limited += int(r["voltage_limited"])
            count += 1
    if count != round(END_S / PERIOD_S) or peak > DUTY_TOL or radial_peak > 1e-12:
        raise ValueError("native trajectory or centered-duty replay outside acceptance")
    return dict(
        angle_deg=angle,
        load_nm=load,
        ticks=count,
        peak_duty_error=peak,
        worst_tick=worst_tick,
        phase_span_max_pu=worst_span,
        pi_limited_ticks=limited,
        target_radial_replay_peak_error=radial_peak,
        control_sha256=sha(folder / "control.csv"),
        sensor_sha256=sha(folder / "sensor-angle.csv"),
    )


def audit(model, native):
    machine = magnetic_check(model)
    runs = [replay(native / f"powered-a{a}-l{load}-s1", a, load, machine) for a, load in CASES]
    return dict(
        schema="oeal.p9-spmsm-transfer.v1",
        doi="10.1109/IEMDC55163.2023.10238938",
        machine=machine,
        modulation=dict(
            sample_period_us=50,
            case_count=len(runs),
            ticks=sum(r["ticks"] for r in runs),
            phase_comparisons=3 * sum(r["ticks"] for r in runs),
            peak_duty_error=max(r["peak_duty_error"] for r in runs),
            tolerance_abs=DUTY_TOL,
            phase_span_max_pu=max(r["phase_span_max_pu"] for r in runs),
            outside_hexagon_ticks=0,
            pi_limited_ticks=sum(r["pi_limited_ticks"] for r in runs),
            target_radial_replay_peak_error=max(r["target_radial_replay_peak_error"] for r in runs),
        ),
        runs=runs,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("model", "native", "output"):
        p.add_argument("--" + arg, required=True, type=Path)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(audit(args.model, args.native), indent=2, allow_nan=False) + "\n"
    )
