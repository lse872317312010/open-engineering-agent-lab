"""Teler source-bound conditional VCS/LUTE/ELUTE, SG epoch and displayed RMSE audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.paper_source import verify_source

DOI = "10.2478/pead-2026-0002"
URL = "https://www.ped.pwr.edu.pl/pdf-215736-135136?filename=Analysis-of-Open-Loop-Cur.pdf"
PDF_SHA = "2d029e926165cd1c5027bc3a6c961e13f84023beb3df9ca0cc838bbfefa56078"
R, L, PSI = 1.38, 0.0397, 0.3484
P = 4  # actual pole pairs not reported; hypothetical
TEXT = (
    "Teler 2026 DOI 10.2478/pead-2026-0002, independently transcribed mathematics.\n"
    "Eq5 sequential Euler: dn=d+h*(ud-r*d+w*lq*q)/ld; qn=q+h*(uq-r*q-w*(ld*dn+psi))/lq.\n"
    "Eq11 staged flux lag: dn=d+h*(ud-r*d-m12*dqprev/h-gd*wm+w*fq)/m11; "
    "qn=q+h*(uq-r*q-m21*ddprev/h-gq*wm-w*fdnew)/m22. Eq8 set gd=gq=0.\n"
    "Eq13 SG: (-3*t0-2*t1-t2+t4+2*t5+3*t6)/(28*h).\n"
)
TRANS_SHA = "28386d7b87d329e760f70e0277298fe6f6dca3ac000ff876ed0db4bc38ef4e50"
FIG_RGB = {
    197: "0cd3a1ca255f7a45ca37e6aad9731680d03caa909938990bdef9dfef92ee329c",
    198: "5bf7d6c8a2dea93c810ce2063743aa765ce644febc359a9b8b6c783316868db7",
}
TABLE = {
    "CSCL": [
        [0.603, 0.473, 0.234, 1.407, 0.372, 1.172],
        [0.443, 0.289, 0.156, 3.668, 0.681, 3.512],
        [0.256, 0.195, 0.095, 0.905, 0.182, 0.809],
    ],
    "SCL": [
        [0.560, 0.409, 0.047, 1.458, 0.396, 1.411],
        [0.237, 0.238, 0.064, 0.622, 0.125, 0.558],
        [0.211, 0.194, 0.039, 0.572, 0.136, 0.533],
    ],
}
METHODS = (
    "vcs",
    "lute",
    "elute",
    "jacobian",
    "elute_electrical_theta",
    "elute_sg",
    "elute_wrapped_sg",
)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def verify_pdf(path):
    p = Path(path).absolute()
    if (
        p.resolve() != p
        or not p.is_file()
        or p.stat().st_size != 13743813
        or sha(p.read_bytes()) != PDF_SHA
    ):
        raise ValueError("exact Teler source PDF identity required")
    return p


def source_figures(path):
    p = verify_pdf(path)
    import fitz  # optional; verify before decode

    palette = ((220, 87, 38), (236, 176, 32), (118, 71, 156))
    labels = ("VCS", "LUTE", "ELUTE")
    configs = {
        197: (
            "CSCL",
            ((78, 398), (470, 790), (863, 1183), (1256, 1576), (1649, 1969)),
            (0.6, 0.5, 0.5, 0.8, 4),
        ),
        198: ("SCL", ((78, 409), (467, 799), (858, 1189), (1248, 1579), (1638, 1969)), (1.5,) * 5),
    }
    rows = []
    summary = []
    with fitz.open(p) as doc:
        if len(doc) != 18 or not set(FIG_RGB).issubset({x[0] for x in doc[13].get_images()}):
            raise ValueError("original RMSE figure identity differs")
        for xref, (scenario, frames, topvals) in configs.items():
            pix = fitz.Pixmap(fitz.csRGB, fitz.Pixmap(doc, xref))
            if (pix.width, pix.height) != (1970, 490) or sha(pix.samples) != FIG_RGB[xref]:
                raise ValueError("original figure RGB identity differs")
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(490, 1970, 3)
            for torque, ((lo, hi), top) in enumerate(zip(frames, topvals, strict=True)):
                for label, color in zip(labels, palette, strict=True):
                    mask = np.all(img[146:423, lo:hi] == color, axis=2)
                    cols = np.flatnonzero(mask.sum(0) >= 2)
                    groups = np.split(cols, np.where(np.diff(cols) > 1)[0] + 1)
                    groups = [g for g in groups if len(g) >= 2]
                    if len(groups) != 5:
                        raise ValueError("figure bar assignment differs")
                    for speed, g in zip((10, 25, 50, 75, 100), groups, strict=True):
                        y = int(np.flatnonzero(mask[:, g].any(1))[0] + 146)
                        # Exact solid color begins inside antialiased outline. Conservative
                        # top aperture [-5,+1]px; frame extrema ±1px, no raw confidence interval.
                        mid = top * (423 - (y - 2)) / 276
                        low = max(0.0, top * (422 - (y + 1)) / 278)
                        high = top * (424 - (y - 5)) / 274
                        rows.append(
                            dict(
                                scenario=scenario,
                                torque_percent=torque * 25,
                                speed_percent=speed,
                                method=label,
                                solid_top_px=y,
                                center_A=mid,
                                aperture_A=[low, high],
                            )
                        )
            for j, label in enumerate(labels):
                bars = [r for r in rows if r["scenario"] == scenario and r["method"] == label]
                v = np.array([r["center_A"] for r in bars])
                lo = np.array([r["aperture_A"][0] for r in bars])
                hi = np.array([r["aperture_A"][1] for r in bars])
                # Sample std and pop std each bounded by projection norm triangle inequality.
                delta = np.maximum(v - lo, hi - v)
                std_bound = float(np.linalg.norm(delta) / math.sqrt(24))
                samp = float(np.std(v, ddof=1))
                pop = float(np.std(v))
                mids = [
                    float(np.mean(v)),
                    float(np.median(v)),
                    float(min(v)),
                    float(max(v)),
                    samp,
                    float(np.ptp(v)),
                ]
                bounds = [
                    [float(np.mean(lo)), float(np.mean(hi))],
                    [float(np.median(lo)), float(np.median(hi))],
                    [float(min(lo)), float(min(hi))],
                    [float(max(lo)), float(max(hi))],
                    [max(0.0, samp - std_bound), samp + std_bound],
                    [max(0.0, float(max(lo) - min(hi))), float(max(hi) - min(lo))],
                ]
                report = TABLE[scenario][j]
                summary.append(
                    dict(
                        scenario=scenario,
                        method=label,
                        reported=report,
                        display_center=mids,
                        display_bounds=bounds,
                        within_display=[
                            a - 0.0005 <= z <= b + 0.0005
                            for z, (a, b) in zip(report, bounds, strict=True)
                        ],
                        population_std=pop,
                        population_std_bounds=[max(0.0, pop - std_bound), pop + std_bound],
                    )
                )
    return dict(
        rows=rows,
        summary=summary,
        decoded_rgb_sha256={str(k): v for k, v in FIG_RGB.items()},
        scope="Author embedded displayed bars only; antialias/frame aperture, "
        "not original data or uncertainty bars.",
    )


def compile_blocks(h):
    hh = sha(TEXT.encode())
    if hh != TRANS_SHA:
        raise ValueError("source note hash differs")
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=hh,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=hh)],
        )
    )

    def anchor(p):
        s = TEXT.index(p)
        e = TEXT.index("\n", s)
        return dict(page=1, start=s, end=e, sha256=sha(TEXT[s:e].encode()))

    hen = "V*s/A"
    wb = "V*s"
    inputs = dict(
        d="A",
        q="A",
        ud="V",
        uq="V",
        w="1/s",
        wm="1/s",
        r="V/A",
        ld=hen,
        lq=hen,
        psi=wb,
        m11=hen,
        m12=hen,
        m21=hen,
        m22=hen,
        dqprev="A",
        ddprev="A",
        gd=wb,
        gq=wb,
        fq=wb,
        fdnew=wb,
    )
    inputs.update({f"t{i}": "1" for i in range(7)})
    eq = []
    for n, u, x, p in [
        ("dn", "A", "d+h*(ud-r*d+w*lq*q)/ld", "Eq5"),
        ("qn", "A", "q+h*(uq-r*q-w*(ld*dn+psi))/lq", "Eq5"),
        ("dlag", "A", "d+h*(ud-r*d-m12*dqprev/h-gd*wm+w*fq)/m11", "Eq11"),
        ("qlag", "A", "q+h*(uq-r*q-m21*ddprev/h-gq*wm-w*fdnew)/m22", "Eq11"),
        ("sg", "1/s", "(-3*t0-2*t1-t2+t4+2*t5+3*t6)/(28*h)", "Eq13"),
    ]:
        eq.append(dict(name=n, unit=u, expr=x, anchor=anchor(p)))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="teler-source-blocks",
            period_s=h,
            source_sha256=hh,
            assumptions=[
                "Hypothetical sample period and pole pairs; author LUT absent.",
                "fdnew evaluated externally at updated d and old q/position.",
            ],
            inputs=inputs,
            parameters={"h": dict(value=h, unit="s")},
            states={},
            equations=eq,
            outputs={a: a for a in ("dn", "qn", "dlag", "qlag", "sg")},
            updates={},
        ),
        src,
    )


def magnetic(x, theta, kind):
    """Independent hypothetical reciprocal magnetic map, not author measured LUT."""
    d, q = x
    c = 0.007 if kind != "linear" else 0.0
    gamma = -0.000015 if kind != "linear" else 0.0
    ad, aq = (0.0015, 0.001) if kind == "extended" else (0.0, 0.0)
    f = np.array(
        [
            PSI + L * d + c * q + 2 * gamma * d * q * q + ad * math.sin(6 * theta),
            L * q + c * d + 2 * gamma * q * d * d + aq * math.cos(6 * theta),
        ]
    )
    m = np.array(
        [
            [L + 2 * gamma * q * q, c + 4 * gamma * d * q],
            [c + 4 * gamma * d * q, L + 2 * gamma * d * d],
        ]
    )
    g = np.array([6 * ad * math.cos(6 * theta), -6 * aq * math.sin(6 * theta)])
    if np.min(np.linalg.eigvalsh(m)) <= 0.001:
        raise ValueError("nonpositive/ill-conditioned differential map")
    return f, m, g


def motion(t, rpm):
    # Prescribed mechanical speed oscillation; source inertia and encoder clock unknown.
    base = rpm * math.tau / 60
    om = 2 * math.pi * 10
    amp = 0.15 * base
    return base * t + amp * (1 - math.cos(om * t)) / om, base + amp * math.sin(om * t)


def sg(window, h):
    z = np.asarray(window, float)
    if z.shape != (7,) or not np.all(np.isfinite(z)) or h <= 0:
        raise ValueError("invalid SG window")
    return float(np.arange(-3, 4) @ z / (28 * h))


def derivative(x, u, theta, wm, kind):
    f, m, g = magnetic(x, theta, kind)
    rhs = u - R * x + P * wm * np.array([f[1], -f[0]]) - g * wm
    return np.linalg.solve(m, rhs)


def forcing(t, rpm, kind):
    th, wm = motion(t, rpm)
    x = np.array([0.8 * math.sin(70 * t), 3 + math.sin(100 * t)])
    dx = np.array([56 * math.cos(70 * t), 100 * math.cos(100 * t)])
    f, m, g = magnetic(x, th, kind)
    return R * x - P * wm * np.array([f[1], -f[0]]) + m @ dx + g * wm


def true_trace(h, rpm, kind, n=500):
    motor = MotorParameters(R, L, L, PSI, P, 0.001)
    x = np.array([0.0, 3.0])
    rows = [x.copy()]
    u = []
    maxlinear = 0.0
    maxflux = 0.0
    maxjac = maxang = 0.0
    for k in range(n):
        t = k * h
        cmd = forcing(t, rpm, kind)
        u.append(cmd)

        def rhs(at, z, cmd=cmd):
            th, wm = motion(at, rpm)
            if kind == "linear":
                p = state_derivative(
                    PMSMState(float(z[0]), float(z[1]), wm, th), PMSMInput(*cmd), motor
                )
                return np.array([p.id_a, p.iq_a])
            return derivative(z, cmd, th, wm, kind)

        # Independent flux-coordinate evolution with Newton inverse, same held u.
        theta, _ = motion(t, rpm)
        flux = magnetic(x, theta, kind)[0]

        def inv(f, theta, initial=x):
            guess = initial.copy()
            for _ in range(12):
                val, m, _ = magnetic(guess, theta, kind)
                delta = np.linalg.solve(m, f - val)
                guess += delta
                if np.linalg.norm(delta) < 1e-13:
                    return guess
            raise ValueError("flux inverse failed")

        def fluxrhs(at, f, cmd=cmd, inv=inv):
            theta, wm = motion(at, rpm)
            cur = inv(f, theta)
            return cmd - R * cur + P * wm * np.array([f[1], -f[0]])

        fine = flux.copy()
        native = x.copy()
        for j in range(4):
            native = rk4(rhs, t + j * h / 4, native, h / 4)
        for j in range(8):
            fine = rk4(fluxrhs, t + j * h / 8, fine, h / 8)
        reference = inv(fine, motion(t + h, rpm)[0])
        maxflux = max(maxflux, float(np.max(np.abs(native - reference))))
        if kind == "linear":
            maxlinear = max(
                maxlinear,
                float(np.max(np.abs(rhs(t, x) - derivative(x, cmd, *motion(t, rpm), kind)))),
            )
        theta, _ = motion(t, rpm)
        _, m, g = magnetic(x, theta, kind)
        eps = 1e-5
        jac = np.column_stack(
            [
                (
                    magnetic(x + np.eye(2)[j] * eps, theta, kind)[0]
                    - magnetic(x - np.eye(2)[j] * eps, theta, kind)[0]
                )
                / (2 * eps)
                for j in range(2)
            ]
        )
        angular = (magnetic(x, theta + eps, kind)[0] - magnetic(x, theta - eps, kind)[0]) / (
            2 * eps
        )
        maxjac = max(maxjac, float(np.max(np.abs(m - jac))))
        maxang = max(maxang, float(np.max(np.abs(g - angular))))
        x = native
        rows.append(x.copy())
    return np.array(rows), np.array(u), maxflux, maxlinear, maxjac, maxang


def lagged(x, prev, u, theta, wm, h, kind, theta_factor=1):
    f, m, g = magnetic(x, theta, kind)
    z = x - prev
    w = P * wm
    d = (
        x[0]
        + h * (u[0] - R * x[0] - m[0, 1] * z[1] / h - g[0] * wm * theta_factor + w * f[1]) / m[0, 0]
    )
    fd = magnetic(np.array([d, x[1]]), theta, kind)[0][0]
    q = (
        x[1]
        + h * (u[1] - R * x[1] - m[1, 0] * z[0] / h - g[1] * wm * theta_factor - w * fd) / m[1, 1]
    )
    return np.array([d, q]), f, m, g, fd


def replay(pdf):
    fig = source_figures(pdf)
    cases = []
    max_model = max_linear = max_jac = max_ang = max_comp = max_sg = 0.0
    probes = 0
    for h in (0.0001, 0.0005):
        model = compile_blocks(h)
        for rpm in (150, 1500):
            for kind in ("linear", "extended"):
                true, u, a, b, c, diff_ang = true_trace(h, rpm, kind)
                max_model = max(max_model, a)
                max_linear = max(max_linear, b)
                max_jac = max(max_jac, c)
                max_ang = max(max_ang, diff_ang)
                theta = np.array([motion(k * h, rpm)[0] for k in range(len(true))])
                wm = np.array([motion(k * h, rpm)[1] for k in range(len(true))])
                for method in METHODS:
                    x = true[6].copy()
                    prev = true[5].copy()
                    errs = []
                    speederr = []
                    failed = False
                    for k in range(6, len(u)):
                        t = theta[k]
                        omega = wm[k]
                        window = theta[k - 6 : k + 1]
                        if method == "elute_sg":
                            omega = sg(window, h)
                        elif method == "elute_wrapped_sg":
                            omega = sg(np.mod(window, math.tau), h)
                        w = P * omega
                        speederr.append(omega - wm[k])
                        try:
                            if method == "vcs":
                                d = x[0] + h * (u[k, 0] - R * x[0] + w * L * x[1]) / L
                                y = np.array(
                                    [d, x[1] + h * (u[k, 1] - R * x[1] - w * (L * d + PSI)) / L]
                                )
                            elif method == "jacobian":
                                y = x + h * derivative(x, u[k], t, omega, kind)
                            else:
                                scope = (
                                    "linear"
                                    if kind == "linear"
                                    else "averaged"
                                    if method == "lute"
                                    else "extended"
                                )
                                factor = P if method == "elute_electrical_theta" else 1
                                y, f, m, g, fd = lagged(x, prev, u[k], t, omega, h, scope, factor)
                            if not np.all(np.isfinite(y)) or np.linalg.norm(y) > 15:
                                raise ValueError("current domain guard")
                            if k % 23 == 0 and method in (
                                "vcs",
                                "lute",
                                "elute",
                                "elute_electrical_theta",
                                "elute_sg",
                                "elute_wrapped_sg",
                            ):
                                if method == "vcs":
                                    f, m, g = magnetic(x, t, "linear")
                                    fd = PSI + L * y[0]
                                    factor = 1
                                vals = dict(
                                    d=x[0],
                                    q=x[1],
                                    ud=u[k, 0],
                                    uq=u[k, 1],
                                    w=w,
                                    wm=omega * factor,
                                    r=R,
                                    ld=L,
                                    lq=L,
                                    psi=PSI,
                                    m11=m[0, 0],
                                    m12=m[0, 1],
                                    m21=m[1, 0],
                                    m22=m[1, 1],
                                    dqprev=x[1] - prev[1],
                                    ddprev=x[0] - prev[0],
                                    gd=g[0],
                                    gq=g[1],
                                    fq=f[1],
                                    fdnew=fd,
                                    **{f"t{j}": float(v) for j, v in enumerate(window)},
                                )
                                out = model.step({n: float(v) for n, v in vals.items()})["outputs"]
                                ref = (
                                    np.array([out["dn"], out["qn"]])
                                    if method == "vcs"
                                    else np.array([out["dlag"], out["qlag"]])
                                )
                                max_comp = max(max_comp, float(np.max(np.abs(y - ref))))
                                max_sg = max(max_sg, abs(out["sg"] - sg(window, h)))
                                probes += 1
                        except ValueError:
                            failed = True
                            break
                        prev, x = x, y
                        errs.append(y - true[k + 1])
                    e = np.array(errs)
                    cases.append(
                        dict(
                            period_s=h,
                            rpm=rpm,
                            source_kind=kind,
                            method=method,
                            ticks=len(e),
                            rejected=failed,
                            vector_rmse_A=float(np.sqrt(np.mean(np.sum(e * e, axis=1))))
                            if len(e)
                            else None,
                            attempted_speed_samples=len(speederr),
                            speed_rms_rad_s=float(np.sqrt(np.mean(np.square(speederr))))
                            if speederr
                            else None,
                        )
                    )
    timing = []
    for h in (0.0001, 0.0005):
        # Exact quadratic fit on historical seven angles and noise gain comparison.
        z = np.arange(-6, 1) * h
        end_weights = np.linalg.pinv(np.column_stack([np.ones(7), z, z * z]))[1]
        center_weights = np.arange(-3, 4) / (28 * h)
        theta = 0.2 + 100 * z + 30 * z * z
        timing.append(
            dict(
                period_s=h,
                window_center_delay_s=3 * h,
                source_sg_rad_s=sg(theta, h),
                actual_center_rad_s=100 - 180 * h,
                endpoint_lsq_rad_s=float(end_weights @ theta),
                actual_endpoint_rad_s=100,
                sg_noise_gain_per_s=float(np.linalg.norm(center_weights)),
                endpoint_noise_gain_per_s=float(np.linalg.norm(end_weights)),
            )
        )
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_url=URL,
        source_note_sha256=TRANS_SHA,
        source_parameters=dict(
            R_PSO_ohm=R, L_PSO_H=L, psi_PSO_Wb=PSI, R_inverter_ohm=1.32, deadtime_us=3.91, C_nF=1.47
        ),
        assumed_pole_pairs=P,
        assumed_periods_s=[0.0001, 0.0005],
        source_figures=fig,
        source_table1=TABLE,
        native_unique_periods=4000,
        independent_flux_reference_max_A=max_model,
        native_linear_derivative_max_A_per_s=max_linear,
        independent_current_jacobian_max_H=max_jac,
        independent_angle_derivative_max_Wb_per_rad=max_ang,
        generated_probes=probes,
        generated_current_max_A=max_comp,
        generated_sg_max_rad_s=max_sg,
        timing=timing,
        cases=cases,
        source_original_lut=False,
        source_original_logs=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
        scope="Fixed-prescribed-speed synthetic magnetic map and held dq voltage; "
        "author original LUT, currents and controller unavailable.",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    a = p.parse_args()
    print(json.dumps(replay(a.pdf), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
