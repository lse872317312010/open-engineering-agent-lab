"""Lin hybrid ADRC rotor-flux observer: conditional split/epoch audit."""

import argparse
import hashlib
import json
import math
from types import SimpleNamespace

import numpy as np

from benchmarks.frontier_wen_rls import _exp
from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.models.pmsm import MotorParameters
from oeal.paper_source import verify_source
from oeal.transforms import inverse_park

DOI = "10.1038/s41598-026-41212-z"
URL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC13049048/"
R, L, P, TS = 0.00703, 0.000204, 2, 0.00025
PSI = 0.05  # illustrative; no actual PM flux in Table 2
W0, WC = 800.0, 80.0  # reported bandwidths; candidate bandwidth mapping below
B1, B2, KP = 2 * W0, W0**2, WC
TEXT = (
    "Lin et al. Sci Rep 16:11269, DOI 10.1038/s41598-026-41212-z, indexed source notes.\n"
    "Table 2: R=.00703 ohm, Ld=Lq=.204 mH, p=2, sample 4 kHz.\n"
    "Eq7,13,30: e=z1-mag; vc=(kp*(ref-z1)-z2)/b0; ca=vc*fa/mag; cb=vc*fb/mag; "
    "dz1=z2-beta1*e+b0*vc; dz2=-beta2*e.\n"
    "Eq29: dfa=ts*(ua-r*ia)-l*dia; dfb=ts*(ub-r*ib)-l*dib.\n"
    "Eq24–26 full simultaneous RK4; Eq29–32 add linear increment to nonlinear-only RK4 increment.\n"
)
TRANS_SHA = "9ca15f4580762730abddd38a25ad29f8a0afea30a81a4f9fb1269a20a9a1287f"
SOURCE_BOUNDARIES = [
    ["PI Euler", 7000, 17],
    ["PI Tustin", 8000, 15],
    ["PI RK4", 20000, 6],
    ["PI HY", 20000, 6],
    ["ADRC HY", ">20000", 6],
]
SOURCE_OPERATIONS = {"ADRC RK4": [60, 100, 20, 4, 4], "ADRC HY": [58, 70, 12, 4, 4]}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compile_primitives():
    h = sha(TEXT.encode())
    if h != TRANS_SHA:
        raise ValueError("source note digest differs")
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=h,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )

    def anchor(p):
        s = TEXT.index(p)
        e = TEXT.index("\n", s)
        return dict(page=1, start=s, end=e, sha256=sha(TEXT[s:e].encode()))

    wb = "V*s"
    hn = "V*s/A"
    eq = []
    for n, u, x in [
        ("e", wb, "z1-mag"),
        ("vc", "V", "(kp*(ref-z1)-z2)/b0"),
        ("ca", "V", "vc*fa/mag"),
        ("cb", "V", "vc*fb/mag"),
        ("dz1", "V", "z2-beta1*e+b0*vc"),
        ("dz2", "V/s", "-beta2*e"),
    ]:
        eq.append(dict(name=n, unit=u, expr=x, anchor=anchor("Eq7")))
    for n, x in [("dfa", "ts*(ua-r*ia)-l*dia"), ("dfb", "ts*(ub-r*ib)-l*dib")]:
        eq.append(dict(name=n, unit=wb, expr=x, anchor=anchor("Eq29")))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="lin-hybrid-primitives",
            period_s=TS,
            source_sha256=h,
            assumptions=[
                "Magnitude supplied from independently checked hypot; nonzero flux and b0.",
                "Source bandwidth candidate; source PM flux and command/measurement epoch unknown.",
            ],
            inputs={
                "fa": wb,
                "fb": wb,
                "mag": wb,
                "z1": wb,
                "z2": "V",
                "ref": wb,
                "b0": "1",
                "kp": "1/s",
                "beta1": "1/s",
                "beta2": "1/s/s",
                "ua": "V",
                "ub": "V",
                "ia": "A",
                "ib": "A",
                "dia": "A",
                "dib": "A",
                "ts": "s",
                "r": "V/A",
                "l": hn,
            },
            parameters={},
            states={},
            equations=eq,
            outputs={n: n for n in ("ca", "cb", "dz1", "dz2", "dfa", "dfb")},
            updates={},
        ),
        src,
    )


def nonlinear(x, b0=1.0, ref=PSI):
    mag = math.hypot(*x[:2])
    z1, z2 = x[2:]
    if mag < 1e-9 or not np.all(np.isfinite(x)) or not math.isfinite(b0) or b0 <= 0:
        raise ValueError("singular flux/gain or nonfinite observer state")
    vc = (KP * (ref - z1) - z2) / b0
    e = z1 - mag
    return np.r_[vc * x[:2] / mag, z2 - B1 * e + b0 * vc, -B2 * e]


def rk4(func, x, h):
    k1 = func(x)
    k2 = func(x + h * k1 / 2)
    k3 = func(x + h * k2 / 2)
    k4 = func(x + h * k3)
    return x + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6


def update(x, a, h, method, prior=None, b0=1.0, ref=PSI):
    def f(y):
        return nonlinear(y, b0, ref) + a

    if method == "hy":
        return rk4(lambda y: nonlinear(y, b0, ref), x, h) + h * a
    if method == "full":
        return rk4(f, x, h)
    if method == "euler":
        return x + h * f(x)
    if method == "prior_derivative_average":
        return x + h * (f(x) + (f(x) if prior is None else prior)) / 2
    if method == "fine":
        # Independent explicit midpoint integrator, 64 substeps, held external port.
        for _ in range(64):
            x = x + h / 64 * f(x + h / 128 * f(x))
        return x
    raise ValueError("unknown integration branch")


def trace(rpm, mode, n=240):
    w = rpm * math.tau * P / 60
    motor = MotorParameters(R, L, L, PSI, P, 0.001)
    # Exact independent stationary alpha-beta state/known rotating PM flux and held u.
    a = np.array(
        [
            [-R / L, 0, 0, w / L, 1 / L, 0],
            [0, -R / L, -w / L, 0, 0, 1 / L],
            [0, 0, 0, -w, 0, 0],
            [0, 0, w, 0, 0, 0],
            [0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0],
        ],
        float,
    )
    ex = _exp(a * TS)
    i = np.empty((n + 1, 2))
    flux = np.empty_like(i)
    u = np.empty((n, 2))
    dq = np.array([0.0, 70.0])
    i[0] = dq
    flux[0] = [PSI, 0.0]
    error = error16 = 0.0
    case = SimpleNamespace(w=w, h=TS)
    for k in range(n):
        angle = w * (k + 1) * TS
        target = (
            np.array([0.0, 70.0])
            if mode == "steady"
            else np.array([15 * math.sin(0.11 * k), 70 + 25 * math.cos(0.17 * k)])
        )
        desired = np.array(inverse_park(*target, angle))
        u[k] = np.linalg.solve(ex[:2, 4:6], desired - ex[:2, :2] @ i[k] - ex[:2, 2:4] @ flux[k])
        exact = ex @ np.r_[i[k], flux[k], u[k]]
        native = advance_electrical(case, motor, dq, k * TS, *u[k], 8)
        native16 = advance_electrical(case, motor, dq, k * TS, *u[k], 16)
        error16 = max(
            error16, float(np.max(np.abs(np.array(inverse_park(*native16, angle)) - exact[:2])))
        )
        i[k + 1] = inverse_park(*native, angle)
        dq = native
        flux[k + 1] = [PSI * math.cos(angle), PSI * math.sin(angle)]
        error = max(error, float(np.max(np.abs(i[k + 1] - exact[:2]))))
    return i, flux, u, error, error16


def angle_error(x, y):
    return math.degrees(math.atan2(x[1] * y[0] - x[0] * y[1], x[0] * y[0] + x[1] * y[1]))


def replay():
    compiler = compile_primitives()
    cases = []
    max_comp_flux = max_comp_z2 = max_native = max_native16 = 0.0
    checks = 0
    # Cross-term local convergence independent of current/voltage timing, known held a.
    x = np.array([0.04, 0.02, 0.055, 2.0])
    a = np.array([20.0, 100.0, 0.0, 0.0])
    cross = []
    for h in (TS, TS / 2, TS / 4, TS / 8):
        jac = np.column_stack(
            [
                (nonlinear(x + np.eye(4)[j] * 1e-7) - nonlinear(x - np.eye(4)[j] * 1e-7)) / (2e-7)
                for j in range(4)
            ]
        )
        hy = update(x, a, h, "hy")
        full = update(x, a, h, "full")
        fine = update(x, a, h, "fine")
        d = full - hy
        lead = 0.5 * h * h * jac @ a
        # Compare flux error separately from z2 (V), don't mix units in norm.
        cross.append(
            dict(
                h_s=h,
                flux_full_hy_Wb=float(np.linalg.norm(d[:2])),
                flux_hy_fine_Wb=float(np.linalg.norm((hy - fine)[:2])),
                flux_full_fine_Wb=float(np.linalg.norm((full - fine)[:2])),
                flux_cross_term_residual_Wb=float(np.linalg.norm((d - lead)[:2])),
                z2_full_hy_V=float(d[3]),
                z2_leading_V=float(lead[3]),
            )
        )
    for rpm in (7000, 8000, 20000):
        for mode in ("steady", "rich"):
            i, flux, u, e, e16 = trace(rpm, mode)
            max_native = max(max_native, e)
            max_native16 = max(max_native16, e16)
            for port in (
                "paired_end_current",
                "literal_next_voltage",
                "oracle_flux_increment",
                "paired_double_RL",
            ):
                for method in ("hy", "full", "euler", "prior_derivative_average"):
                    x = np.r_[flux[0], PSI, 0.0]
                    previous = None
                    errors = []
                    shifted = []
                    magerr = []
                    fineerrs = []
                    failed = False
                    for k in range(len(u) - 1):
                        voltage = u[k + 1] if port == "literal_next_voltage" else u[k]
                        r, inductance = (2 * R, 2 * L) if port == "paired_double_RL" else (R, L)
                        linear = TS * (voltage - r * i[k + 1]) - inductance * (i[k + 1] - i[k])
                        if port == "oracle_flux_increment":
                            linear = flux[k + 1] - flux[k]
                        a = np.r_[linear / TS, 0.0, 0.0]
                        if k % 17 == 0 and port != "oracle_flux_increment":
                            g = nonlinear(x)
                            vals = dict(
                                fa=x[0],
                                fb=x[1],
                                mag=math.hypot(*x[:2]),
                                z1=x[2],
                                z2=x[3],
                                ref=PSI,
                                b0=1.0,
                                kp=KP,
                                beta1=B1,
                                beta2=B2,
                                ua=voltage[0],
                                ub=voltage[1],
                                ia=i[k + 1, 0],
                                ib=i[k + 1, 1],
                                dia=i[k + 1, 0] - i[k, 0],
                                dib=i[k + 1, 1] - i[k, 1],
                                ts=TS,
                                r=r,
                                l=inductance,
                            )
                            o = compiler.step({j: float(v) for j, v in vals.items()})["outputs"]
                            # Separate units by comparing after dt; z2 remains voltage.
                            diff = np.r_[
                                TS * (np.array([o["ca"], o["cb"], o["dz1"]]) - g[:3]),
                                np.array([o["dfa"], o["dfb"]]) - linear,
                            ]
                            max_comp_flux = max(max_comp_flux, float(np.max(np.abs(diff))))
                            max_comp_z2 = max(max_comp_z2, abs(TS * (o["dz2"] - g[3])))
                            checks += 1
                        try:
                            if method in ("hy", "full") and k % 17 == 0:
                                fine = update(x, a, TS, "fine")
                                trial = update(x, a, TS, method)
                                fineerrs.append(float(np.linalg.norm((fine - trial)[:2])))
                            y = update(x, a, TS, method, previous)
                            previous = nonlinear(x) + a
                            if (
                                not np.all(np.isfinite(y))
                                or np.linalg.norm(y[:2]) > 10
                                or abs(y[3]) > 1e5
                            ):
                                raise ValueError("observer guard")
                        except ValueError:
                            failed = True
                            break
                        x = y
                        errors.append(angle_error(x[:2], flux[k + 1]))
                        shifted.append(angle_error(x[:2], flux[k + 2]))
                        magerr.append(np.linalg.norm(x[:2]) - PSI)
                    cases.append(
                        dict(
                            rpm=rpm,
                            excitation=mode,
                            port=port,
                            method=method,
                            ticks=len(errors),
                            rejected=failed,
                            angle_rms_deg=float(np.sqrt(np.mean(np.square(errors))))
                            if errors
                            else None,
                            angle_terminal_deg=errors[-1] if errors else None,
                            one_tick_later_label_angle_rms_deg=float(
                                np.sqrt(np.mean(np.square(shifted)))
                            )
                            if shifted
                            else None,
                            magnitude_rms_Wb=float(np.sqrt(np.mean(np.square(magerr))))
                            if magerr
                            else None,
                            held_port_local_fine_flux_max_Wb=max(fineerrs, default=None),
                        )
                    )
    return dict(
        doi=DOI,
        source_url=URL,
        source_note_sha256=TRANS_SHA,
        source_pdf_bytes=False,
        original_data=False,
        original_data_gate="Commercial confidentiality/NDA; no author outreach.",
        source_parameters=dict(
            R_ohm=R,
            L_H=L,
            p=P,
            period_s=TS,
            observer_bandwidth_rad_s=W0,
            controller_bandwidth_rad_s=WC,
        ),
        assumed_parameters=dict(psi_Wb=PSI, b0=1, beta1=B1, beta2=B2, Kp=KP),
        source_table3=SOURCE_BOUNDARIES,
        source_table1=SOURCE_OPERATIONS,
        source_adrc_mul_reduction_percent=30,
        source_adrc_unweighted_operation_reduction_percent=100
        * (1 - sum(SOURCE_OPERATIONS["ADRC HY"]) / sum(SOURCE_OPERATIONS["ADRC RK4"])),
        source_measured_execution_us=18.5,
        native_unique_periods=1440,
        native_exact_max_A=max_native,
        native16_exact_max_A=max_native16,
        generated_probes=checks,
        compiled_flux_increment_max_abs_Wb=max_comp_flux,
        compiled_z2_increment_max_abs_V=max_comp_z2,
        cross_term=cross,
        cases=cases,
        scope="Exogenous fixed-speed native electrical trace; "
        "observer only, no original feedback or hardware.",
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
