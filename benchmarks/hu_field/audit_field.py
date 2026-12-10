"""Reconstruct FE-map readings, Faraday balance, controller words and gates from raw records."""

import argparse
import gzip
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import RegularGridInterpolator, make_interp_spline

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hu_recovery"))
from fixture import CONTRACT, check, read, sha, write  # noqa: E402
from verify import Reference, clip, worst  # noqa: E402


class MapCheck:
    def __init__(self, path, cfg):
        raw = path.read_bytes()
        raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        check(hashlib.sha256(raw).hexdigest() == cfg["table_sha256"], "wrong public field map")
        original = json.loads(raw)
        self.zero = original["electrical_zero_rad"]
        data = np.array([r["values"] for r in original["points"]]).reshape(91, 3, 3, 6)
        data[[0, -1]] = (data[0] + data[-1]) / 2
        self.spline = make_interp_spline(np.arange(91), data, k=3, bc_type="periodic")
        self.axes = ((-0.6, 0.0, 0.6), (-1.5, 0.0, 1.5))

    def at(self, angle, currents):
        interpolator = RegularGridInterpolator(self.axes, self.spline(angle % 90))
        return interpolator(np.column_stack([currents.real, currents.imag]))


def controller(z, cfg, ref, target, applied):
    total = len(z["tick"]) // 2
    current = z["id_a"][::2] + 1j * z["iq_a"][::2]
    state = np.zeros(4, dtype=complex)
    memory = z["memory_d_v"] + 1j * z["memory_q_v"]
    request = z["request_d_v"] + 1j * z["request_q_v"]
    written = z["word_d_v"] + 1j * z["word_q_v"]
    pending = (0j, 0j)
    trigger, clipped = 0, False
    split = cfg["pre_ticks"] + cfg["pulse_ticks"]
    for k in range(total):
        command = 1j * target if cfg["pre_ticks"] <= k < split else 0j
        j = 2 * k
        check(np.all(z["iq_ref_a"][j : j + 2] == command.imag), "changed pulse")
        state[0] = current[k]
        u1, u2, mem = ref.issued(state, command)
        limited = max(abs(u1[0]), abs(u2[0])) > ref.limit + 1e-10
        if k < split:
            clipped |= bool(command) and limited
        elif ref.mode == "hu_return_edge" and not trigger:
            trigger = 1 if clipped else 2 * int(limited)
        horizon = 0
        if trigger:
            a, b, horizon, *_ = ref.nominal_return.allocate(state[0], clip(pending[1], ref.limit))
            u1, u2, mem = (a, a), (b, b), 0j
        if ref.mode == "hu_return_edge":
            for key, value in (
                ("trigger_reason", trigger),
                ("return_active", bool(trigger)),
                ("horizon_ticks", horizon),
            ):
                check(np.all(z[key][j : j + 2] == value), "release mode or horizon mismatch")
        for row, (req, word) in enumerate((pending, u1), start=j):
            check(
                max(
                    abs(req - request[row]),
                    abs(word - written[row]),
                    abs(memory[row] - state[1]),
                    abs(clip(word, ref.limit) - applied[row]),
                )
                < 2e-7,
                "voltage word or memory differs",
            )
        state[1], state[2], state[-1] = mem, 0j if trigger else command - state[0], u2[1]
        pending = u2
    return trigger


def check_trace(z, cfg, angle, target, n, ref, table):
    steps = 2 * (cfg["pre_ticks"] + cfg["pulse_ticks"] + cfg["recovery_ticks"])
    ts = cfg["period_s"]
    tick = np.arange(steps) // 2
    check(all(np.isfinite(x).all() for x in z.values()), "nonfinite waveform")
    check(
        np.array_equal(z["tick"], tick)
        and np.array_equal(z["word_tick"], tick - (np.arange(steps) % 2 == 0))
        and np.array_equal(z["word_slot"], 2 - np.arange(steps) % 2),
        "command timing",
    )
    check(worst(z["t_s"] - np.arange(steps) * ts / 2) < 1e-14, "hold timing")
    dt = ts / (2 * n)
    check(worst(z["field_t_s"] - np.arange(steps * n + 1) * dt) < 1e-14, "field substep timing")
    i = z["field_id_a"] + 1j * z["field_iq_a"]
    flux = z["flux_d_wb"] + 1j * z["flux_q_wb"]
    check(
        abs(i[0]) < 1e-12
        and worst(i.real) <= cfg["domain_id_a"]
        and worst(i.imag) <= cfg["domain_iq_a"],
        "out of characterized domain",
    )
    check(
        worst(i[::n][:-1] - (z["id_a"] + 1j * z["iq_a"])) < 1e-12
        and worst(i[::n][1:] - (z["end_id_a"] + 1j * z["end_iq_a"])) < 1e-12,
        "FE feedback clock",
    )
    duty = np.stack([z["duty_" + s] for s in "abc"])
    check(
        duty.min() >= -1e-12
        and duty.max() <= 1 + 1e-12
        and worst(duty.min(0) + duty.max(0) - 1) < 1e-12,
        "invalid SVPWM duty",
    )
    frame = table.zero + math.radians(angle) * cfg["pole_pairs"]
    volts = (
        (2 / 3)
        * cfg["bus_v"]
        * np.exp(-1j * frame)
        * (duty[0] + np.exp(2j * np.pi / 3) * duty[1] + np.exp(-2j * np.pi / 3) * duty[2])
    )
    applied = z["applied_d_v"] + 1j * z["applied_q_v"]
    check(worst(volts - applied) < 5e-12, "duty voltage mismatch")
    balance = worst(
        np.diff(flux) - dt * (np.repeat(volts, n) - cfg["resistance_ohm"] * (i[1:] + i[:-1]) / 2)
    )
    check(balance <= cfg["field_faraday_tolerance_wb"], "FE Faraday residual")
    mapped = table.at(angle, i)
    check(
        worst(flux - (mapped[:, 0] + 1j * mapped[:, 1])) <= cfg["map_flux_tolerance_wb"]
        and worst(z["torque_nm"] - mapped[:, 3]) <= cfg["map_torque_tolerance_nm"]
        and worst(z["gap_radial_t"] - mapped[:, 4]) < 2e-9
        and worst(z["gap_tangent_t"] - mapped[:, 5]) < 2e-9,
        "independent field query differs",
    )
    reason = controller(z, cfg, ref, target, applied)
    release = cfg["pre_ticks"] + cfg["pulse_ticks"]
    control = i[:: 2 * n]
    tail = float(
        np.mean(control[release - math.ceil(cfg["pulse_ticks"] / 4) + 1 : release + 1].imag)
    )
    last = np.flatnonzero(abs(control[release:]) > cfg["recovery_band_a"])
    first = int(last[-1] + 1) if len(last) else 0
    recovery = first * ts if first < len(control) - release else None
    delivered = bool(abs(tail / target - 1) <= cfg["pulse_tail_relative"])
    passed = recovery is not None and recovery <= cfg["recovery_deadline_s"]
    return dict(
        tail_q_a=tail,
        recovery_s=recovery,
        pulse_pass=delivered,
        recovery_pass=passed,
        joint_pass=delivered and passed,
        trigger_reason=reason,
        peak_a=worst(i),
        peak_torque_nm=worst(z["torque_nm"]),
        initial_torque_nm=float(z["torque_nm"][0]),
        faraday_residual_wb=balance,
        map_flux_difference_wb=worst(flux - (mapped[:, 0] + 1j * mapped[:, 1])),
    )


def audit(directory, table_path):
    contract = HERE / "contract.json"
    cfg = {**read(CONTRACT), **read(contract)}
    table = MapCheck(table_path, cfg)
    manifest = read(directory / "manifest.json")
    check(
        manifest["contract_sha256"] == sha(contract) and manifest["p9_commit"] == cfg["p9_commit"],
        "public fixture provenance differs",
    )
    rate = manifest["matched_pi_rate_rad_s"]
    refs = {m: Reference(cfg, 0, 1, m, rate) for m in cfg["controllers"]}
    records, wave = {}, {}
    for a, t, m, n in itertools.product(
        cfg["angles_deg"], cfg["pulse_q_a"], cfg["controllers"], cfg["half_step_refinements"]
    ):
        name = f"deg{a:g}_{m}_{t:+.2f}A_n{n}.npz"
        check(sha(directory / name) == manifest["files"][name], "field waveform digest differs")
        with np.load(directory / name, allow_pickle=False) as raw:
            z = dict(raw)
        result = check_trace(z, cfg, a, t, n, refs[m], table)
        records[name] = dict(
            trace=name,
            sha256=manifest["files"][name],
            angle_deg=a,
            target_a=t,
            controller=m,
            refinement=n,
            **result,
        )
        wave[a, t, m, n] = z
    check(
        set(records) == set(manifest["files"]) == {p.name for p in directory.glob("*.npz")},
        "unexpected field case set",
    )
    prefix = 2 * (cfg["pre_ticks"] + cfg["pulse_ticks"])
    comparisons = []
    for a, t, m in itertools.product(cfg["angles_deg"], cfg["pulse_q_a"], cfg["controllers"]):
        one, two = wave[a, t, m, 1], wave[a, t, m, 2]
        j1, j2 = (records[f"deg{a:g}_{m}_{t:+.2f}A_n{n}.npz"]["joint_pass"] for n in (1, 2))
        drift = worst(
            one["field_id_a"]
            + 1j * one["field_iq_a"]
            - (two["field_id_a"] + 1j * two["field_iq_a"])[::2]
        )
        comparisons.append(
            dict(
                angle_deg=a,
                target_a=t,
                controller=m,
                current_difference_a=drift,
                torque_difference_nm=worst(one["torque_nm"] - two["torque_nm"][::2]),
                joint_verdict_agrees=j1 == j2,
            )
        )
        if m == "hu_return_edge":
            for n in (1, 2):
                for col, values in wave[a, t, "hu_tracking", n].items():
                    length = prefix * n + 1 if len(values) > len(one["tick"]) else prefix
                    check(
                        np.array_equal(values[:length], wave[a, t, m, n][col][:length]),
                        "pulse prefix changed",
                    )
    return dict(
        schema=cfg["schema"],
        level=cfg["evidence_level"],
        manifest_sha256=sha(directory / "manifest.json"),
        cases=list(records.values()),
        refinements=comparisons,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    write(args.report, audit(args.results, args.table))
