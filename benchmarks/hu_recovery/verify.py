"""Independently reconstruct the rotating-hold plant, closed-loop poles and release decisions."""

import argparse
import itertools
import math
from pathlib import Path

import numpy as np
from fixture import (
    CONTRACT,
    EDGE,
    PROTOCOLS,
    RETURN,
    TRACKING,
    check,
    groups,
    key,
    read,
    sha,
    write,
)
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


class Reachability:
    """Independent real rotating-disk model, including the fixed first half-slot."""

    def __init__(self, cfg, hz, scale, bias):
        g, b, _ = plant(cfg, hz, scale)
        self.G, self.B = (real_blocks(np.array([[v]])) for v in (g, b))
        self.bias = np.array([bias.real, bias.imag])
        self.limit = cfg["bus_v"] / math.sqrt(3)
        self.cap = cfg["max_horizon_ticks"]
        gs = [np.eye(2)]
        for _ in range(2 * self.cap):
            gs.append(self.G @ gs[-1])
        self.maps = np.array([power @ self.B for power in gs[:-1]])
        self.norm = np.linalg.norm(self.maps, ord=2, axis=(1, 2))
        self.radii = self.limit * np.cumsum(self.norm)[::2]
        self.frees = np.array(gs[1::2])
        self.bias_at = -np.cumsum(self.maps @ self.bias, axis=0)[::2]

    def allocate(self, current, pending, band=0.0):
        i = np.array([current.real, current.imag])
        fixed = np.array([pending.real, pending.imag])
        first = self.G @ i + self.B @ (fixed - self.bias)
        centers = self.frees @ first + self.bias_at
        distance = np.linalg.norm(centers, axis=1)
        inside = np.flatnonzero(distance <= self.radii)
        near = np.flatnonzero(distance <= self.radii + band)
        k = int(inside[0]) if len(inside) else self.cap - 1
        # A voltage vector of equal length at every free hold, rotated back to its start axes.
        vector = -centers[k] * (self.limit / max(distance[k], self.radii[k]))
        n = 2 * k + 1
        first_word = self.maps[n - 1].T @ vector / self.norm[n - 1]
        next_word = self.bias if n == 1 else self.maps[n - 2].T @ vector / self.norm[n - 2]
        return (
            complex(*first_word),
            complex(*next_word),
            k + 1,
            int(near[0]) + 1 if len(near) else None,
            bool(len(inside)),
            first,
            vector,
        )

    def witness(self, current, pending, band):
        _, _, ticks, entry, exact, at, vector = self.allocate(current, pending, band)
        peak = abs(pending)
        for j in reversed(range(2 * ticks - 1)):
            cmd = self.maps[j].T @ vector / self.norm[j]
            peak = max(peak, float(np.linalg.norm(cmd)))
            at = self.G @ at + self.B @ (cmd - self.bias)
        residual = float(np.linalg.norm(at))
        check(peak <= self.limit + 2e-8, "reference steering exceeds bus")
        if exact:
            check(residual <= 2e-8, "reachable exact-zero witness failed")
            check(np.linalg.norm(self.G @ at) <= 2e-8, "equilibrium hold after witness failed")
        return {
            "physical_first_band_entry_ticks": 0 if abs(current) <= band else entry,
            "physical_zero_witness_ticks": ticks if exact else None,
            "physical_witness_end_a": residual,
            "physical_witness_peak_v": peak,
        }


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
        self.back_calculation = -math.expm1(-tune * self.ts)
        if mode == "pi":
            kp, kit = tune * l_h, tune * r * self.ts
            self.next_mem, self.mem_ref = mem - kit * i, kit
            self.v1 = self.v2 = mem + (1j * 2 * math.pi * hz * l_h - kp - kit) * i
            self.r1 = self.r2 = kp + kit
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
            if mode in ("hu_tracking", "hu_return", "hu_return_edge"):
                self.word_map = real_blocks(np.array([[a / self.ts], [c / self.ts]]))
        current_row = self.g**2 * i + self.g * self.b * pending + self.b * self.v1
        rows = [current_row, self.next_mem]
        ref = [self.b * self.r1, self.mem_ref]
        if mode != "pi":
            rows.append(-i)
            ref.append(1)
        self.A = real_blocks(np.array([*rows, self.v2]))
        self.B = real_blocks(np.array([*ref, self.r2])[:, None])

        self.local_A = self.A
        if mode in ("hu_return", "hu_return_edge"):
            # In the latched return mode near equilibrium the one-tick steering solution applies.
            gn, bn, _ = plant(cfg, hz, 1)
            self.local_A = real_blocks(
                np.array(
                    [[self.g**2 - self.b * gn**2 / bn, self.g * self.b - self.b * gn], [0, 0]],
                    dtype=complex,
                )
            )
            self.nominal_return = Reachability(cfg, hz, 1, self.eq)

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
        if self.mode in ("hu_tracking", "hu_return", "hu_return_edge"):
            residues = np.array([clip(u1, self.limit) - u1, clip(u2, self.limit) - u2])
            # Independent four-real-equation solve of the two-component memory correction.
            correction = np.linalg.lstsq(self.word_map, residues.view(float), rcond=None)[0]
            memory += self.back_calculation * complex(*correction)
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
    check(jac.shape == ref.local_A.shape and np.isfinite(jac).all(), "state Jacobian shape/values")
    delta = worst(jac - ref.local_A)
    check(delta <= tol["jacobian_abs"], "tick ordering or internal-state Jacobian mismatch")
    ev = np.linalg.eigvals(ref.local_A)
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


def check_trace(z, cfg, ref, hz, target, tracking):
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
    if ref.mode in ("hu_return", "hu_return_edge"):
        cols.update(("return_active", "horizon_ticks"))
    if ref.mode == "hu_return_edge":
        cols.add("trigger_reason")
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
    clipped_pulse = False
    trigger = 0
    for tick in range(ticks):
        j = tick * 2
        x[0] = before[j]
        u1, u2, next_mem = ref.issued(x, 1j * iqref[j])
        exceeded = any(abs(raw) > ref.limit + 1e-10 for raw in (u1[0], u2[0]))
        if tick < release:
            clipped_pulse |= bool(iqref[j]) and exceeded
        elif ref.mode in ("hu_return", "hu_return_edge") and trigger == 0:
            trigger = 1 if clipped_pulse else int(ref.mode == "hu_return_edge" and exceeded) * 2
        active = bool(trigger)
        horizon = 0
        if active:
            a, b, horizon, *_ = ref.nominal_return.allocate(x[0], clip(pending[1], ref.limit))
            u1, u2, next_mem = (a, a), (b, b), 0j
        if ref.mode == "hu_return_edge":
            check(np.all(z["trigger_reason"][j : j + 2] == trigger), "release trigger mismatch")
        if ref.mode in ("hu_return", "hu_return_edge"):
            check(
                np.all(z["return_active"][j : j + 2] == int(active))
                and np.all(z["horizon_ticks"][j : j + 2] == horizon),
                "return mode or horizon mismatch",
            )
        for index, pair in ((j, pending), (j + 1, u1)):
            max_command_error = max(
                max_command_error,
                abs(pair[0] - request[index]),
                abs(pair[1] - word[index]),
                abs(x[1] - mem[index]),
            )
        x[1], x[-1] = next_mem, u2[1] - ref.eq
        if ref.mode != "pi":
            x[2] = 0j if active else 1j * iqref[j] - before[j]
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
    tail_ticks = math.ceil(cfg["pulse_ticks"] * tracking["tail_fraction_of_pulse"])
    mean_q = float(at_ticks[release - tail_ticks + 1 : release + 1].imag.mean())
    pulse_pass = abs(mean_q / target - 1) <= tracking["signed_tail_relative_tolerance"]
    witness = {}
    if ref.mode in ("hu_return", "hu_return_edge"):
        oracle = Reachability(cfg, hz, cfg["actual_scale"], ref.eq)
        witness = oracle.witness(before[2 * release], applied[2 * release], cfg["recovery_band_a"])
        witness["return_active_ticks"] = int(np.count_nonzero(z["return_active"][::2]))
    if ref.mode == "hu_return_edge":
        witness["trigger_reason"] = trigger
    return {
        **witness,
        "recovery_s": settled,
        "recovery_pass": passed,
        "pulse_tail_q_a": mean_q,
        "pulse_delivery_pass": pulse_pass,
        "joint_pass": pulse_pass and passed,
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


def check_files(root, manifest, filenames):
    check(set(manifest["files"]) == filenames, "wrong frozen artifact set")
    expected = {Path(n).name for n in filenames if n.startswith("traces/")}
    check({p.name for p in (root / "traces").iterdir()} == expected, "wrong frozen trace directory")
    for file, digest in manifest["files"].items():
        check(sha(root / file) == digest, "raw artifact hash differs: " + file)


def load_trace(path):
    with np.load(path, allow_pickle=False) as f:
        return dict(f)


def check_anchor(z, upstream, release, tol):
    anchor = upstream[: release + 1]
    starts = slice(0, 2 * (release + 1), 2)
    check(upstream.shape == (160, 4) and np.isfinite(upstream).all(), "upstream anchor shape")
    check(worst(anchor[:, 0] - z["t_s"][starts]) < 1e-14, "upstream sample clock")
    check(np.array_equal(anchor[:-1, 3], z["iq_ref_a"][: 2 * release : 2]), "upstream reference")
    difference = max(worst(anchor[:, j] - z[n][starts]) for j, n in ((1, "id_a"), (2, "iq_a")))
    check(difference <= tol, "lost upstream small signal")
    return difference


def audit_matrix(root, cfg0, tracking, stage):
    protocol = PROTOCOLS[stage]
    manifest = read(root / "manifest.json")
    check(
        manifest["contract_sha256"] == sha(protocol)
        and (manifest["schema"], manifest["evidence_level"], manifest["hu_source_commit"])
        == (read(protocol)["schema"], cfg0["evidence_level"], cfg0["hu_source_commit"]),
        "fixture provenance mismatch",
    )
    levels = [
        (scope, cfg, hz, scale, mode)
        for scope, cfg in groups(cfg0, stage)
        for hz, scale, mode in itertools.product(
            cfg["electrical_hz"],
            cfg["inductance_scale"] + cfg["pole_stress_scales"],
            cfg["controllers"],
        )
    ]
    names = {
        "traces/" + key(hz, scale, mode, pulse) + ".npz"
        for _, cfg, hz, scale, mode in levels
        if scale in cfg["inductance_scale"]
        for pulse in cfg["pulse_q_a"]
    }
    names.add("tick-jacobians.json")
    if stage == "baseline":
        names.add("small-signal-reference.npz")
    check_files(root, manifest, names)
    measured = read(root / "tick-jacobians.json")
    check(set(measured) == {key(h, s, m) for _, _, h, s, m in levels}, "wrong Jacobian case set")
    anchors = {} if stage != "baseline" else load_trace(root / "small-signal-reference.npz")
    if stage == "baseline":
        check(
            set(anchors)
            == {key(h, s, m) for _, cfg, h, s, m in levels if s in cfg["inductance_scale"]},
            "wrong upstream anchor set",
        )
    cases, spectra, bw = [], [], {}
    for scope, cfg, hz, scale, mode in levels:
        name = key(hz, scale, mode)
        tuned = manifest["tuning"][str(hz)]
        tune = tuned["pi_tune_rad_s"]
        check(math.isfinite(tune) and tune > 0, "invalid nominal PI tuning")
        ref = Reference(cfg, hz, scale, mode, tune)
        spec = poles(ref, measured[name], cfg["checks"])
        spectra.append(dict(name=name, hz=hz, scale=scale, controller=mode, scope=scope, **spec))
        if str(hz) not in bw:
            values = {m: Reference(cfg, hz, 1.0, m, tune).bandwidth() for m in ("pi", "hu_dual")}
            for value in values.values():
                check(
                    abs(value / tuned["hu_q_bandwidth_hz"] - 1)
                    <= cfg["checks"]["bandwidth_relative"],
                    "nominal closed-loop q bandwidth mismatch",
                )
            bw[str(hz)] = values
        if scale in cfg["pole_stress_scales"]:
            continue
        for pulse in cfg["pulse_q_a"]:
            run = key(hz, scale, mode, pulse)
            file = "traces/" + run + ".npz"
            z = load_trace(root / file)
            metrics = check_trace(z, {**cfg, "actual_scale": scale}, ref, hz, pulse, tracking)
            if stage == "baseline" and pulse == 0.25:
                metrics["original_current_difference_a"] = check_anchor(
                    z,
                    anchors[name],
                    cfg["pre_ticks"] + cfg["pulse_ticks"],
                    cfg["checks"]["previous_small_signal_a"],
                )
            cases.append(
                dict(
                    name=run,
                    hz=hz,
                    scale=scale,
                    controller=mode,
                    pulse_a=pulse,
                    scope=scope,
                    trace=(stage + "/" if stage != "baseline" else "") + file,
                    pulse_ticks=cfg["pulse_ticks"],
                    sha256=manifest["files"][file],
                    **metrics,
                )
            )
    return cases, spectra, bw


def audit(root):
    cfg, tracking = read(CONTRACT), read(TRACKING)
    cases, spectra, bw = [], [], {}
    for stage in PROTOCOLS:
        new, roots, f = audit_matrix(
            root if stage == "baseline" else root / stage, cfg, tracking, stage
        )
        cases.extend(new)
        spectra.extend(roots)
        bw.update(f)
    control_return = read(RETURN)
    records = {c["name"]: c for c in cases}
    for candidate in cases:
        if candidate["controller"] in ("hu_return", "hu_return_edge"):
            parent_mode = (
                "hu_return" if candidate["controller"] == "hu_return_edge" else "hu_tracking"
            )
            parent = records.get(
                key(candidate["hz"], candidate["scale"], parent_mode, candidate["pulse_a"])
            )
            if parent is None:
                check(
                    candidate["scope"] == "holdout1050" and parent_mode == "hu_tracking",
                    "missing paired release case",
                )
                continue
            original, replay = (load_trace(root / r["trace"]) for r in (parent, candidate))
            split = 2 * (cfg["pre_ticks"] + candidate["pulse_ticks"])
            diff = max(worst(original[n][:split] - replay[n][:split]) for n in original)
            check(
                diff <= control_return["prefix_tolerance"],
                "return controller changed pulse history",
            )
            candidate["pulse_prefix_difference"] = diff
            if not parent["clipped_half_slots"]:
                check(
                    not candidate["return_active_ticks"]
                    and worst(original["end_iq_a"] - replay["end_iq_a"])
                    <= control_return["prefix_tolerance"],
                    "unlimited pulse entered bounded return",
                )
        if candidate["controller"] != tracking["candidate"]:
            continue
        parent = records.get(
            key(candidate["hz"], candidate["scale"], "hu_dual", candidate["pulse_a"])
        )
        if parent is None:
            continue
        if parent["clipped_half_slots"] == 0:
            baseline, comp = (load_trace(root / r["trace"]) for r in (parent, candidate))
            diff = max(
                worst(baseline[n] - comp[n]) for n in ("id_a", "iq_a", "end_id_a", "end_iq_a")
            )
            check(
                diff <= tracking["unlimited_wave_match_a"] and not candidate["clipped_half_slots"],
                "tracking changed unlimited control waveform",
            )
            candidate["unlimited_wave_difference_a"] = diff
    return {
        "schema": cfg["schema"],
        "evidence_level": cfg["evidence_level"],
        "contract": cfg,
        "tracking_contract": tracking,
        "manifest_sha256": sha(root / "manifest.json"),
        "tracking_manifest_sha256": sha(root / "tracking/manifest.json"),
        "edge_contract": read(EDGE),
        "edge_manifest_sha256": sha(root / "edge/manifest.json"),
        "return_contract": control_return,
        "return_manifest_sha256": sha(root / "return/manifest.json"),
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
