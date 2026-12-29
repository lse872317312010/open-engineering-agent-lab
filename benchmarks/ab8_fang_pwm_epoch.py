"""Fang MFCC stationary PWM hold-epoch witness (DOI 10.3390/en17112649).

Conditional engineering comparison using the source-bound OEAL transcription of
Eqs. 12–13, not a recovered author timing convention, bus voltage or waveform.
Endpoint-equivalent voltage is exact for the voltage input term only; it is not
an exact replacement for the full Euler state propagation or author model-free code.
The radial average-SVPWM limit is not a switching or dead-time model.
No external source fetch or output creation on import.
"""

import argparse
import cmath
import csv
import hashlib
import itertools
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks.fang_binding import PAPER, PLANT
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.paper_source import ingest_source, read_json

REPO = Path(__file__).resolve().parents[1]
PINNED_SOURCES = {
    "examples/paper/fang_mfcc.md": (
        "389c099f8f15b68c923cd30dc6a56add0b0d9f45e816318752ffe5384f33f019"
    ),
    "examples/paper/fang_mfcc.json": (
        "5ac83d8fc6cd53af131a6d621f8d89e3f2d719285f230893c40d24dffc3980bb"
    ),
    "benchmarks/fang_binding.py": (
        "8a43fcf74dffacb656aaa5f2d58ff598d694e327a5b611eeab836a812897240c"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/foc.py": ("5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c"),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/models/__init__.py": (
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
}
R, L, PSI, H = 1.6, 0.009, 0.006, 0.0001
motor = replace(PLANT, stator_resistance_ohm=R, flux_linkage_wb=PSI)
G = H / L
Q = -math.expm1(-R / L * H) / R
B1, B2 = 0.85 - 0.15j, 0.9 + 0.7j


def load_bound_source():
    """Verify all pinned local files before accepting the source transcription."""
    for relative, expected in PINNED_SOURCES.items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Pinned Fang benchmark source mismatch: {relative}: {actual}")
    return ingest_source(
        PAPER / "fang_mfcc.md", citation="Fang Chen 2024 Eq12-13", source_kind="transcription"
    )


# angle offset relative to issue: issue, load, endpoint equivalent
policies = {
    "issue_raw": (0, "raw"),
    "load_start": (1, "start"),
    "endpoint_raw": (2, "raw"),
    "endpoint_equiv": (2, "equiv"),
}


def run(w, ratio, bus, ref, policy, source, ticks=600, subdivisions=8):
    angle, feedback = policies[policy]
    wt = w * H
    g = G / ratio
    c = 1 - 1j * wt
    a = cmath.exp(complex(-R / L, -w) * H)
    d = -1j * w * PSI * (1 - a) / (R + 1j * w * L)
    b = Q * cmath.exp(-1j * wt)
    kappa = G / Q if angle == 2 else 1.0
    limit = bus / math.sqrt(3)

    def independent(x, r, clipping):
        i, p, f, held, raw = x
        prior = {"raw": raw, "start": held, "equiv": b * held / G}[feedback]
        e = i - p
        pn = c * i + g * (prior - f) - B1 * e
        fn = f - B2 * e
        u = (r - c * pn) / g + fn
        v = kappa * u * cmath.exp(1j * (angle - 1) * wt)
        if clipping and abs(v) > limit:
            v *= limit / abs(v)
        return np.array([a * i + b * held + d, pn, fn, v, u]), prior

    base = np.zeros(5, complex)
    q0 = independent(base, 0, False)[0]
    mat = np.column_stack(
        [independent(np.eye(5, dtype=complex)[j], 0, False)[0] - q0 for j in range(5)]
    )
    rho = max(abs(np.linalg.eigvals(mat)))
    # Physical steady-current voltage requirement exact endpoint; no assumed author bus.
    need0 = abs(-d / b)
    need1 = abs(((1 - a) * 1j * ref - d) / b)
    result = dict(
        w=w,
        ratio=ratio,
        bus=bus,
        ref=ref,
        policy=policy,
        linear_radius=float(rho),
        steady_required_v=need1,
        zero_required_v=need0,
        limit_v=limit,
        steady_feasible=bool(need1 <= limit),
    )
    spec = read_json(PAPER / "fang_mfcc.json")
    for key, value in {"g": g, "wt": wt}.items():
        spec["parameters"][key]["value"] = value
    model = compile_model(spec, source)
    cs = Case(R, L, w / math.tau, H, 1, 1)
    # Identical physically exact zero-current preload; observer f agrees with feedback.
    held = -d / b
    raw = held / (kappa * cmath.exp(1j * (angle - 1) * wt))
    prior = {"raw": raw, "start": held, "equiv": b * held / G}[feedback]
    # for raw and equiv, f=raw=prior; for load_start raw=prior. Exact equilibrium all policies.
    if abs(prior - raw) > 1e-10:
        raise ValueError("preload mismatch")
    x = np.array([0j, 0j, prior, held, raw])
    xn = x.copy()
    rows = []
    status = "complete"
    if need0 > limit:
        return result | {"status": "infeasible_zero"}, rows
    state = dict(pd=0.0, pq=0.0, fd=prior.real, fq=prior.imag)
    for k in range(ticks):
        t = k * H
        theta = w * t
        r = 1j * (ref if k >= 20 else 0.0)
        i, p, f, held, raw = xn
        pvol = {"raw": raw, "start": held, "equiv": b * held / G}[feedback]
        step = model.step(
            {
                k: float(v)
                for k, v in dict(
                    i_d=i.real, i_q=i.imag, r_d=r.real, r_q=r.imag, v_d=pvol.real, v_q=pvol.imag
                ).items()
            },
            {k: float(v) for k, v in state.items()},
        )
        state = step["state"]
        un = complex(step["outputs"]["u_d"], step["outputs"]["u_q"])
        physical = kappa * un * cmath.exp(1j * (theta + angle * wt))
        staged = complex(*average_svpwm(physical.real, physical.imag, bus)[:2])
        alpha = held * cmath.exp(1j * theta)
        nxt = complex(
            *advance_electrical(
                cs, motor, np.array([i.real, i.imag]), t, alpha.real, alpha.imag, subdivisions
            )
        )
        x, ivo = independent(x, r, True)
        xn = np.array(
            [
                nxt,
                complex(state["pd"], state["pq"]),
                complex(state["fd"], state["fq"]),
                staged * cmath.exp(-1j * (theta + wt)),
                un,
            ]
        )
        local = abs(nxt - (a * i + b * held + d))
        # unstable systems can magnify accumulated epsilon; retain separate local check
        err = abs(xn[0] - x[0])
        uerr = abs(xn[4] - x[4])
        # exact voltage equivalent corresponding to physical held word in Eq2 Euler input
        effective = b * held / G
        rows.append(
            [
                k,
                t,
                r.imag,
                i.real,
                i.imag,
                pvol.real,
                pvol.imag,
                effective.real,
                effective.imag,
                held.real,
                held.imag,
                un.real,
                un.imag,
                abs(physical),
                abs(staged),
                int(abs(physical) > limit + 1e-10),
                nxt.real,
                nxt.imag,
                x[0].real,
                x[0].imag,
                local,
                err,
                uerr,
                abs(pvol - effective),
                abs(xn[2]),
            ]
        )
        if local > 1e-7 or not np.all(np.isfinite(xn)):
            raise ValueError("oracle/local mismatch")
        if abs(nxt) > 15:
            status = "current_envelope_stop"
            break
    tail = rows[-50:]
    return result | dict(
        status=status,
        ticks=len(rows),
        clipped=sum(a[15] for a in rows),
        max_local_a=max(a[20] for a in rows),
        max_oracle_a=max(a[21] for a in rows),
        max_oracle_v=max(a[22] for a in rows),
        max_prior_equivalent_v=max(a[23] for a in rows),
        max_eso_f_v=max(a[24] for a in rows),
        tail_rms_a=math.sqrt(np.mean([abs(complex(a[16], a[17]) - 1j * ref) ** 2 for a in tail])),
        peak_current_a=max(abs(complex(a[16], a[17])) for a in rows),
    ), rows


cols = (
    "k time_s ref_q_a id_a iq_a prior_d_v prior_q_v effective_d_v effective_q_v "
    "held_d_v held_q_v raw_d_v raw_q_v requested_v clipped_v clip next_d_a next_q_a "
    "oracle_d_a oracle_q_a local_a oracle_a oracle_v prior_effective_gap_v eso_f_v"
).split()


def run_grid(output_dir, source, *, extra=False):
    summary = []
    if extra:
        combos = itertools.product([4000], [1, 2.5], [(96, 0.2), (200, 0.2)], policies)
    else:
        combos = itertools.product(
            [0, 500, 2000, 4000], [1, 2.5], [(48, 0.2), (48, 3), (96, 3)], policies
        )
    for w, ratio, (bus, ref), policy in combos:
        q, rows = run(
            w,
            ratio,
            bus,
            ref,
            policy,
            source,
            ticks=2500 if extra else 600,
            subdivisions=16 if extra else 8,
        )
        summary.append(q)
        with (output_dir / f"trace-{w}-{ratio}-{bus}-{ref}-{policy}.csv").open(
            "w", encoding="utf-8", newline=""
        ) as f:
            writer = csv.writer(f)
            writer.writerow(cols)
            writer.writerows(rows)
    (output_dir / ("extra.json" if extra else "result.json")).write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        "cases",
        len(summary),
        "ticks",
        sum(x.get("ticks", 0) for x in summary),
        "max local",
        max(x.get("max_local_a", 0) for x in summary),
        "max oracle",
        max(x.get("max_oracle_a", 0) for x in summary),
    )


def run_benchmark(output_dir: Path, grid: str = "all") -> None:
    """Replay selected grid(s) into an empty new directory after validating the pins."""
    if grid not in {"main", "extra", "all"}:
        raise ValueError("grid must be main, extra, or all")
    source = load_bound_source()
    output_dir.mkdir(parents=True, exist_ok=False)
    if grid in {"main", "all"}:
        run_grid(output_dir, source)
    if grid in {"extra", "all"}:
        run_grid(output_dir, source, extra=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--grid", choices=("main", "extra", "all"), default="all")
    args = parser.parse_args(argv)
    try:
        run_benchmark(args.output_dir, args.grid)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
