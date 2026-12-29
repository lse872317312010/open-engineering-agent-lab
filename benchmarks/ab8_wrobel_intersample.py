"""Conditional Wróbel 10.3390/en18236113 held interval shaft constraint audit.

Explicit exact PDF and source pins. Synthetic constructed near-boundary witnesses,
not source hardware, source MPC optimization, population frequency, or global viability.
Native exact-hold checks use two-inertia stand parameters applied conditionally to
reported limits; 1/2 ms clocks are sensitivity cases. No source data is downloaded.
"""

import argparse
import csv
import hashlib
import importlib
import itertools
import json
import math
import os
import re
import subprocess
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
HISTORICAL_REFERENCE_BASE = "4252cdda0f4d1758334a6aca9d0be924fd7cf267"
MODULE = "benchmarks/ab8_wrobel_intersample.py"
EVIDENCE_FILES = ("witnesses.csv", "trace.csv", "horizon.csv", "selected.csv", "summary.json")
LEGACY_ARCHIVE_SHA256 = "db5abbd7b55ebbb222241727e46a19ec064f755bc2d51f4af3bb8b39a2448db4"
# Independent historical archive members, not hashes learned from a new result or sidecar.
LEGACY_OUTPUT_SHA256 = {
    "witnesses.csv": "d9ca61db37bb07afbd4a81df28d73f6338eef099ebd63853ec79c1b7e64b947e",
    "trace.csv": "fc874a974093923f0001c67521a770904bd3a8dc8ba6916576bae43435b314b1",
    "horizon.csv": "2d0d0c771371acd9e7c921071f04513ca6d945d02ef5dcf18062580ce557a5e4",
    "selected.csv": "619aa205eb89a0e7628a45c1e6bc4938b5eca88dc4abeb5cf90e793f2ba5a349",
    "summary.json": "ce2b28e6a7ce4a4690b2c5dfe5150f58e337e7cc27c91f97a68d10ec5cb1a711",
}
PROVENANCE_FILE = "execution-provenance.json"
SOURCE_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
PINS = {
    "experiments/track_f/wrobel/model.py": (
        "2807805343bb001cf5c7d964d0fd7af2a63431fa4177371ab52461a8dea7bd14"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_inputs(source):
    if digest(source) != SOURCE_SHA:
        raise ValueError("Exact Wrobel source PDF SHA-256 mismatch")
    for name, sha in PINS.items():
        if digest(REPO / name) != sha:
            raise ValueError(f"Pinned source SHA mismatch: {name}")
    # Bind the actual import locations as well as the expected checkout bytes.
    for module, relative in (
        ("experiments.track_f.wrobel.model", "experiments/track_f/wrobel/model.py"),
        ("oeal.multiphysics", "src/oeal/multiphysics.py"),
    ):
        location = getattr(importlib.import_module(module), "__file__", None)
        if location is None or Path(location).resolve() != (REPO / relative).resolve():
            raise ValueError(f"Wrobel native import is not pinned checkout source: {relative}")


def git_identity(root, inputs):
    """Report locally checked Git HEAD, not a signed attestation or remote-main claim.

    Exact executed file hashes are independent of HEAD. A modified worktree
    retains a checked HEAD but reports tracked-input mismatch. Unavailable or
    ambiguous Git metadata is unknown, never the historical reference base.
    """
    unknown = {"actual_git_head": "unknown", "tracked_inputs_match_head": None}
    if not (root / ".git").exists() or (root / ".git").is_symlink():
        return unknown
    settings = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    settings.update(
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
    )

    def git(*args):
        return subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.untrackedCache=false",
                *args,
            ],
            cwd=root,
            env=settings,
            check=True,
            capture_output=True,
        ).stdout

    try:
        if Path(os.fsdecode(git("rev-parse", "--show-toplevel").strip())).resolve() != root:
            return unknown
        if git("for-each-ref", "refs/replace").strip():
            return unknown
        grafts = Path(os.fsdecode(git("rev-parse", "--git-path", "info/grafts").strip()))
        if (root / grafts).exists():
            return unknown
        head = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
            return unknown
        if git("cat-file", "-t", head).strip() != b"commit":
            return unknown
        matches = {
            path: hashlib.sha256(git("show", f"{head}:{path}")).hexdigest() == sha
            for path, sha in inputs.items()
        }
    except (OSError, subprocess.CalledProcessError, ValueError):
        return unknown
    return {"actual_git_head": head, "tracked_inputs_match_head": all(matches.values())}


def execution_identity(source):
    verify_inputs(source)
    generator_sha = digest(Path(__file__).resolve())
    native_shas = {name: digest(REPO / name) for name in PINS}
    inputs = {MODULE: generator_sha, **native_shas}
    return {
        "schema": "oeal.wrobel-intersample-execution/2",
        "legacy_archive_sha256": LEGACY_ARCHIVE_SHA256,
        "historical_reference_base": HISTORICAL_REFERENCE_BASE,
        **git_identity(REPO, inputs),
        "generator_module": MODULE,
        "generator_sha256": generator_sha,
        "source_pdf_sha256": digest(source),
        "native_source_sha256": native_shas,
        "scope": (
            "Exact independently pinned archival output bytes and local identity checks; "
            "not signed producer attestation or hardware proof."
        ),
    }


def output_binding(out, identity):
    """Legacy five-file payload stays byte compatible with archived experiment."""
    hashes = {name: digest(out / name) for name in EVIDENCE_FILES}
    if hashes != LEGACY_OUTPUT_SHA256:
        changed = sorted(
            name for name in EVIDENCE_FILES if hashes[name] != LEGACY_OUTPUT_SHA256[name]
        )
        raise ValueError(
            "Wrobel independent historical output SHA-256 mismatch: "
            + ", ".join(changed)
            + "; nonidentical output requires a new independently reviewed evidence version"
        )
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    if (
        summary.get("base") != HISTORICAL_REFERENCE_BASE
        or summary.get("source_sha256") != SOURCE_SHA
        or summary.get("trace_sha256")
        != {name: sha for name, sha in hashes.items() if name.endswith(".csv")}
    ):
        raise ValueError("Wrobel historical summary identity or trace digest mismatch")
    return {**identity, "output_sha256": hashes, "summary_sha256": hashes["summary.json"]}


def verify_output(source, out):
    """Verify files against this checkout's identity, without running or writing.

    All five files must match independently pinned historical bytes; the
    sidecar cannot define or reseal expected hashes. A nonidentical run requires
    a new independently reviewed evidence version. This verifies local checkout
    metadata, not a signed historical producer attestation.
    """
    current = output_binding(out, execution_identity(source))
    existing = json.loads((out / PROVENANCE_FILE).read_text(encoding="utf-8"))
    if existing != current:
        raise ValueError("Wrobel execution provenance mismatch")
    return current


def run(source, out):
    identity = execution_identity(source)
    from scipy.linalg import expm
    from scipy.optimize import brentq

    from experiments.track_f.wrobel.model import Mechanics

    out.mkdir(parents=True, exist_ok=False)
    stand = {"t1_s": 0.203, "t2_s": 0.203, "tc_s": 0.0026, "j_kg_m2": 0.0044, "speed_rpm": 1450}
    t1, t2, tc = 0.203, 0.203, 0.0026
    f = math.sqrt((1 / t1 + 1 / t2) / tc)
    plant = Mechanics(stand)
    A = np.array(
        [
            [0, 0, -1 / t1, 0, 1 / t1],
            [0, 0, 1 / t2, -1 / t2, 0],
            [1 / tc, -1 / tc, 0, 0, 0],
            [0] * 5,
            [0] * 5,
        ]
    )

    def analytic(x, u, t):
        w, v, s, load = x
        c = (t2 * u + t1 * load) / (t1 + t2)
        mean = (t1 * w + t2 * v + (u - load) * t) / (t1 + t2)
        d = (w - v) * math.cos(f * t) - (s - c) * f * tc * math.sin(f * t)
        q = c + (s - c) * math.cos(f * t) + (w - v) * math.sin(f * t) / (f * tc)
        return np.array([mean + t2 * d / (t1 + t2), mean - t1 * d / (t1 + t2), q, load])

    def extrema(x, u, h):
        w, v, s, load = x
        c = (t2 * u + t1 * load) / (t1 + t2)
        a = s - c
        b = (w - v) / (f * tc)
        r = math.hypot(a, b)
        phi = math.atan2(b, a)
        times = {0.0, h}

        def angles(theta):
            for k in range(-3, 4):
                t = (theta + 2 * math.pi * k) / f
                if 0 < t < h:
                    times.add(t)

        angles(phi)
        angles(phi + math.pi)
        if r:
            for target in (u, load):
                z = (target - c) / r
                if abs(z) <= 1:
                    delta = math.acos(z)
                    angles(phi + delta)
                    angles(phi - delta)
        ts = sorted(times)
        ys = np.array([analytic(x, u, t)[:3] for t in ts])
        peaks = np.max(abs(ys), axis=0)
        return peaks, ts, ys

    def independent(x, u, t):
        return (expm(A * t) @ np.r_[x, u])[:4]

    def margin(p, L):
        return min(1.5 - max(p[:2]), L - p[2])

    def predict(x, u, v, h, L):
        old = x.copy()
        endpoint = margin(abs(old[:3]), L)
        continuous = endpoint
        for a in [u, v, v]:
            p, ts, ys = extrema(old, a, h)
            continuous = min(continuous, margin(p, L))
            old = analytic(old, a, h)
            endpoint = min(endpoint, margin(abs(old[:3]), L))
        return endpoint, continuous, old

    rows = []
    traces = []
    comparisons = []
    selected = []
    native_peak = ref_peak = forecast_native_peak = 0.0
    for ti, (U, L) in enumerate([(3.0, 3.0), (3.0, 1.5), (1.5, 1.5)], 1):
        for h, sgn, z, beta in itertools.product(
            [0.0005, 0.001, 0.002], [-1, 1], [0.25, 0.5, 0.75], [0.2, 0.6, 1.2]
        ):
            # conditional initial state: a signed peak just outside L, endpoints engineered
            # using exact oscillator phase. Nominal u=0, opposing load fixed 0.
            tstar = z * h
            amp = L * (1 + beta * (1 - math.cos(f * min(tstar, h - tstar))))
            wdiff = sgn * amp * f * tc * math.sin(f * tstar)
            x = np.array([wdiff / 2, -wdiff / 2, sgn * amp * math.cos(f * tstar), 0.0])
            p, ts, ys = extrema(x, 0, h)
            end = analytic(x, 0, h)
            node = margin(np.maximum(abs(x[:3]), abs(end[:3])), L)
            full = margin(p, L)
            # independent matrix exponential and numerical extrema: derivative signs checked
            exacts = np.array([independent(x, 0, t) for t in ts])
            ref_peak = max(ref_peak, float(np.max(abs(exacts[:, :3] - ys))))

            def d(t, x=x):
                return float((A @ np.r_[independent(x, 0, t), 0])[2])

            root = brentq(d, 0, h, xtol=1e-15)
            assert abs(root - tstar) < 1e-12
            si = plant.to_si(x)
            old = 0.0
            maxs = abs(x[:3])
            at = sorted(set(np.linspace(0, h, 65).tolist() + ts))
            ident = len(rows)
            for t in at[1:]:
                si = plant.advance(si, 0, 0, t - old)
                old = t
                y = plant.from_si(si, 0)
                exact = independent(x, 0, t)
                native_peak = max(native_peak, float(np.max(abs(y - exact))))
                maxs = np.maximum(maxs, abs(y[:3]))
                traces.append([ident, t, *y, *exact])
            # two synthetic finite-control-set horizon rankings: only gate policy differs.
            # tracking cost on both speeds, increments; choose modest target, sign to move
            # inward or outward (not author Q/R).
            for target in [-sgn * 0.4, sgn * 0.4]:
                cand = []
                for u, v in itertools.product(np.linspace(-U, U, 9), repeat=2):
                    mn, mc, terminal = predict(x, float(u), float(v), h, L)
                    cost = (
                        (terminal[0] - target) ** 2
                        + (terminal[1] - target) ** 2
                        + 0.0001 * (u * u + (v - u) ** 2)
                    )
                    cand.append((cost, float(u), float(v), mn, mc))
                nod = sorted(c for c in cand if c[3] >= -1e-12)
                con = sorted(c for c in cand if c[4] >= -1e-12)
                n = nod[0] if nod else [None] * 5
                q = con[0] if con else [None] * 5
                comparisons.append([ident, target, len(nod), len(con), *n, *q])
                for label, pick in [("nodes", n), ("continuous", q)]:
                    if pick[0] is None:
                        continue
                    si = plant.to_si(x)
                    exact = x.copy()
                    for k, action in enumerate([pick[1], pick[2], pick[2]]):
                        pk, tt, yy = extrema(exact, action, h)
                        m = margin(pk, L)
                        past = 0.0
                        native_abs = abs(plant.from_si(si, 0)[:3])
                        for et in sorted(set(np.linspace(0, h, 33).tolist() + tt))[1:]:
                            si = plant.advance(si, action, 0, et - past)
                            past = et
                            state = plant.from_si(si, 0)
                            independent_state = independent(exact, action, et)
                            forecast_native_peak = max(
                                forecast_native_peak, float(np.max(abs(state - independent_state)))
                            )
                            native_abs = np.maximum(native_abs, abs(state[:3]))
                        exact = independent(exact, action, h)
                        actual = margin(native_abs, L)
                        assert abs(actual - m) < 1e-8
                        selected.append(
                            [
                                ident,
                                target,
                                label,
                                k,
                                action,
                                m,
                                actual,
                                *plant.from_si(si, 0),
                                *exact,
                            ]
                        )
            rows.append([ident, ti, h, sgn, z, beta, *x, node, full, p[2], maxs[2], root])

    def write(name, head, rows):
        with (out / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(head.split(","))
            w.writerows(rows)

    write(
        "witnesses.csv",
        "case,test,h_s,sign,peak_fraction,beta,w1,w2,ms,load,node_margin,continuous_margin,shaft_peak,native_shaft_peak,root_s",
        rows,
    )
    write(
        "trace.csv",
        "case,time_s,native_w1,native_w2,native_ms,native_load,ref_w1,ref_w2,ref_ms,ref_load",
        traces,
    )
    write(
        "horizon.csv",
        "case,target,node_count,continuous_count,node_cost,node_u,node_v,node_margin,node_true_margin,continuous_cost,continuous_u,continuous_v,continuous_node_margin,continuous_true_margin",
        comparisons,
    )
    write(
        "selected.csv",
        "case,target,policy,interval,command,exact_margin,native_margin,native_w1,native_w2,native_ms,native_load,ref_w1,ref_w2,ref_ms,ref_load",
        selected,
    )
    res = {
        "selected_intervals": len(selected),
        "forecast_native_ref_max": forecast_native_peak,
        "source_sha256": digest(source),
        "base": HISTORICAL_REFERENCE_BASE,
        "native_ref_max": native_peak,
        "analytic_ref_max": ref_peak,
        "witness_count": len(rows),
        "trace_rows": len(traces),
        "horizon_rows": len(comparisons),
        "frequency_hz": f / (2 * math.pi),
        "groups": {},
    }
    for h in [0.0005, 0.001, 0.002]:
        rr = [r for r in rows if r[2] == h]
        ids = {r[0] for r in rr}
        cc = [r for r in comparisons if r[0] in ids]
        res["groups"][str(h)] = {
            "one_interval_false_safe": sum(r[10] >= 0 and r[11] < 0 for r in rr),
            "cases": len(rr),
            "max_false_safe_overshoot": max(-r[11] for r in rr if r[10] >= 0),
            "horizon_node_feasible": sum(r[2] > 0 for r in cc),
            "horizon_continuous_feasible": sum(r[3] > 0 for r in cc),
            "horizon_node_selected_unsafe": sum(r[2] > 0 and r[8] < 0 for r in cc),
            "horizon_safe_alternative": sum(r[2] > 0 and r[8] < 0 and r[3] > 0 for r in cc),
        }
    res["trace_sha256"] = {p.name: digest(p) for p in sorted(out.glob("*.csv"))}
    (out / "summary.json").write_text(
        json.dumps(res, indent=2, default=lambda a: a.item()) + "\n", encoding="utf-8"
    )
    assert native_peak < 1e-8 and ref_peak < 1e-12 and forecast_native_peak < 1e-8
    if execution_identity(source) != identity:
        raise ValueError("Wrobel source or checkout changed during execution")
    (out / PROVENANCE_FILE).write_text(
        json.dumps(output_binding(out, identity), indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(res, indent=2, default=lambda a: a.item()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps(verify_output(args.source_pdf, args.output_dir), indent=2))
    else:
        run(args.source_pdf, args.output_dir)


if __name__ == "__main__":
    main()
