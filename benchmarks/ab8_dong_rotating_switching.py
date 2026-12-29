"""Dong rotating-machine conditional LCDV-MPCC/switching gate (DOI 10.3390/en17010147).

Bus, 50/100 us sample times and dwell grid are synthetic assumptions. Flux is
inferred under two rated-current conventions, not an author-reported parameter.
The two-sided dwell clamp and same-neighborhood exhaustive L1 selection are
engineering alternatives, not claimed corrections of the paper. The sampled THD
uses an eight-cycle rectangular window; actual author PWM/FFT timing is unknown.
DP minimizes leg toggles offline over the fixed word sequence, not online control.
No raw author data, external fetch, hardware effects or import output.
"""

import argparse
import cmath
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.transforms import clarke

REPO = Path(__file__).resolve().parents[1]
PINNED_SOURCES = {
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    "src/oeal/transforms.py": ("2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0"),
}


def verify_sources():
    """Validate the native helper files used in the original witness."""
    for relative, expected in PINNED_SOURCES.items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Pinned Dong benchmark source mismatch: {relative}: {actual}")


R, L, P, BUS = 0.15, 0.001625, 4, 300
BITS = {
    0: (0, 0, 0),
    1: (1, 0, 0),
    2: (1, 1, 0),
    3: (0, 1, 0),
    4: (0, 1, 1),
    5: (0, 0, 1),
    6: (1, 0, 1),
    7: (1, 1, 1),
}
V = np.array([BUS * complex(*clarke(*BITS[j])[:2]) for j in range(8)])
FULL = tuple(range(1, 7))


def nb(j):
    return ((j - 2) % 6 + 1, j, j % 6 + 1)


def l1(x):
    return abs(x.real) + abs(x.imag)


def hd(a, b):
    return sum(x != y for x, y in zip(BITS[a], BITS[b], strict=True))


def switches(words):
    # one gate-leg state change count per leg; fixed voltage history, optimize redundant zero.
    prev = 0
    fixed = 0
    dyn = {0: 0}
    greedy = 0
    gprev = 0
    for u, n in words:
        if not n:
            continue
        fixed += hd(prev, u)
        prev = u
        opts = (0, 7) if u == 0 else (u,)
        g = min(opts, key=lambda x, gprev=gprev: (hd(gprev, x), x))
        greedy += hd(gprev, g)
        gprev = g
        dyn = {x: min(cost + hd(last, x) for last, cost in dyn.items()) for x in opts}
    return fixed, greedy, min(dyn.values())


def exact(i, v, t, dt, w, psi):
    a = cmath.exp(complex(-R / L, -w) * dt)
    b = -math.expm1(-R / L * dt) / R * cmath.exp(-1j * w * (t + dt))
    d = -1j * w * psi * (1 - a) / (R + 1j * w * L)
    return a * i + b * v + d


def native(i, v, t, dt, w, motor):
    if dt == 0:
        return i
    cs = Case(R, L, w / math.tau, dt, 1, 0)
    return complex(*advance_electrical(cs, motor, np.array([i.real, i.imag]), t, v.real, v.imag, 8))


def simulate(T, psi, policy, minpulse):
    # Source Fig6 conditions reported 1600rpm/10Nm; inferred flux alternatives, fixed speed.
    w = 1600 * math.tau / 60 * P
    ref = 1j * 10 / (1.5 * P * psi)
    motor = MotorParameters(R, L, L, psi, P, 0.01)
    ticks = round(T / 1e-6)
    # 8 electrical cycles = 75ms, coherent at 50/100us ticks; warmup another 8 cycles.
    n = int(round(0.075 / T))
    i = ref
    z = i
    old = 0
    rows = []
    words = []
    grid = np.array(
        [j for j in range(ticks + 1) if j in [0, ticks] or minpulse <= j <= ticks - minpulse]
    )
    assert len(grid) >= 2
    for k in range(2 * n):
        t = k * T
        theta = w * t
        st = PMSMState(i.real, i.imag, w / P, theta / P)
        vdq = V * cmath.exp(-1j * theta)
        slopes = []
        for u in vdq[:7]:
            d = state_derivative(st, PMSMInput(u.real, u.imag), motor)
            slopes.append(complex(d.id_a, d.iq_a))
        slopes = np.array(slopes)
        # Independent algebra source Eq3-4 corrected dimensional derivative.
        check = (vdq[:7] - (R + 1j * w * L) * i - 1j * w * psi) / L
        if max(abs(check - slopes)) > 1e-8:
            raise ValueError("slope discrepancy")
        local = nb(old) if old else FULL
        first = min(local, key=lambda j: (l1(i + T * slopes[j] - ref), j))
        full = min(FULL, key=lambda j: (l1(i + T * slopes[j] - ref), j))
        missing = l1(i + T * slopes[first] - ref) - l1(i + T * slopes[full] - ref)
        if not old:
            first = full
            second = 0
            ns = ticks
            raw = ticks
            cost = l1(i + T * slopes[first] - ref)
            gridbest = cost
        else:
            others = tuple(
                j for j in (local if policy.startswith("old") else nb(first)) if j != first
            )
            seconds = (0, *others)
            choices = []
            grids = []
            # Source q-deadbeat dwell then Eq5 L1; clamp both bounds and nearest valid timer.
            for j in seconds:
                diff = slopes[first] - slopes[j]
                intercept = i + T * slopes[j] - ref
                qraw = (-intercept.imag / diff.imag) / 1e-6 if abs(diff.imag) > 1e-8 else 0.0
                cand = int(grid[np.argmin(abs(grid - np.clip(qraw, 0, ticks)))])
                err = intercept + diff * cand * 1e-6
                choices.append((l1(err), j, cand, qraw))
                ee = intercept + diff * grid * 1e-6
                cc = np.abs(ee.real) + np.abs(ee.imag)
                arg = int(np.argmin(cc))
                grids.append((float(cc[arg]), j, int(grid[arg]), qraw))
            best = min(grids)
            gridbest = best[0]
            # Independent exhaustive L1 timer minimization for same first/seconds.
            if policy.endswith("l1"):
                cost, second, ns, raw = best
            else:
                cost, second, ns, raw = min(choices)
        a, b = V[first], V[second]
        dt = ns * 1e-6
        mid = native(i, a, t, dt, w, motor)
        nxt = native(mid, b, t + dt, T - dt, w, motor)
        xm = exact(z, a, t, dt, w, psi)
        z = exact(xm, b, t + dt, T - dt, w, psi)
        # independent local and global electrical exact map
        local_err = abs(nxt - exact(exact(i, a, t, dt, w, psi), b, t + dt, T - dt, w, psi))
        if local_err > 1e-6 or not math.isfinite(abs(nxt)):
            raise ValueError("native mismatch")
        ia = (i * cmath.exp(1j * theta)).real
        rows.append(
            [
                k,
                t,
                i.real,
                i.imag,
                ia,
                old,
                first,
                second,
                ns,
                raw,
                cost,
                gridbest,
                max(0, cost - gridbest),
                full,
                missing,
                mid.real,
                mid.imag,
                nxt.real,
                nxt.imag,
                local_err,
                abs(nxt - z),
            ]
        )
        if k >= n:
            words.extend([(first, ns), (second, ticks - ns)])
        old = first  # source stored selected first even zero dwell; explicit alternative not tested
        i = nxt
    a = np.array(rows[n:])
    wave = a[:, 4]
    spectrum = abs(np.fft.rfft(wave)) / len(wave) * 2
    fund = 8
    harm = [spectrum[j * fund] for j in range(2, min(40, (len(spectrum) - 1) // fund) + 1)]
    thd = 100 * math.sqrt(sum(x * x for x in harm)) / spectrum[fund]
    fixed, g, dp = switches(words)
    q = a[:, 3]
    direct = a[:, 2]
    return dict(
        T_us=ticks,
        psi=psi,
        ref_q=ref.imag,
        policy=policy,
        minpulse_us=minpulse,
        n=len(rows),
        thd_2_to_40_pct=thd,
        sampled_nonfund_pct=100
        * math.sqrt(sum(spectrum[1:] ** 2) - spectrum[fund] ** 2)
        / spectrum[fund],
        fundamental_a=float(spectrum[fund]),
        q_ripple_pp=float(q.max() - q.min()),
        d_ripple_pp=float(direct.max() - direct.min()),
        dq_rms=float(np.sqrt(np.mean(direct**2 + (q - ref.imag) ** 2))),
        peak_i=float(max(np.hypot(a[:, 17], a[:, 18]))),
        physical_peak_a=float(
            max(np.max(np.hypot(a[:, 15], a[:, 16])), np.max(np.hypot(a[:, 17], a[:, 18])))
        ),
        max_native_error_a=max(r[19] for r in rows),
        global_exact_error_a=max(r[20] for r in rows),
        first_prune_loss=int(sum(a[:, 14] > 1e-10)),
        dwell_cost_loss=int(sum(a[:, 12] > 1e-10)),
        max_dwell_loss_a=float(max(a[:, 12])),
        zero_first_dwell=int(sum(a[:, 8] == 0)),
        negative_q_dwell=int(sum(a[:, 9] < 0)),
        fixed_000_transitions=fixed,
        greedy_zero_transitions=g,
        min_zero_transitions=dp,
    ), rows


def run_benchmark(output_dir: Path) -> None:
    """Replay all simulations and independent prefix audit in a new directory."""
    verify_sources()
    output_dir.mkdir(parents=True, exist_ok=False)
    results = []
    for T, psi, policy, mp in itertools.product(
        [50e-6, 100e-6],
        [10 / (6 * 18), 10 / (6 * 18 * math.sqrt(2))],
        ["old_q", "new_q", "old_l1", "new_l1"],
        [0, 5],
    ):
        n = len(results)
        r, rows = simulate(T, psi, policy, mp)
        results.append(r)
        with (output_dir / f"trace-{n:02}.csv").open("w", encoding="utf-8", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(
                (
                    "k time_s id_a iq_a ia_a old first second dwell_us raw_q_dwell_us "
                    "euler_cost_a best_grid_cost_a cost_loss_a full_first primary_loss_a "
                    "mid_d_a mid_q_a next_d_a next_q_a local_error_a global_error_a"
                ).split()
            )
            wr.writerows(rows)
    (output_dir / "result.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(
        len(results),
        sum(r["n"] for r in results),
        max(r["max_native_error_a"] for r in results),
        max(r["global_exact_error_a"] for r in results),
    )
    audit_switch_prefixes(output_dir)


def audit_switch_prefixes(output_dir: Path) -> None:
    """Brute-force independently verify DP on the reported finite prefixes."""
    audit = []
    for p in sorted(output_dir.glob("trace-*.csv")):
        with p.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        tail = rows[len(rows) // 2 :]
        words = []
        ticks = round(float(rows[1]["time_s"]) * 1e6)
        for r in tail:
            a, b, n = int(r["first"]), int(r["second"]), int(r["dwell_us"])
            for u, d in [(a, n), (b, ticks - n)]:
                if d:
                    words.append((u, d))
            if sum(u == 0 for u, d in words) >= 8:
                break
        options = [(0, 7) if u == 0 else (u,) for u, d in words]
        brute = min(
            sum(hd(a, b) for a, b in zip((0, *seq), seq, strict=False))
            for seq in itertools.product(*options)
        )
        fixed, greedy, dp = switches(words)
        if (
            brute != dp or not dp <= greedy <= fixed
        ):  # greedy can exceed fixed globally; only verify independent bound
            if brute != dp or not dp <= min(greedy, fixed):
                raise ValueError(p)
        audit.append(
            dict(
                trace=p.name,
                segments=len(words),
                zero_count=sum(u == 0 for u, d in words),
                brute=brute,
                dp=dp,
                fixed=fixed,
                greedy=greedy,
            )
        )
    (output_dir / "switch-audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(len(audit), "independent brute-force prefix checks")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        run_benchmark(args.output_dir)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
