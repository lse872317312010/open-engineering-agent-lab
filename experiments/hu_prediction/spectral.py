"""Conditional two-state map. Analytic, interval, expm and producer checks are separate."""

import argparse
import cmath
import json
import math
import os
import re
import subprocess
import tempfile
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import flint
import numpy as np
from design import (
    CFG,
    HASH,
    HERE,
    ONE,
    PAIRS,
    PRIOR,
    SPEC,
    TOL,
    b,
    cert,
    new_grid,
    normalize,
    pin,
    require,
)
from flint import arb
from scipy.linalg import eigvals
from simulate import fragment, project

SOURCE = "b31e25bdd80c8e226358786128e5894b4cb5226e116f4d2a4f1ddc07679f7c4c"
REPORT = "9d3fac3049770b04946cc085b76bbf2a47c68a7fe2c3308b4e31f7434acb114d"
SCHUR = "HuFSCD/Schur.lean"
HALF = 25000


def kernel(lake=cert.LAKE, fresh=False):
    cert.proof(lake)
    pin(lake / SCHUR, SPEC["sources"]["formal/hu-fscd/" + SCHUR])
    src = pin(HERE / "Prediction.lean", SOURCE).decode()
    saved = pin(HERE / "axioms.txt", REPORT).decode()
    require(
        not re.search(r"\b(sorry|admit|axiom|unsafe|native_decide|sorryAx)\b", src), "proof escape"
    )
    names = re.findall(r"^theorem (\w+)", src, re.M)
    calls = re.findall(r"^#print axioms HuPrediction\.(\w+)$", src, re.M)
    reports = re.findall(r"'HuPrediction\.(\w+)' depends on axioms: \[([^\]]+)\]", saved)
    require(len(set(names)) == 12 and names == calls == [n for n, _ in reports], "inventory")
    require(all(s.split(", ") == TOL["allowed_axioms"] for _, s in reports), "extra axiom")
    if fresh:

        def run(args, env=None):
            return subprocess.check_output(args, cwd=lake, env=env, text=True)

        require("version " + cert.TOOLS["lean"] + "," in run(["lean", "--version"]), "Lean version")
        old = HERE.parent / "hu_release"
        with tempfile.TemporaryDirectory() as dest:
            deps = Path(dest)
            cmd = ["lean", "-DwarningAsError=true"]
            env = dict(
                os.environ,
                LEAN_PATH=dest + os.pathsep + run(["lake", "env", "printenv", "LEAN_PATH"]).strip(),
            )
            # Recompile both imported sources. Keep temporary modules first on the search path.
            for root, name in ((lake.resolve(), SCHUR), (old, "OneStep.lean")):
                target = deps / Path(name).with_suffix(".olean")
                target.parent.mkdir(exist_ok=True)
                msg = run([*cmd, "--root=" + str(root), "-o", str(target), str(root / name)], env)
                if name == "OneStep.lean":
                    require(
                        msg.strip() == (old / "axioms.txt").read_text().strip(),
                        "parent proof drift",
                    )
                else:
                    require(not msg.strip(), "unexpected Schur diagnostics")
            require(
                run([*cmd, str(HERE / "Prediction.lean")], env).strip() == saved.strip(),
                "proof drift",
            )
    return names


def inputs(s, age):
    require(
        type(s) in (float, int)
        and math.isfinite(s)
        and s > 0
        and type(age) is int
        and 0 <= age <= HALF,
        "physical range",
    )


def coefficients(s, age):
    inputs(s, age)
    n = math.exp(-3 / 320)
    a = math.exp(-3 / (320 * s))
    d = a ** (1 - age / HALF) * n ** (age / HALF)
    x = (1 - a) / (1 - n)
    y = (1 - d) / (1 - n)
    trace = a * a - y * n * n
    det = a * n * n * (x - y)
    return dict(
        a=a,
        n=n,
        d=d,
        x=x,
        y=y,
        trace=trace,
        det=det,
        p=1 - trace + det,
        q=1 + trace + det,
        r=1 - det,
    )


def box(v):
    val = v * TOL["export_den"]
    lo = int(val.lower().floor().unique_fmpz())
    hi = int(val.upper().ceil().unique_fmpz())
    require(0 <= hi - lo <= 2, "interval width")
    return [lo, hi]


def certified(s, age):
    inputs(s, age)
    require(
        flint.__version__ == cert.TOOLS["python_flint"]
        and flint.__FLINT_VERSION__ == cert.TOOLS["flint"],
        "Arb library",
    )
    scale = Fraction(str(s))
    with flint.ctx.workprec(TOL["arb_bits"]):
        exponent = arb(-3) / 320
        true = exponent * scale.denominator / scale.numerator
        a = true.exp()
        n = exponent.exp()
        d = ((true * (HALF - age) + exponent * age) / HALF).exp()
        x = (1 - a) / (1 - n)
        y = (1 - d) / (1 - n)
        tr = a * a - y * n * n
        det = a * n * n * (d * x - a * y)
        p, q, r = 1 - tr + det, 1 + tr + det, 1 - det
        require(0 < a < 1 and 0 < n < 1 and x > 0 and y > 0 and p > 0, "invalid coefficients")
        require(det.overlaps(a * n * n * (x - y)), "determinant")
        if s >= 0.5:
            require(q > 0 and r > 0, "half condition")
        values = dict(a=a, n=n, d=d, x=x, y=y, trace=tr, det=det, p=p, q=q, r=r)
        require(all(t > 0 or t < 0 for t in [q, r]), "ambiguous strict sign")
        row = {k: box(v) for k, v in values.items()}
        return dict(
            s=s,
            age_ns=age,
            **row,
            positive_q=bool(q > 0),
            positive_r=bool(r > 0),
            inside=bool(q > 0 and r > 0),
        )


@lru_cache
def numerical():
    scale = ONE["scale"]
    require(scale == 0.4, "wrong interval search")

    # d increases strictly with age for this scale, so y decreases.
    def first(flag, target):
        left, right = 0, HALF

        def at(k):
            return certified(scale, k)[flag] == target

        require(not at(left) and at(right), "no crossing")
        while right - left > 1:
            mid = (left + right) // 2
            if at(mid):
                right = mid
            else:
                left = mid
        return left, right

    l0, l1 = first("positive_q", True)
    r0, r1 = first("positive_r", False)
    require(r0 >= l1 + 2, "no open interval")
    ages = [l0, l1, (l1 + r0) // 2, r0, r1]
    rows = [certified(scale, k) for k in ages]
    require([v["inside"] for v in rows] == [False, True, True, True, False], "invalid bracket")
    return dict(ages=ages, boundary=rows)


def blocks(v, hz, s, age):
    """Independent SciPy state exponentials, including zero-duration fragments."""

    def hold(scale, ns):
        return v.plant(dict(CFG, period_s=2e-9 * ns), hz, scale)[:2]

    g, b0 = hold(s, HALF)
    gn, bn = hold(1, HALF)
    c0, h0 = hold(s, HALF - age)
    ct, bt = hold(1, age)
    phase = cmath.exp(-2j * math.pi * hz * (HALF - age) * 1e-9)
    k = -(gn**2) / bn
    return np.array([[g * g, b0 * k], [ct * c0 * g, (ct * h0 + bt * phase) * k]])


def loops(src, hz, s):
    case, tune, _ = src.producer.calibrate(src.hu, CFG, hz)
    plant, _ = src.loop(hz, s, CFG["paper_gain"])
    ctrl = src.producer.Loop(src.hu, CFG, case, 1, "hu_return_edge", tune)
    return plant, ctrl


def jacobian(src, hz, s, age):
    """Centered differences on real dq components, using actual #117 and #138 calls."""
    plant, ctrl = loops(src, hz, s)
    pending = src.producer.Word(ctrl.eq, ctrl.eq)
    rem = HALF - age
    phase = cmath.exp(-2j * math.pi * hz * rem * 1e-9)
    early = fragment(src, plant.nominal, s, rem) if 0 < rem < HALF else None
    late = fragment(src, ctrl.nominal, 1, age) if age else None

    def point(z):
        i, j = complex(*z[:2]), complex(*z[2:])
        w, next_word, ticks = ctrl.returner.words(j, pending.sent)
        require(
            ticks == 1 and next_word == pending and abs(w.request) < ctrl.pi.voltage_limit_v,
            "outside interior",
        )
        mid = plant.hold(i, pending, 0)[0]
        end = plant.hold(mid, w, 25e-6)[0]
        raw = early.hold(mid, w, 25e-6)[0] if early else end if not age else mid
        pred = project(late, raw, w, phase) if age else raw
        return np.array([end.real, end.imag, pred.real, pred.imag])

    eps = 1e-5
    return np.column_stack([(point(eps * k) - point(-eps * k)) / (2 * eps) for k in np.eye(4)])


def crosscheck(hz, s, age, A, J, v):
    c = coefficients(s, age)
    n, a, d, x, y = (c[k] for k in ("n", "a", "d", "x", "y"))
    phase = cmath.exp(-2j * math.pi * hz * 50e-6)
    expected = phase * np.array([[a * a, -x * n * n], [a * d, -y * n * n]])
    box_data = certified(s, age)
    tr, det = c["trace"], c["det"]
    bounds = max(abs(x - t / TOL["export_den"]) for k, x in c.items() for t in box_data[k])
    coeff = max(
        float(np.max(abs(expected - A))),
        abs(np.trace(A) / phase - tr),
        abs(np.linalg.det(A) / phase**2 - det),
        bounds,
    )
    jac = float(np.max(abs(J - v.real_blocks(A))))
    root = cmath.sqrt(tr * tr - 4 * det)
    r0, r1 = phase * (tr + root) / 2, phase * (tr - root) / 2
    z, w = eigvals(A)
    error = min(max(abs(z - r0), abs(w - r1)), max(abs(z - r1), abs(w - r0)))
    rho = float(max(abs(z), abs(w)))
    err = abs(rho - max(abs(r0), abs(r1)))
    values = dict(coefficient_abs=coeff, jacobian_abs=jac, eigenpair_abs=error, radius_abs=err)
    for tag, value in values.items():
        require(math.isfinite(value) and value <= TOL[tag], "failed " + tag)
    require((rho < 1) == box_data["inside"], "spectrum sign")
    return dict(
        hz=hz,
        scale=s,
        age_ns=age,
        **{k: float(z) for k, z in values.items()},
        rho=rho,
        inside=box_data["inside"],
        roots=[[q.real, q.imag] for q in (r0, r1)],
        jacobian=J.tolist(),
    )


def record():
    probe = numerical()
    settings = {
        (t.hz, t.scale, t.age_ns)
        for t in [*(PRIOR[k] for k in PAIRS), *new_grid(probe["ages"]).values()]
    }
    settings.update(
        (hz, s, age) for hz in ONE["hz"] for s in (0.4, 0.5, 1) for age in (0, 12500, HALF)
    )
    src = b.sources()
    v = b.independent()
    matrices = []
    for hz, s, age in sorted(settings):
        A = blocks(v, hz, s, age)
        J = jacobian(src, hz, s, age)
        matrices.append(crosscheck(hz, s, age, A, J, v))
    boxes = [certified(s, age) for s, age in sorted({(s, age) for _, s, age in settings})]
    return normalize(
        dict(contract=HASH, source=SOURCE, audit=REPORT, **probe, boxes=boxes, matrices=matrices)
    )


def main():
    from review_memory import full_compare

    p = argparse.ArgumentParser()
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--lake", type=Path, default=cert.LAKE)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    names = kernel(args.lake, args.fresh)
    print(len(names), "fresh kernel checks" if args.fresh else "archived statements")
    doc = record()
    if args.output:
        b.dump(args.output, doc)
    else:
        full_compare(doc, json.loads((HERE / "coefficients.json").read_bytes()))
    print(len(doc["matrices"]), "maps, ages (ns)", doc["ages"])


if __name__ == "__main__":
    main()
