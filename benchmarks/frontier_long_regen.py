"""Long et al. measured DC-side regenerative-loss identifiability diagnostic."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.3390/wevj17110612"
DATASET = "10.5281/zenodo.24138712"
SOURCE = "https://mdpi-res.com/d_attachment/wevj/wevj-17-00612/article_deploy/wevj-17-00612.pdf"
PINS = {
    "paper.pdf": [1737842, "f9320c3304746afc9928d8496b02f91b844c29aa068bde0d4209c0e6db70df41"],
    "Supplementary_Materials.pdf": [
        5581141,
        "7c156a27e35342b7830d1a9363772e2f4b0f7c9ecd1c1fe49564db6fc414a7b3",
    ],
    "README.md": [12359, "8d094e243d4632373d354c1bd920f19b1c23a96e2c01414470d72917ab136b94"],
    "LICENSE.txt": [1293, "a4034fc7da942c08d8496e4f8bd8ac7d13b277a5e7c0d73f43d4c0992b9a80d8"],
    "Results.md": [44853, "d9284dd9a4d31b65f7fae5fbe5b37e9ff045cb07f72b8cf206a13db49eff1b0b"],
    "reproduce_results.py": [
        135111,
        "877b4b1319539ed64f2c361282cc0c7ecb919dd859d4527313de3e3b3c55b6ef",
    ],
    "QS260_load_test_report.csv": [
        2629,
        "f5e96b7d05b2946b5f26d5378e250542834390df678dfed9b8d96df3233d1eca",
    ],
    "bench_20kmh_test.csv": [
        7738,
        "436644a003dbbbe6cb607c1379211a7367985ebc75b2bbe3c7ee41f41ab4b68d",
    ],
    "bench_60kmh_event.csv": [
        2526,
        "64ada7a3ba906367266bea66caced19dbc2eb0ed2d4e3254ad6826423201bdba",
    ],
    "bench_WLTC.csv": [281098, "e556851b3360005f64df19e5b2e3e177b5b5aa035329dfc5dc8c014eb9527cb4"],
    "bench_CAN_event.csv": [
        7677,
        "38eac3f72959f1cb19108b07119c00197103fe99c81f0ac956377cc7d8c3472a",
    ],
    "open_circuit_EMF.csv": [
        265,
        "1d62d914a90a7858c6628f352807e0c7b46e850142722cb4dcdbc441fde59c9c",
    ],
    "bench_spindown_lifted.csv": [
        1911,
        "426c1aee42e64e9af3794629a504397a161840f968bc52b6f5577444851e209e",
    ],
}
POLES, RADIUS, MASS, ME = 16, 0.23, 160.0, 168.0
ROTOR_PSI, LQ, R_TOTAL, B_INV = 0.020391, 100e-6, 0.011, 0.276
P0 = 70.0
BENCH_ME = 39.9 / 0.5**2 + 0.2 / RADIUS**2
TEXT = (
    "Long et al. DOI 10.3390/wevj17110612 Eq2-3 in signed dq machine variables. "
    "ed=-we*Lq*iqm, eq=we*psi; isd=ed/Rc, isq=iqm+eq/Rc; "
    "PFe=1.5*(ed^2+eq^2)/Rc; PCu=1.5*R*(isd^2+isq^2); "
    "Psw=binv*abs(isq) per supplement implementation; adapter provides sign of isq, "
    "in scope of source loss branch, P0 plus mechanical drag external."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_bytes(root):
    root = Path(root)
    out = {}
    for name, (size, digest) in PINS.items():
        path = root / name
        if not path.is_file() or path.is_symlink() or path.resolve() != root.resolve() / name:
            raise ValueError(f"wrong source identity: {name}")
        with path.open("rb") as f:
            data = f.read(size + 1)
        if len(data) != size or sha(data) != digest:
            raise ValueError(f"wrong source identity: {name}")
        out[name] = data
    return out


def csv_data(raw, name, fields):
    import numpy as np

    d = np.genfromtxt(io.BytesIO(raw[name]), delimiter=",", names=True)
    if tuple(d.dtype.names) != tuple(fields) or len(d) < 2:
        raise ValueError(f"wrong data columns: {name}")
    if not all(np.all(np.isfinite(d[k])) for k in fields):
        raise ValueError(f"nonfinite data: {name}")
    return d


def emf(data):
    import numpy as np

    if len(data) != 15 or sorted(set(data["mark"])) != list(range(1, 6)):
        raise ValueError("wrong EMF marks")
    grouped = []
    for mark in range(1, 6):
        r = data[data["mark"] == mark]
        if sorted(r["reading"]) != [1, 2, 3]:
            raise ValueError("wrong EMF readings")
        grouped.append((r["n_rpm"].mean() * math.pi / 30, r["U_LL_rms_V"].mean()))
    w, v = np.asarray(grouped).T
    slope = float(w @ v / (w @ w))
    kt = slope / math.sqrt(2 / 3)
    psi = kt / (1.5 * POLES)
    return dict(
        readings=15,
        marks=5,
        slope_V_per_rad_s=slope,
        kt_Nm_per_A=kt,
        psi_Wb=psi,
        intercept_fit_V=float(np.polyfit(w, v, 1)[1]),
        wrong_line_rms_as_phase_peak_kt=slope,
    )


def report_arrays(data):
    import numpy as np

    if len(data) != 57 or list(data["row"]) != list(range(1, 58)):
        raise ValueError("wrong manufacturer report rows")
    wm = data["n_rpm"] * math.pi / 30
    y = data["U_V"] * data["I_A"] - data["T_Nm"] * wm
    checks = dict(
        rows=57,
        max_pin_arithmetic_W=float(np.max(np.abs(data["U_V"] * data["I_A"] - data["P_in_W"]))),
        max_pout_arithmetic_W=float(np.max(np.abs(data["T_Nm"] * wm - data["P_out_W"]))),
    )
    s = data[5:30]
    return s, wm[5:30], y[5:30], checks


def machine_parts(omega_e, iqm, psi, L, resistance, conductance, binv):
    ed = -omega_e * L * iqm
    eq = omega_e * psi
    id_ = ed * conductance
    iq = iqm + eq * conductance
    return (
        1.5 * conductance * (ed**2 + eq**2),
        1.5 * resistance * (id_**2 + iq**2),
        binv * abs(iq),
    )


def motoring_prediction(s, wm, x, p0, drag=True):
    import numpy as np

    c, g, b = map(float, x)
    i = (s["T_Nm"] + c * int(drag)) / (1.5 * POLES * ROTOR_PSI)
    we = POLES * wm
    ed = -we * LQ * i
    eq = we * ROTOR_PSI
    line = np.hypot(ed * g, i + eq * g)
    return p0 + c * wm + 1.5 * g * (ed**2 + eq**2) + 1.5 * R_TOTAL * line**2 + b * line


def fit(s, wm, y, p0, drag=True):
    import numpy as np
    from scipy.optimize import nnls

    c, g = 0.0, 1 / 14
    for k in range(400):
        i = (s["T_Nm"] + c * int(drag)) / (1.5 * POLES * ROTOR_PSI)
        we = POLES * wm
        ed = -we * LQ * i
        eq = we * ROTOR_PSI
        line = np.hypot(ed * g, i + eq * g)
        basis = np.column_stack((wm, 1.5 * (ed**2 + eq**2), line))
        new = nnls(basis, y - p0 - 1.5 * R_TOTAL * line**2)[0]
        if abs(new[0] - c) < 1e-8 and abs(new[1] - g) < 1e-10:
            resid = y - motoring_prediction(s, wm, new, p0, drag)
            covariance = (resid @ resid) / (len(y) - 3) * np.linalg.inv(basis.T @ basis)
            cor = covariance[0, 1] / math.sqrt(covariance[0, 0] * covariance[1, 1])
            return new, float(np.sqrt(np.mean(resid**2))), float(cor), k + 1
        c, g = 0.5 * c + 0.5 * new[0], 0.5 * g + 0.5 * new[1]
    raise ValueError("source iteration did not converge")


def fit_report(s, wm, y):
    import numpy as np
    from scipy.optimize import least_squares

    x, rmse, cor, n = fit(s, wm, y, P0)
    direct = least_squares(
        lambda z: motoring_prediction(s, wm, z, P0) - y,
        [2.7, 1 / 11.4, 0.023],
        bounds=(0, np.inf),
        x_scale=[3, 0.1, 0.1],
    )
    alt, armse, _, _ = fit(s, wm, y, P0, False)
    q = s["T_Nm"] / (1.5 * POLES * ROTOR_PSI)
    comparison = {}
    for k, i in (("shaft_torque_current", q), ("dc_current", s["I_A"])):
        z = np.column_stack((np.ones(len(i)), i, i * i))
        err = y - z @ np.linalg.lstsq(z, y, rcond=None)[0]
        comparison[k] = float(np.sqrt(np.mean(err**2)))
    return x, dict(
        rows=25,
        drag_Nm=float(x[0]),
        Rc_ohm=1 / float(x[1]),
        b_W_per_A=float(x[2]),
        rmse_W=rmse,
        iteration_count=n,
        linearized_correlation=cor,
        direct_nonlinear=dict(
            drag_Nm=float(direct.x[0]),
            Rc_ohm=1 / float(direct.x[1]),
            b_W_per_A=float(direct.x[2]),
            rmse_W=float(np.sqrt(np.mean(direct.fun**2))),
        ),
        no_shaft_drag_current_alternative=dict(
            drag_Nm=float(alt[0]), Rc_ohm=1 / float(alt[1]), b_W_per_A=float(alt[2]), rmse_W=armse
        ),
        quadratic_rmse_W=comparison,
    )


def coast(wltc, can):
    import numpy as np

    mask = (np.abs(wltc["I_b_A"]) <= 0.3) & (wltc["v_kmh"] > 4.798)
    idx = np.flatnonzero(mask)
    groups = np.split(idx, np.where(np.diff(idx) != 1)[0] + 1)
    points = []

    def segment(d, i):
        t = d["t_s"][i]
        v = d["v_kmh"][i] / 3.6
        return float(v.mean() / RADIUS), float(-BENCH_ME * np.polyfit(t, v, 1)[0])

    for i in groups:
        if len(i) and wltc["t_s"][i[-1]] - wltc["t_s"][i[0]] >= 1.5:
            points.append(segment(wltc, i))
    points.append(segment(can, (can["t_s"] >= 9.2) & (can["t_s"] <= 14.2)))
    if len(points) != 9:
        raise ValueError("wrong coast-down segment count")
    w, f = np.asarray(points).T
    b, a = np.polyfit(w, f, 1)
    return dict(
        segments=9,
        intercept_N=float(a),
        slope_Ns_per_rad=float(b),
        rmse_N=float(np.sqrt(np.mean((f - (a + b * w)) ** 2))),
        constant_only_rmse_N=float(np.std(f)),
    )


def spin_down(data):
    import numpy as np
    from scipy.optimize import least_squares

    ratios = []
    points = 0
    maxerr = 0.0
    for name in data.dtype.names[1:]:
        mask = data[name] > 50
        t = data["t_s"][mask].copy()
        t -= t[0]
        w = data[name][mask] * math.pi / 30
        points += len(w)

        def residual(z, w=w, t=t):
            a, b = z
            return (w[0] + a / b) * np.exp(-b * t) - a / b - w

        sol = least_squares(residual, [13, 0.08], bounds=([1, 1e-6], [100, 1]))
        ratios.append(float(sol.x[0] / sol.x[1]))
        maxerr = max(maxerr, float(np.sqrt(np.mean(sol.fun**2)) * 30 / math.pi))
    return dict(
        runs=5,
        points=points,
        ratio_rad_s=float(np.mean(ratios)),
        ratio_sd_rad_s=float(np.std(ratios, ddof=1)),
        run_ratios_rad_s=ratios,
        max_fit_rmse_rpm=maxerr,
    )


def bench_constraints(s, wm, y, t20, t60, co):
    import numpy as np
    from scipy.optimize import brentq

    f0, sb = co["intercept_N"], co["slope_Ns_per_rad"]
    kt = 1.5 * POLES * ROTOR_PSI
    m = (t20["t_s"] >= 11.5) & (t20["t_s"] <= 15.0)
    a20 = -float(np.polyfit(t20["t_s"][m], t20["v_kmh"][m] / 3.6, 1)[0])
    m = (t60["t_s"] > 30) & (t60["v_kmh"] >= 3.84) & (t60["v_kmh"] <= 13.92)
    a60 = -float(np.polyfit(t60["t_s"][m], t60["v_kmh"][m] / 3.6, 1)[0])
    idx20 = np.flatnonzero((t20["t_s"] >= 11) & (t20["t_s"] <= 16.5) & (t20["I_b_A"] <= 0.2))[0]
    idx60 = np.flatnonzero((t60["t_s"] >= 30) & (t60["I_b_A"] <= 0.2))[0]

    def pdc(v, a, p0, restore=True):
        g = float(fit(s, wm, y, p0)[0][1])
        w = v / RADIUS
        ke = 1.5 * POLES**2 * ROTOR_PSI**2 * g
        te = RADIUS * (BENCH_ME * a - f0 - sb * w) + (ke * w if restore else 0)
        return (
            te * w - p0 - sum(machine_parts(POLES * w, -te / kt, ROTOR_PSI, LQ, R_TOTAL, g, B_INV))
        )

    cuts = []
    for data, i, a in ((t20, idx20, a20), (t60, idx60, a60)):
        vk = float(data["v_kmh"][i])
        v = vk / 3.6
        p = brentq(lambda z, v=v, a=a: pdc(v, a, z), 0, 300)
        changes = [
            brentq(lambda z, vk=vk, dv=dv, a=a: pdc((vk + dv) / 3.6, a, z), 0, 300) - p
            for dv in (-0.5, 0.5)
        ]
        cuts.append(
            dict(
                source_speed_kmh=vk,
                source_t_s=float(data["t_s"][i]),
                deceleration_m_s2=a,
                p0_W=p,
                p0_with_speed_offset_delta_W=changes,
                locked_pdc_W=pdc(v, a, P0),
                double_count_negative_pdc_W=pdc(v, a, P0, False),
            )
        )
    h = (t20["t_s"] >= 8.8) & (t20["t_s"] <= 10.4)
    v = float(t20["v_kmh"][h].mean() / 3.6)
    u = float(t20["U_V"][h].mean())
    ib = -float(t20["I_b_A"][h].mean())

    def hold(z):
        g = float(fit(s, wm, y, z)[0][1])
        w = v / RADIUS
        te = (f0 + sb * w) * RADIUS - 1.5 * POLES**2 * ROTOR_PSI**2 * g * w
        return (
            te * w + z + sum(machine_parts(POLES * w, te / kt, ROTOR_PSI, LQ, R_TOTAL, g, B_INV))
        ) / u - ib

    p = brentq(hold, 0, 300)
    return dict(
        cutoffs=cuts,
        constant_speed_p0_W=p,
        mean_p0_W=float(np.mean([r["p0_W"] for r in cuts] + [p])),
        locked_p0_W=P0,
        constant_speed_current_A=ib,
    )


def coefficient_map(psi, inductance, r, g, b, c):
    if not all(math.isfinite(x) and x > 0 for x in (psi, inductance, r, g, b, c)):
        raise ValueError("outside positive source parameter domain")
    k = ME * RADIUS / (1.5 * POLES * psi)
    q = POLES / RADIUS
    return (
        1.5 * q * q * psi * psi * g * (1 + r * g),
        1.5 * q * q * inductance * inductance * k * k * g * (1 + r * g),
        1.5 * r * k * k,
        b * k,
        3 * r * k * q * psi * g,
        b * q * psi * g,
        c / RADIUS,
    )


def structural(g, c):
    import numpy as np

    par = np.array([ROTOR_PSI, LQ, R_TOTAL, g, B_INV])
    base = np.asarray(coefficient_map(*par, c))
    eps = 1e-5
    jac = np.column_stack(
        [
            (
                np.log(coefficient_map(*(par * np.exp(eps * v)), c)[:6])
                - np.log(coefficient_map(*(par * np.exp(-eps * v)), c)[:6])
            )
            / (2 * eps)
            for v in np.eye(5)
        ]
    )
    # g=1/Rc, so exponent is -2 (not +2).
    vec = np.array([1, 2, 2, -2, 1])
    errors = {}
    for scale in (0.5, 0.8, 0.9, 1.1, 1.2, 2):
        z = np.asarray(coefficient_map(*(par * scale ** vec.astype(float)), c))
        errors[str(scale)] = float(np.max(np.abs(z - base)))
    sv = np.linalg.svd(jac, compute_uv=False)
    wrong = np.asarray(coefficient_map(*(par * 1.2 ** np.array([1.0, 2.0, 2.0, 2.0, 1.0])), c))
    return dict(
        coefficients=base.tolist(),
        singular_values=sv.tolist(),
        rank=int(np.sum(sv > 1e-7)),
        null_direction_residual=float(np.max(np.abs(jac @ vec))),
        family_max_abs=errors,
        wrong_conductance_scaling_max_abs=float(np.max(np.abs(wrong - base))),
    )


def compile_machine(psi, inductance, r, g, b):
    digest = sha(TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    equations = (
        ("ed", "-we*l*iqm", "V"),
        ("eq", "we*psi", "V"),
        ("isd", "ed*g", "A"),
        ("isq", "iqm+eq*g", "A"),
        ("pfe", "1.5*g*(ed**2+eq**2)", "V*A"),
        ("pcu", "1.5*r*(isd**2+isq**2)", "V*A"),
        ("psw", "b*sign*isq", "V*A"),
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="long-machine-loss-branch",
            period_s=1.0,
            source_sha256=digest,
            assumptions=[
                "Static loss map; artificial period is evaluator only, not sampling clock.",
                "Sign port equals sign of line q current; adapter must confirm.",
            ],
            inputs=dict(we="1/s", iqm="A", sign="1"),
            states={},
            updates={},
            parameters={
                k: dict(value=x, unit=u)
                for k, x, u in (
                    ("psi", psi, "V*s"),
                    ("l", inductance, "V*s/A"),
                    ("r", r, "V/A"),
                    ("g", g, "A/V"),
                    ("b", b, "V"),
                )
            },
            equations=[dict(name=n, expr=e, unit=u, anchor=anchor) for n, e, u in equations],
            outputs=dict(pfe="pfe", pcu="pcu", psw="psw"),
        ),
        src,
    )


def branch_sign(we, iqm, psi, g):
    if not all(math.isfinite(x) for x in (we, iqm, psi, g)) or psi <= 0 or g <= 0:
        raise ValueError("invalid machine branch domain")
    return 1.0 if iqm + we * psi * g >= 0 else -1.0


def surfaces(g, c):
    import numpy as np

    from oeal.models.pmsm import MotorParameters, PMSMState, electromagnetic_torque

    p = compile_machine(ROTOR_PSI, LQ, R_TOTAL, g, B_INV)
    A, B, C, D, E, F, G = coefficient_map(ROTOR_PSI, LQ, R_TOTAL, g, B_INV, c)
    k = ME * RADIUS / (1.5 * POLES * ROTOR_PSI)
    motor = MotorParameters(0.01, LQ, LQ, ROTOR_PSI, POLES, 0.2)
    err = 0.0
    maperr = 0.0
    nativeerr = 0.0
    probes = 0
    table = []
    invalid = {str(a): 0 for a in (0.3, 0.4, 0.45)}

    def delta(v, a):
        return a - (0.015 * MASS * 9.81 + 0.1529 * v * v) / ME - c / (ME * RADIUS)

    for vk in range(15, 61):
        v = vk / 3.6
        we = POLES * v / RADIUS
        for a in np.linspace(0.5, 3, 26):
            d = delta(v, float(a))
            i = k * d
            for sigma in (-1, 1):
                q = sigma * i
                sign = branch_sign(we, q, ROTOR_PSI, g)
                out = p.step(dict(we=we, iqm=q, sign=sign))["outputs"]
                machine = sum(machine_parts(we, q, ROTOR_PSI, LQ, R_TOTAL, g, B_INV))
                compiled = sum(out.values())
                err = max(err, abs(machine - compiled))
                pp = P0 + c * v / RADIUS + machine
                poly = (
                    P0
                    + G * v
                    + A * v * v
                    + B * v * v * d * d
                    + C * d * d
                    + D * d
                    + sigma * (E * v * d + F * v)
                )
                maperr = max(maperr, abs(pp - poly))
                tq = electromagnetic_torque(PMSMState(0, q), motor)
                nativeerr = max(nativeerr, abs(tq - sigma * ME * RADIUS * d))
                probes += 1
                if vk in (15, 30, 60) and any(abs(a - x) < 1e-10 for x in (0.5, 1.5, 3)):
                    item = dict(speed_kmh=vk, deceleration_m_s2=float(a), sigma=sigma, loss_W=pp)
                    if sigma == 1:
                        q_shifted = k * (d + 2 * c / (ME * RADIUS))
                        item["source_motoring_with_drag_shift_W"] = (
                            P0
                            + c * v / RADIUS
                            + sum(machine_parts(we, q_shifted, ROTOR_PSI, LQ, R_TOTAL, g, B_INV))
                        )
                    table.append(item)
        # Outside declared deceleration range: count when switching sign branch fails
        # at each speed for each fixed a, plus in sweep up to that a is not fabricated.
        for aa in (0.3, 0.4, 0.45):
            invalid[str(aa)] += int(k * delta(v, aa) - we * ROTOR_PSI * g < 0)
    return dict(
        declared_points=probes,
        compiled_machine_max_abs_W=err,
        expanded_polynomial_max_abs_W=maperr,
        native_magnetizing_torque_max_abs_Nm=nativeerr,
        outside_domain_fixed_deceleration_sign_failures=invalid,
        outside_domain_speeds_per_row=46,
        model_sha=document_hash(p.description),
        table=table,
    )


def replay(root):
    raw = source_bytes(root)
    report = csv_data(
        raw,
        "QS260_load_test_report.csv",
        ("row", "U_V", "I_A", "P_in_W", "T_Nm", "n_rpm", "P_out_W", "eta_percent"),
    )
    em = csv_data(raw, "open_circuit_EMF.csv", ("mark", "reading", "n_rpm", "U_LL_rms_V"))
    spin = csv_data(
        raw, "bench_spindown_lifted.csv", ("t_s", "n1_rpm", "n2_rpm", "n3_rpm", "n4_rpm", "n5_rpm")
    )
    wl = csv_data(raw, "bench_WLTC.csv", ("t_s", "v_kmh", "I_b_A"))
    can = csv_data(raw, "bench_CAN_event.csv", ("t_s", "v_kmh", "i_phaseU_A"))
    t20 = csv_data(
        raw, "bench_20kmh_test.csv", ("t_s", "v_kmh", "U_V", "I_b_A", "I_ctrl_A", "i_phaseU_A")
    )
    t60 = csv_data(raw, "bench_60kmh_event.csv", ("t_s", "v_kmh", "U_V", "I_b_A"))
    s, wm, y, checks = report_arrays(report)
    x, fr = fit_report(s, wm, y)
    c, g, _ = map(float, x)
    co = coast(wl, can)
    sd = spin_down(spin)
    return dict(
        doi=DOI,
        dataset=DATASET,
        deposit_version=5,
        source=SOURCE,
        asset_sha256={n: v[1] for n, v in PINS.items()},
        emf=emf(em),
        report_checks=checks,
        fitting=fr,
        coast=co,
        independent_lifted_spin_down=sd,
        fitted_drag_ratio_rad_s=c / (1.5 * POLES**2 * ROTOR_PSI**2 * g),
        bench_constant_loss=bench_constraints(s, wm, y, t20, t60, co),
        structural=structural(g, c),
        scoped_surface=surfaces(g, c),
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
        scope="Original source measured stationary loss identification and bench constraints; "
        "native algebra/torque checks, not drive closed loop or independent hardware.",
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    args = p.parse_args(argv)
    print(json.dumps(replay(args.source_root), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
