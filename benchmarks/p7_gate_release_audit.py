"""Audit the electrical and thermal ledgers after a commanded inverter shutdown."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

CASES = ((0.28, 0.042), (5.28, 0.084), (7.78, 0.063), (10.28, 0.042), (3.0, 0.075), (8.5, 0.05))
START, STOP = 0.094, 0.104
TIME_TOL = 1e-10


def close(value, expected, tol, name):
    if not math.isfinite(value) or not math.isfinite(expected) or abs(value - expected) > tol:
        raise ValueError(f"{name}: {value} differs from {expected}")


def verify_prefix(first, second, column, through, tick_column=False):
    """Compare the original header and each original data line through the shared boundary."""
    h = hashlib.sha256()
    n = 0
    with first.open("rb") as a, second.open("rb") as b:
        header = a.readline()
        if header != b.readline():
            raise ValueError(f"{first.name} headers differ")
        h.update(header)
        idx = header.decode().strip().split(",").index(column)
        last = None
        for line in a:
            stamp = float(line.split(b",", idx + 1)[idx])
            if stamp > through + 1e-10:
                break
            if line != b.readline():
                raise ValueError(f"{first.name} mismatch at row {n + 1}")
            n += 1
            last = stamp
            h.update(line)
    close(
        last if last is not None else math.nan,
        through,
        0.0 if tick_column else TIME_TOL,
        "prefix end",
    )
    return dict(rows=n, sha256=h.hexdigest())


def phases(r):
    return [r[f"i_{p}_a"] for p in "abc"]


def numbers(path):
    with path.open() as f:
        for row in csv.DictReader(f):
            yield {k: float(v) for k, v in row.items()}


def energy_ledger(initial, tail, thermal, bus, config):
    """Integrate measured currents and voltages and match the reported cumulative ledgers."""
    prev = initial
    start = prev["end_s"]
    close(start, START, TIME_TOL, "shutdown time")
    cap = bus["capacitance_uf"] * 1e-6
    esr = bus["frontend"]["esr_ohm"]
    drop = config["bridge"]["diode_drop_v"]
    energies = dict.fromkeys(("bridge_j", "discharge_j", "esr_j", "source_j", "source_r_j"), 0.0)
    peak = initial["bus_v"]
    peak_phase = max(map(abs, phases(initial)))
    modes = set()
    applied = [0.0, 0.0, 0.0]
    total_heat = 0.0
    windows = 0
    impulse = 0.0
    max_misfit = 0.0
    cap0 = initial["cap_v"]
    for r in tail:
        dt = r["dwell_s"]
        if not 0 < dt <= bus["tail_us"] * 1e-6 + TIME_TOL:
            raise ValueError("unexpected freewheel dwell duration")
        close(r["end_s"] - prev["end_s"], dt, TIME_TOL, "tail clock")
        before, after = phases(prev), phases(r)
        close(sum(after), 0.0, 1e-9, "phase neutral")
        rail = r["mid_bus_v"]
        mode = tuple(r[f"diode_{p}"] for p in "abc")
        modes.add(mode)
        for phase, y, m in zip("abc", after, mode, strict=True):
            v = r[f"pole_{phase}_v"]
            if m not in (-1, 0, 1) or m * y < -1e-9 or not -drop - 1e-7 <= v <= rail + drop + 1e-7:
                raise ValueError("inadmissible diode direction or pole voltage")
            if m:
                close(v, -drop if m > 0 else rail + drop, 2e-7, "diode rail")
            else:
                close(y, 0.0, 1e-9, "floating phase current")
        bridge = (sum(min(v, 0.0) for v in before) + sum(min(v, 0.0) for v in after)) / 2
        close(r["bridge_a"], bridge, 1e-8, "return current")
        source = max(0.0, (bus["source_v"] - rail) / bus["source_ohm"])
        discharge = r["chopper_on"] * rail / bus["chopper"]["ohm"]
        cap_a = source - bridge - discharge
        close(r["source_a"], source, 1e-8, "blocking supply")
        close(r["discharge_a"], discharge, 1e-8, "chopper current")
        close(r["sink_a"], 0.0, 1e-12, "disabled sink")
        close(r["cap_a"], cap_a, 1e-8, "capacitor KCL")
        close(r["cap_v"], prev["cap_v"] + dt * cap_a / cap, 2e-8, "capacitor charge")
        close(r["bus_v"], r["cap_v"] + esr * cap_a, 2e-8, "terminal ESR")
        for k, w in (
            ("bridge_j", rail * bridge),
            ("source_j", bus["source_v"] * source),
            ("source_r_j", bus["source_ohm"] * source**2),
            ("discharge_j", rail * discharge),
            ("esr_j", esr * cap_a**2),
        ):
            energies[k] += dt * w
            close(energies[k], r[k] - initial[k], 2e-9, k)
        delta_cap = cap * (r["cap_v"] ** 2 - cap0**2) / 2
        close(delta_cap, r["capacitor_j"] - initial["capacitor_j"], 2e-9, "stored energy")
        residual = (
            energies["source_j"]
            - energies["source_r_j"]
            - energies["bridge_j"]
            - energies["esr_j"]
            - energies["discharge_j"]
            - delta_cap
        )
        close(residual, 0.0, 2e-9, "DC-link energy balance")
        max_misfit = max(max_misfit, abs(residual))
        impulse += 500 * dt * (r["torque_nm"] + prev["torque_nm"])
        heat = r["resistance_ohm"] * dt / 3
        for i, (a, b) in enumerate(zip(before, after, strict=True)):
            applied[i] += heat * (a * a + a * b + b * b)
        if windows < len(thermal) and abs(thermal[windows]["time_s"] - r["end_s"]) < TIME_TOL:
            for p, h in zip("abc", applied, strict=True):
                close(h, thermal[windows][f"energy_{p}_j"], 1e-10, "phase copper heat")
            total_heat += sum(applied)
            applied = [0.0, 0.0, 0.0]
            windows += 1
        peak = max(peak, r["bus_v"], r["bus_start_v"])
        peak_phase = max(peak_phase, *map(abs, after))
        prev = r
    close(prev["end_s"], STOP, TIME_TOL, "freewheel endpoint")
    if windows != 100 or windows != len(thermal) or sum(applied) > 1e-10:
        raise ValueError("incomplete thermal coupling after shutdown")
    return dict(
        end_speed_rad_s=prev["speed_rad_s"],
        post_impulse_mnms=impulse,
        peak_bus_v=peak,
        peak_phase_a=peak_phase,
        returned_j=-energies["bridge_j"],
        max_dc_energy_residual_j=max_misfit,
        stored_change_j=delta_cap,
        winding_heat_j=total_heat,
        energy_delta_j=energies,
        thermal_windows=windows,
        diode_modes=[list(map(int, m)) for m in sorted(modes)],
        end_temperature_c=[thermal[-1][f"temp_{p}_c"] for p in "abc"],
    )


def powered_tail(folder, initial):
    prev = initial
    peak = initial["bus_v"]
    phase = max(map(abs, phases(initial)))
    impulse = 0.0
    for r in numbers(folder / "switching.csv"):
        if r["end_s"] <= START + TIME_TOL:
            continue
        close(r["start_s"], prev["end_s"], TIME_TOL, "powered dwell clock")
        impulse += 500 * r["dwell_s"] * (prev["torque_nm"] + r["torque_nm"])
        peak = max(peak, r["bus_start_v"], r["bus_v"])
        phase = max(phase, *map(abs, phases(r)))
        prev = r
    close(prev["end_s"], STOP, TIME_TOL, "powered observation end")
    return dict(
        end_speed_rad_s=prev["speed_rad_s"],
        post_impulse_mnms=impulse,
        peak_bus_v=peak,
        peak_phase_a=phase,
    )


def audit(root, angle, load, sub, archive, manifest):
    suffix = f"a{angle}-l{load}-s{sub}"
    powered = root / ("powered-" + suffix)
    cut = root / ("release-" + suffix)
    pmeta = json.loads((powered / "startup.json").read_bytes())
    cmeta = json.loads((cut / "startup.json").read_bytes())
    for meta, folder in ((pmeta, powered), (cmeta, cut)):
        if (
            meta["protocol_sha256"]
            != hashlib.sha256((folder / "effective-protocol.json").read_bytes()).hexdigest()
            or meta["detect_tick"] is not None
            or meta["field_substeps"] != sub
        ):
            raise ValueError("native settings/provenance mismatch")
        close(meta["end_s"], STOP, TIME_TOL, "configured observation end")
    if (
        cmeta.get("gate_off_reason") != "commanded"
        or cmeta["off_tick"] != 1880
        or cmeta.get("commanded_off_tick") != 1880
        or pmeta["off_tick"] is not None
    ):
        raise ValueError("unexpected gate event")
    config = json.loads((cut / "effective-protocol.json").read_bytes())
    if config.pop("commanded_off_tick") != 1880 or config != json.loads(
        (powered / "effective-protocol.json").read_bytes()
    ):
        raise ValueError("powered and gate-off protocols differ beyond the gate request")
    if (
        cmeta["table_sha256"] != pmeta["table_sha256"]
        or cmeta["solver_sha256"] != pmeta["solver_sha256"]
    ):
        raise ValueError("different field or native solver")
    prefix = {}
    checks = [
        ("switching.csv", "end_s", START),
        ("control.csv", "tick", 1879),
        ("impulse-control.csv", "tick", 1879),
        ("thermal.csv", "time_s", START),
    ]
    for n, k, t in checks:
        prefix[n] = verify_prefix(cut / n, powered / n, k, t, k == "tick")
        if archive is not None and sub == 1:
            ref = archive / ("d92-" + suffix) / n
            if prefix[n] != verify_prefix(cut / n, ref, k, t, k == "tick"):
                raise ValueError("archived pre-release trajectory differs")
    if manifest is not None and sub == 1:
        reference = manifest["rows"]["d92-" + suffix]
        if (
            prefix != reference["prefix"]
            or pmeta["protocol_sha256"] != reference["effective-protocol.json_sha256"]
        ):
            raise ValueError("run differs from the v49 published baseline")
    with (cut / "switching.csv").open() as f:
        last = None
        for r in csv.DictReader(f):
            last = r
    initial = {k: float(v) for k, v in last.items()}
    thermal = [r for r in numbers(cut / "thermal.csv") if r["time_s"] > START + TIME_TOL]
    ledger = energy_ledger(initial, numbers(cut / "freewheel.csv"), thermal, cmeta, config)
    return dict(
        angle_deg=angle,
        load_nm=load,
        substeps=sub,
        archived_prefix_checked=(archive is not None or manifest is not None) and sub == 1,
        prefix=prefix,
        powered=powered_tail(powered, initial),
        **ledger,
    )


def read_manifest(path):
    """Accept the immutable v49 reference assembled from the published run inputs."""
    raw = path.read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "bd16c7ad1007b39e60f99c6a78c661e92820d263b642690e647280a117ca22b0"
    ):
        raise ValueError("unexpected v49 prefix manifest digest")
    return json.loads(raw)


def study(root, archive=None, manifest=None):
    rows = [audit(root, angle, load, 1, archive, manifest) for angle, load in CASES]
    fine = audit(root, *CASES[1], 2, archive, manifest)
    refinement = {
        k: fine[k] - rows[1][k]
        for k in (
            "end_speed_rad_s",
            "post_impulse_mnms",
            "peak_bus_v",
            "peak_phase_a",
            "returned_j",
            "winding_heat_j",
        )
    }
    return dict(
        schema="oeal.gate-release-audit.v1",
        rows=rows + [fine],
        heavy_fine_minus_standard=refinement,
        powered_heavy_fine_minus_standard={
            k: v - rows[1]["powered"][k] for k, v in fine["powered"].items()
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "root", type=Path, help="parent containing every release-* and powered-* directory"
    )
    reference = p.add_mutually_exclusive_group()
    reference.add_argument(
        "--archive-manifest", type=Path, help="distributed immutable v49 prefix digest file"
    )
    reference.add_argument("--archive", type=Path, help="optional v49 native raw runs directory")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(
            study(
                args.root,
                args.archive,
                read_manifest(args.archive_manifest) if args.archive_manifest else None,
            ),
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
