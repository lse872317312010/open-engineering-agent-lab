"""Independently reconstruct the rotating-hold plant, closed-loop poles and release decisions."""

import argparse
import itertools
import math
from pathlib import Path

import numpy as np
from fixture import CONTRACT, check, key, read, sha, write
from scipy.linalg import expm
from scipy.optimize import brentq


def worst(values):
    return float(np.max(abs(values)))


def real_blocks(matrix):
    """Represent physical complex gains as real 2-by-2 blocks before frequency analysis."""
    return np.kron(matrix.real, np.eye(2)) + np.kron(matrix.imag, [[0, -1], [1, 0]])


def plant(cfg, hz, scale):
    # State [id, iq, vd, vq, 1]. A stationary hold rotates at -omega in dq.
    w = 2 * math.pi * hz
    l_h = cfg["nominal_inductance_h"] * scale
    a = -cfg["resistance_ohm"] / l_h
    flow = np.array(
        [
            [a, w, 1 / l_h, 0, 0],
            [-w, a, 0, 1 / l_h, -w * cfg["flux_wb"] / l_h],
            [0, 0, 0, w, 0],
            [0, 0, -w, 0, 0],
            [0, 0, 0, 0, 0],
        ]
    )
    step = expm(flow * cfg["period_s"] / 2)
    g, b, d = (complex(*step[:2, j]) for j in (0, 2, 4))
    return g, b, d


class Reference:
    """Full internal state, including the delayed terminal word. No producer imports."""

    def __init__(self, cfg, hz, scale, mode, tune):
        self.cfg, self.mode = cfg, mode
        self.g, self.b, self.d = plant(cfg, hz, scale)
        self.eq = -self.d / self.b
        self.ts = cfg["period_s"]
        self.limit = cfg["bus_v"] / math.sqrt(3)
        l_h, r = cfg["nominal_inductance_h"], cfg["resistance_ohm"]
        n = 3 if mode == "pi" else 4
        eye = np.eye(n, dtype=complex)
        i, mem, pending = eye[0], eye[1], eye[-1]
        if mode == "pi":
            kp, kit = tune * l_h, tune * r * self.ts
            self.next_mem, self.mem_ref = mem - kit * i, kit
            self.v1 = self.v2 = mem + (1j * 2 * math.pi * hz * l_h - kp - kit) * i
            self.r1 = self.r2 = kp + kit
            self.back_calculation = -math.expm1(-tune * self.ts)
        else:
            gn, bn, _ = plant(cfg, hz, 1)
            p1, p2 = l_h * bn, l_h * gn * bn
            a, b = 2 * p1.conjugate(), (p2 - p1).conjugate()
            c = (p1 + p2).conjugate()
            gain = self.ts * cfg["paper_gain"] * l_h / abs(p1 + p2) ** 2
            self.next_mem, self.mem_ref = mem - gain * (i + gn**2 * eye[2]), gain
            self.v1 = (a * self.next_mem + b * mem) / self.ts
            self.v2 = c * self.next_mem / self.ts
            self.r1, self.r2 = a * gain / self.ts, c * gain / self.ts
        current_row = self.g**2 * i + self.g * self.b * pending + self.b * self.v1
        rows = [current_row, self.next_mem]
        ref = [self.b * self.r1, self.mem_ref]
        if mode == "hu_dual":
            rows.append(-i)
            ref.append(1)
        self.A = real_blocks(np.array([*rows, self.v2]))
        self.B = real_blocks(np.array([*ref, self.r2])[:, None])

    def bandwidth(self):
        eye = np.eye(len(self.A))

        def level(f):
            z = np.exp(2j * math.pi * f * self.ts)
            return abs(np.linalg.solve(z * eye - self.A, self.B)[1, 1]) - 1 / math.sqrt(2)

        grid = np.geomspace(1.0, 0.499 / self.ts, 96)
        for lo, hi in zip(grid[:-1], grid[1:], strict=True):
            if level(lo) >= 0 > level(hi):
                return brentq(level, lo, hi)
        raise ValueError("first q-axis -3 dB crossing missing")

    def issued(self, x, target):
        u1 = self.eq + self.v1 @ x + self.r1 * target
        u2 = self.eq + self.v2 @ x + self.r2 * target
        memory = self.next_mem @ x + self.mem_ref * target
        if self.mode == "pi":
            word = clip(u1, self.limit)
            memory += self.back_calculation * (word - u1)
            return (u1, word), (u2, word), memory
        return (u1, u1), (u2, u2), memory

    def voltage_required(self, target):
        # Steady iq at controller samples. Two independent radial voltage disks add as disks.
        demand = abs((1 - self.g**2) * target - (1 + self.g) * self.d)
        one = demand / abs((1 + self.g) * self.b)
        two = demand / (abs(self.g * self.b) + abs(self.b))
        return float(one), float(two)


def clip(v, limit):
    return v * (limit / abs(v)) if abs(v) > limit else v


def poles(ref, stored, tol):
    jac = np.asarray(stored)
    check(jac.shape == ref.A.shape and np.isfinite(jac).all(), "state Jacobian shape/values")
    delta = worst(jac - ref.A)
    check(delta <= tol["jacobian_abs"], "tick ordering or internal-state Jacobian mismatch")
    ev = np.linalg.eigvals(ref.A)
    radius = float(max(abs(ev)))
    sampled = float(max(abs(np.linalg.eigvals(jac))))
    check(abs(radius - sampled) <= tol["spectral_radius_abs"], "spectral radius mismatch")
    margin = ref.cfg["pole_boundary_tolerance"]
    verdict = "stable" if radius < 1 - margin else "unstable" if radius > 1 + margin else "boundary"
    return {
        "radius": radius,
        "finite_difference_radius": sampled,
        "jacobian_max_abs": delta,
        "class": verdict,
        "eigenvalues": [[float(z.real), float(z.imag)] for z in ev],
    }


def check_trace(z, cfg, ref, hz, target):
    ts = cfg["period_s"]
    release = cfg["pre_ticks"] + cfg["pulse_ticks"]
    ticks = release + cfg["recovery_ticks"]
    half = np.arange(ticks * 2)
    cols = {
        "t_s",
        "tick",
        "word_tick",
        "word_slot",
        "iq_ref_a",
        "id_a",
        "iq_a",
        "end_id_a",
        "end_iq_a",
        "request_d_v",
        "request_q_v",
        "word_d_v",
        "word_q_v",
        "applied_d_v",
        "applied_q_v",
        "duty_a",
        "duty_b",
        "duty_c",
        "memory_d_v",
        "memory_q_v",
    }
    check(set(z) == cols, "missing or extra raw channel")
    check(
        all(a.shape == half.shape and np.isfinite(a).all() for a in z.values()), "invalid samples"
    )
    k = half // 2
    check(
        np.array_equal(z["tick"], k) and worst(z["t_s"] - half * (ts / 2)) < 1e-14,
        "wrong sample clock",
    )
    check(
        np.array_equal(z["word_tick"], k - (half % 2 == 0))
        and np.array_equal(z["word_slot"], 2 - half % 2),
        "incorrect command origin or slot",
    )
    iqref = target * ((k >= cfg["pre_ticks"]) & (k < release))
    check(np.array_equal(z["iq_ref_a"], iqref), "pulse or release mismatch")
    before = z["id_a"] + 1j * z["iq_a"]
    after = z["end_id_a"] + 1j * z["end_iq_a"]
    request = z["request_d_v"] + 1j * z["request_q_v"]
    word = z["word_d_v"] + 1j * z["word_q_v"]
    applied = z["applied_d_v"] + 1j * z["applied_q_v"]
    mem = z["memory_d_v"] + 1j * z["memory_q_v"]
    tol = cfg["checks"]
    check(abs(before[0]) < 1e-12 and worst(before[1:] - after[:-1]) < 1e-12, "state discontinuity")
    physical_residual = worst(after - (ref.g * before + ref.b * applied + ref.d))
    check(physical_residual <= tol["hold_current_a"], "independent rotating-hold current mismatch")

    x = np.zeros(len(ref.A) // 2, dtype=complex)
    pending = (ref.eq, ref.eq)
    max_command_error = 0.0
    for tick in range(ticks):
        j = tick * 2
        x[0] = before[j]
        u1, u2, next_mem = ref.issued(x, 1j * iqref[j])
        for index, pair in ((j, pending), (j + 1, u1)):
            max_command_error = max(
                max_command_error,
                abs(pair[0] - request[index]),
                abs(pair[1] - word[index]),
                abs(x[1] - mem[index]),
            )
        x[1], x[-1] = next_mem, u2[1] - ref.eq
        if ref.mode == "hu_dual":
            x[2] = 1j * iqref[j] - before[j]
        pending = u2
    check(
        max_command_error <= tol["command_v"],
        "controller memory, issued or requested word mismatch",
    )
    limited = abs(request) > ref.limit + 1e-10
    expected = np.array([clip(v, ref.limit) for v in word])
    check(worst(applied - expected) <= tol["command_v"], "bridge circular limit mismatch")
    alpha_beta = applied * np.exp(2j * np.pi * hz * z["t_s"])
    a, b = alpha_beta.real, alpha_beta.imag
    phases = np.stack((a, (-a + math.sqrt(3) * b) / 2, (-a - math.sqrt(3) * b) / 2))
    centered = phases - (phases.max(axis=0) + phases.min(axis=0)) / 2
    duty = np.stack([z["duty_" + phase] for phase in "abc"])
    check(worst(duty - (0.5 + centered / cfg["bus_v"])) <= tol["duty_abs"], "PWM duty mismatch")
    check(duty.min() >= -tol["duty_abs"] and duty.max() <= 1 + tol["duty_abs"], "duty out of range")

    at_ticks = np.r_[before[::2], after[-1]]
    recovery = abs(at_ticks[release:])
    last_bad = np.flatnonzero(recovery > cfg["recovery_band_a"])
    first = int(last_bad[-1]) + 1 if len(last_bad) else 0
    settled = float(first * ts) if first < len(recovery) else None
    deadline_tick = round(cfg["recovery_deadline_s"] / ts)
    check(
        math.isclose(deadline_tick * ts, cfg["recovery_deadline_s"], abs_tol=1e-15),
        "recovery deadline must lie on a sample",
    )
    passed = first <= deadline_tick and settled is not None
    one, two = ref.voltage_required(1j * target)
    return {
        "recovery_s": settled,
        "recovery_pass": passed,
        "tail_peak_from_deadline_a": float(max(recovery[deadline_tick:])),
        "release_current_a": float(recovery[0]),
        "final_current_a": float(recovery[-1]),
        "peak_current_a": float(max(abs(after))),
        "peak_d_a": float(max(abs(after.real))),
        "peak_request_v": float(max(abs(request))),
        "peak_applied_v": float(max(abs(applied))),
        "clipped_half_slots": int(sum(limited)),
        "post_release_clipped": int(sum(limited[2 * release :])),
        "required_one_word_v": one,
        "required_two_words_v": two,
        "steady_target_feasible": (one if ref.mode == "pi" else two) <= ref.limit,
        "max_hold_residual_a": physical_residual,
        "max_command_residual_v": float(max_command_error),
    }


def audit(root):
    cfg, manifest = read(CONTRACT), read(root / "manifest.json")
    check(
        manifest["contract_sha256"] == sha(CONTRACT)
        and (manifest["schema"], manifest["evidence_level"], manifest["hu_source_commit"])
        == (cfg["schema"], cfg["evidence_level"], cfg["hu_source_commit"]),
        "fixture provenance mismatch",
    )
    levels = list(
        itertools.product(cfg["electrical_hz"], cfg["inductance_scale"], cfg["controllers"])
    )
    stress = list(
        itertools.product(cfg["electrical_hz"], cfg["pole_stress_scales"], cfg["controllers"])
    )
    all_names = {
        "traces/" + key(*case, pulse) + ".npz" for case in levels for pulse in cfg["pulse_q_a"]
    }
    check(
        set(manifest["files"]) == all_names | {"tick-jacobians.json", "small-signal-reference.npz"},
        "wrong frozen artifact set",
    )
    check(
        {p.name for p in (root / "traces").iterdir()} == {Path(n).name for n in all_names},
        "wrong frozen trace directory",
    )
    for file, digest in manifest["files"].items():
        check(sha(root / file) == digest, "raw artifact hash differs: " + file)
    measured = read(root / "tick-jacobians.json")
    check(set(measured) == {key(*c) for c in levels + stress}, "wrong Jacobian case set")
    cases, spectra, bw = [], [], {}
    release = cfg["pre_ticks"] + cfg["pulse_ticks"]
    with np.load(root / "small-signal-reference.npz", allow_pickle=False) as anchors:
        check(set(anchors.files) == {key(*c) for c in levels}, "wrong upstream anchor set")
        for hz, scale, mode in levels + stress:
            name = key(hz, scale, mode)
            tuned = manifest["tuning"][str(hz)]
            ref = Reference(cfg, hz, scale, mode, tuned["pi_tune_rad_s"])
            spec = poles(ref, measured[name], cfg["checks"])
            spectra.append(dict(name=name, hz=hz, scale=scale, controller=mode, **spec))
            if scale == 1:
                bandwidth = ref.bandwidth()
                check(
                    abs(bandwidth / tuned["hu_q_bandwidth_hz"] - 1)
                    <= cfg["checks"]["bandwidth_relative"],
                    "nominal closed-loop q bandwidth mismatch",
                )
                bw.setdefault(str(hz), {})[mode] = bandwidth
            if scale in cfg["pole_stress_scales"]:
                continue
            for pulse in cfg["pulse_q_a"]:
                run = key(hz, scale, mode, pulse)
                file = "traces/" + run + ".npz"
                with np.load(root / file, allow_pickle=False) as f:
                    z = dict(f)
                metrics = check_trace(z, cfg, ref, hz, pulse)
                if pulse == 0.25:
                    anchor = anchors[name][: release + 1]
                    starts = slice(0, 2 * (release + 1), 2)
                    check(worst(anchor[:, 0] - z["t_s"][starts]) < 1e-14, "upstream sample clock")
                    difference = max(
                        worst(anchor[:, j] - z[n][starts]) for j, n in ((1, "id_a"), (2, "iq_a"))
                    )
                    check(
                        difference <= cfg["checks"]["previous_small_signal_a"],
                        "lost upstream small signal",
                    )
                    metrics["original_current_difference_a"] = difference
                cases.append(
                    dict(
                        name=run,
                        hz=hz,
                        scale=scale,
                        controller=mode,
                        pulse_a=pulse,
                        sha256=manifest["files"][file],
                        **metrics,
                    )
                )
    return {
        "schema": cfg["schema"],
        "evidence_level": cfg["evidence_level"],
        "contract": cfg,
        "manifest_sha256": sha(root / "manifest.json"),
        "bandwidth_hz": bw,
        "spectra": spectra,
        "cases": cases,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--report", type=Path, required=True)
    args = cli.parse_args()
    result = audit(args.directory)
    write(args.report, result)
    print(
        f"Verified {len(result['cases'])} pulse traces and {len(result['spectra'])} state matrices"
    )
