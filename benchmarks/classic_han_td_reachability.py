"""Han 2009 Eq10/11 finite-step reachability, Eq12/15/16 frequency and Eq18 regularization."""

import argparse
import csv
import hashlib
import inspect
import json
import math
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np

from oeal import multiphysics
from oeal.multiphysics import rk4

SOURCE_SHA = "998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51"
NATIVE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
REPO = Path(__file__).resolve().parents[1]
SEALED_OUTPUTS = {
    "td.csv": "99416860cf5781fb1bdd10210735edcedc66531a73c548d527c467a91b2a2703",
    "oracle.csv": "245b084b9483bdb8c70d1415cf9430b4ea2c3754e2e672c2e90b62213f5893f1",
    "result.json": "1f477f157c685c54685f367f8734ec91ffd3416a80681725d14d65b91428b495",
}
FILES = tuple(SEALED_OUTPUTS)


def sgn(v):
    return float(v > 0) - float(v < 0)


def fhan(v1, v2, r, h, variant):
    d = h * r * r if variant == "printed" else h * h * r
    a0 = h * v2
    y = v1 + a0
    a2 = a0 + sgn(y) * (math.sqrt(d * (d + 8 * abs(y))) - d) / 2
    a = (a0 + y - a2) * (sgn(y + d) - sgn(y - d)) / 2 + a2
    return -r * ((a / d - sgn(a)) * (sgn(a + d) - sgn(a - d)) / 2 + sgn(a))


def fhan_dec(v1, v2, r, h, variant):
    d = h * r * r if variant == "printed" else h * h * r
    y = v1 + h * v2
    a = (
        h * v2 + y
        if abs(y) <= d
        else h * v2 + (1 if y > 0 else -1) * ((d * (d + 8 * abs(y))).sqrt() - d) / 2
    )
    return -r * min(Decimal(1), max(Decimal(-1), a / d))


def optimal(nrm):
    N = 2
    while N * N // 4 < nrm - 1e-12:
        N += 1
    m = N // 2
    ratio = nrm / (m * (N - m))
    return N, [ratio] * m + [0.0] * (N - 2 * m) + [-ratio] * m


def cases():
    with localcontext() as context:
        context.prec = 50
        return _cases()


def _cases():
    rows = []
    metrics = []
    orows = []
    maxdec = 0
    maxphys = 0
    for r, h in [(1.0, 1.0), (1.0, 0.1), (20.0, 0.002), (0.1, 0.1)]:
        for norm in [0.1, 1, 1.01, 2, 2.5, 4, 7, 20, 100, 1000]:
            N, oracle = optimal(norm)
            target = norm * r * h * h
            xp = vp = 0.0
            for tick, un in enumerate(oracle, 1):
                xp, vp = xp + h * vp, vp + h * r * un
                orows.append([r, h, norm, N, tick, un, xp, vp])
                assert abs(xp) <= target + 1e-10 * max(1, target)
            assert abs(xp - target) < 1e-10 * max(1, target) and abs(vp) < 1e-10 * max(1, r * h)
            assert (N - 1) ** 2 // 4 < norm + 1e-12
            for variant in ["printed", "dimensional"]:
                x = v = 0.0
                xd = vd = Decimal(0)
                dr, dh = Decimal(str(r)), Decimal(str(h))
                dtar = Decimal(str(norm)) * dr * dh * dh
                z = np.zeros(2)
                peak = 0.0
                settle = None
                err = 0.0
                ep = 0.0
                for k in range(1, 1001):
                    u = fhan(x - target, v, r, h, variant)
                    ud = fhan_dec(xd - dtar, vd, dr, dh, variant)
                    assert abs(u) <= r + 1e-10
                    x, v = x + h * v, v + h * u
                    xd, vd = xd + dh * vd, vd + dh * ud
                    z = rk4(lambda _, a, u=u: np.array([a[1], u]), (k - 1) * h, z, h)
                    # Same held acceleration: exact continuous position differs from
                    # old-state Euler by h/2*(v-v0).
                    ep = max(ep, abs(z[0] - (x + 0.5 * h * v)), abs(z[1] - v))
                    err = max(
                        err,
                        abs(x - float(xd)) / (r * h * h),
                        abs(v - float(vd)) / (r * h),
                        abs(u - float(ud)) / r,
                    )
                    peak = max(peak, x)
                    rows.append([r, h, norm, variant, k, u, x, v, float(xd), float(vd), *z])
                    if abs(x - target) <= 1e-7 * r * h * h and abs(v) <= 1e-7 * r * h:
                        settle = k
                        break
                maxdec = max(maxdec, err)
                maxphys = max(maxphys, ep)
                metrics.append(
                    dict(
                        r=r,
                        h=h,
                        norm=norm,
                        variant=variant,
                        oracle_min_ticks=N,
                        actual_ticks=settle,
                        capped_ticks=k,
                        overshoot_norm=max(0, (peak - target) / (r * h * h)),
                        overshoot_fraction=max(0, (peak - target) / target),
                        norm_reference_error=err,
                        physical_hold_identity_error=ep,
                    )
                )
    return rows, orows, metrics, maxdec, maxphys


def filters():
    # Same low-frequency delay: Eq12 tau=.02, Eq15 tau1=.005,tau2=.015, Eq16 tau=.01 twice.
    # Exact steady sinusoid, start with analytic steady-state state; no unknown historical startup.
    out = []
    maxerr = 0.0
    for hz in [1, 10, 50, 100, 500]:
        w = 2 * math.pi * hz
        z = 1j * w
        T = 0.02
        t1 = 0.005
        t2 = 0.015
        t = 0.01
        for mode in ["eq12", "eq15", "eq16"]:
            if mode == "eq12":
                # output (u-x)/tau
                statehat = np.array([1 / (1 + z * T)])
                H = z / (1 + z * T)

                def rhs(tm, a, w=w, T=T):
                    return np.array([(math.cos(w * tm) - a[0]) / T])

                def output(tm, a, w=w, T=T):
                    return (math.cos(w * tm) - a[0]) / T
            elif mode == "eq15":
                statehat = np.array([1 / (1 + z * t1), 1 / (1 + z * t2)])
                H = z / ((1 + z * t1) * (1 + z * t2))

                def rhs(tm, a, w=w, t1=t1, t2=t2):
                    return np.array(
                        [(math.cos(w * tm) - a[0]) / t1, (math.cos(w * tm) - a[1]) / t2]
                    )

                def output(tm, a, t1=t1, t2=t2):
                    return (a[0] - a[1]) / (t2 - t1)
            else:
                statehat = np.array([1, z]) / (1 + z * t) ** 2
                H = z / (1 + z * t) ** 2

                def rhs(tm, a, w=w, t=t):
                    return np.array([a[1], (math.cos(w * tm) - a[0]) / t**2 - 2 * a[1] / t])

                def output(tm, a):
                    return a[1]

            a = statehat.real.copy()
            err = 0.0
            n = 2000
            dt = 2 / hz / n
            for k in range(n):
                a = rk4(rhs, k * dt, a, dt)
                tm = (k + 1) * dt
                truth = (H * np.exp(z * tm)).real
                err = max(err, abs(output(tm, a) - truth))
            maxerr = max(maxerr, err)
            out.append(
                dict(
                    hz=hz,
                    mode=mode,
                    analytic_gain=abs(H),
                    phase_deg=float(np.angle(H, deg=True)),
                    gain_over_true=abs(H) / w,
                    ref_max_output_error=err,
                    steps=n,
                )
            )
    return out, maxerr


def fal_case():
    # e-dot = -fal(e,.5,.01); positive scalar, illustrative plant e0=1.
    alpha = 0.5
    delta = 0.01
    t_enter = (1 - delta ** (1 - alpha)) / (1 - alpha)
    tau = delta ** (1 - alpha)
    x = np.array([1.0])
    h = 0.0001
    n = 30000
    err = 0.0
    at2 = None

    def rhs(_, s):
        e = s[0]
        return np.array(
            [-e / delta ** (1 - alpha) if abs(e) <= delta else -sgn(e) * abs(e) ** alpha]
        )

    for k in range(n):
        x = rk4(rhs, k * h, x, h)
        t = (k + 1) * h
        exact = (
            (1 - (1 - alpha) * t) ** (1 / (1 - alpha))
            if t <= t_enter
            else delta * math.exp(-(t - t_enter) / tau)
        )
        err = max(err, abs(x[0] - exact))
        if k + 1 == 20000:
            at2 = float(x[0])
    return dict(
        alpha=alpha,
        delta=delta,
        pure_power_hit_s=2.0,
        regularized_enter_linear_s=t_enter,
        regularized_e_at_pure_hit=at2,
        regularized_hit_1e_6_s=t_enter + tau * math.log(delta / 1e-6),
        reference_max_error=err,
        native_ticks=n,
    )


def save(output_dir, name, head, rows):
    with (output_dir / name).open("w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(head)
        wr.writerows(rows)


def _render(output_dir):
    output_dir.mkdir(parents=True, exist_ok=False)
    rows, orows, metrics, maxdec, maxphys = cases()
    save(
        output_dir,
        "td.csv",
        [
            "r",
            "h",
            "target_norm",
            "variant",
            "tick",
            "u",
            "x_euler",
            "v_euler",
            "x_decimal",
            "v_decimal",
            "x_native_held",
            "v_native_held",
        ],
        rows,
    )
    save(
        output_dir,
        "oracle.csv",
        ["r", "h", "target_norm", "oracle_min_ticks", "tick", "u_over_r", "position", "velocity"],
        orows,
    )
    filter_results, filtererr = filters()
    fal = fal_case()
    result = dict(
        source_sha256=SOURCE_SHA,
        native_sha256=hashlib.sha256(Path(multiphysics.__file__).read_bytes()).hexdigest(),
        td_rows=len(rows),
        oracle_rows=len(orows),
        cases=metrics,
        td_decimal_max_normalized_error=maxdec,
        held_identity_max_error=maxphys,
        filter_cases=filter_results,
        filter_max_error=filtererr,
        fal=fal,
    )
    assert (
        maxdec < 1e-6 and maxphys < 1e-8 and filtererr < 1e-5 and fal["reference_max_error"] < 1e-8
    )
    (output_dir / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        "td",
        len(rows),
        "oracle",
        len(orows),
        "decimal",
        maxdec,
        "native",
        maxphys,
        "filter",
        filtererr,
        "fal",
        fal,
    )
    for x in metrics:
        if x["r"] == 1 and x["h"] == 1 and x["norm"] in [2.5, 7, 1000]:
            print(x)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_output(output_dir):
    """Fail closed on missing, extra, non-regular, or different historical bytes."""
    if (
        not output_dir.is_dir()
        or output_dir.is_symlink()
        or {p.name for p in output_dir.iterdir()} != set(FILES)
        or any(not p.is_file() or p.is_symlink() for p in output_dir.iterdir())
    ):
        raise ValueError("Missing or unexpected Han evidence files")
    for name, digest in SEALED_OUTPUTS.items():
        if _sha(output_dir / name) != digest:
            raise ValueError(f"Historical sealed Han output digest mismatch: {name}")


def run(source_pdf, output_dir, *, verify_only=False):
    """Source-bound CLI backend; verify-only never writes into the evidence folder."""
    if not __debug__:
        raise RuntimeError("Han replay requires assertions enabled")
    if _sha(source_pdf) != SOURCE_SHA:
        raise ValueError("Han 2009 source PDF SHA-256 mismatch")
    native_path = (REPO / "src/oeal/multiphysics.py").resolve()
    if (
        Path(multiphysics.__file__).resolve() != native_path
        or Path(inspect.getfile(rk4)).resolve() != native_path
        or _sha(native_path) != NATIVE_SHA
    ):
        raise ValueError("native OEAL multiphysics SHA-256 mismatch")
    if verify_only:
        verify_output(output_dir)
        with tempfile.TemporaryDirectory(prefix="oeal-han-verify-") as temp:
            replay_dir = Path(temp) / "fresh"
            _render(replay_dir)
            verify_output(replay_dir)
            for filename in FILES:
                if _sha(replay_dir / filename) != _sha(output_dir / filename):
                    raise ValueError(f"Han replay differs: {filename}")
    else:
        if output_dir.exists() or output_dir.is_symlink():
            raise FileExistsError(f"Output directory must be fresh: {output_dir}")
        _render(output_dir)
        verify_output(output_dir)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--verify-only", "--verify", action="store_true")
    args = parser.parse_args(argv)
    try:
        return run(args.source_pdf, args.output_dir, verify_only=args.verify_only)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
