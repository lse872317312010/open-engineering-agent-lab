"""Source-scoped Lisiński fast-gradient epoch and PVVS current-selection audit."""

import argparse
import hashlib
import json
import math
from functools import partial
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.2478/pead-2026-0032"
SOURCE = "https://www.ped.pwr.edu.pl/pdf-241449-150167?filename=Performance-Analysis-of-P.pdf"
PDF_SHA = "fa09f6e63b82cd59c5b09880145f0c473f99b3f9e667d9557cd9636279e3d4af"
PDF_SIZE = 14562312
DT, R, L, FLUX, P, KT, B, KP = 1e-4, 1.05, 0.0127, 0.2544, 3, 1.14, 0.014, 100.0
JS = (0.0072, 0.0177, 0.0313)
W = (540.3114, 910.3603, 95353.0, 1e12)
WU = 0.5177
WH = (1.0046, 8.8582e7)
WIQ = 0.0333
TEXT = (
    "Lisiński and Tarczewski, Eq 3 forward Euler: d_current step = dt*(vd-R*id"
    "+p*w*Ls*iq)/Ls; q_current = dt*(vq-R*iq-p*w*(Ls*id+flux))/Ls;"
    " velocity step = dt*(Kt*iq-B*w-load)/J; angle step = dt*w."
    " Physical voltage vd=Kp*ud, vq=Kp*uq when u is normalized."
    " Table 4: Kt=1.14 is rounded vs Eq 2 Kt=1.5*p*flux=1.1448."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(path):
    p = Path(path).absolute()
    if (
        p.resolve() != p
        or not p.is_file()
        or p.stat().st_size != PDF_SIZE
        or sha(p.read_bytes()) != PDF_SHA
    ):
        raise ValueError("wrong Lisiński exact publisher PDF identity")


def compile_euler():
    d = sha(TEXT.encode())
    a = dict(page=1, start=0, end=len(TEXT), sha256=d)
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=d,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=d)],
        )
    )
    params = dict(
        dt=("s", DT),
        r=("V/A", R),
        l=("V*s/A", L),
        flux=("V*s", FLUX),
        p=("1", P),
        kt=("V*s", KT),
        b=("A*V*s**2", B),
    )
    eq = (
        ("dn", "d+dt*(vd-r*d+p*w*l*q)/l", "A"),
        ("qn", "q+dt*(vq-r*q-p*w*(l*d+flux))/l", "A"),
        ("wn", "w+dt*(kt*q-b*w-load)/j", "1/s"),
        ("tn", "t+dt*w", "1"),
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="lisinski-eq3-physical-euler",
            period_s=DT,
            source_sha256=d,
            assumptions=[
                "Table 4 rounded Kt in Euler, physical dq volts, angular rad dimensionless."
            ],
            inputs=dict(d="A", q="A", w="1/s", t="1", vd="V", vq="V", load="A*V*s", j="A*V*s**3"),
            parameters={k: dict(unit=u, value=v) for k, (u, v) in params.items()},
            equations=[dict(name=n, expr=e, unit=u, anchor=a) for n, e, u in eq],
            states={},
            outputs={n: n for n, _, _ in eq},
            updates={},
        ),
        src,
    )


def euler(x, volt, j, load, sequential=False, frozen_speed=None):
    """Eq 3, or distinct same-step current→speed→angle interpretation."""
    import numpy as np

    d, q, w, t = x
    vd, vq = volt
    we = w if frozen_speed is None else frozen_speed
    dn = d + DT * (vd - R * d + P * we * L * q) / L
    qn = q + DT * (vq - R * q - P * we * (L * d + FLUX)) / L
    wn = w + DT * (KT * (qn if sequential else q) - B * w - load) / j
    tn = t + DT * (wn if sequential else w)
    return np.array((dn, qn, wn, tn))


def native(x, volt, j, load, subdivisions=8):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, simulate

    model = MotorParameters(R, L, L, FLUX, P, j, B)
    return simulate(
        model, PMSMInput(*volt, load), DT, DT / subdivisions, PMSMState.from_array(x)
    ).states[-1]


def step_condition(v, *, x, j, load, is_native=False, sequential=False, subdivisions=8):
    return native(x, v, j, load, subdivisions) if is_native else euler(x, v, j, load, sequential)


def finite_jac(fn, u, h=0.05):
    import numpy as np

    eye = np.identity(len(u))
    return np.column_stack([(fn(u + h * e) - fn(u - h * e)) / (2 * h) for e in eye])


def printed_jac(j, normalized=False):
    """Sensitivity in printed equations 19–20; no Kp multiplier printed."""
    import numpy as np

    return np.array(
        (
            (DT / L, 0),
            (0, DT / L),
            (0, DT**2 * KT / (j * L)),
            (0, DT**3 * KT / (j * L)),
        )
    ) * (KP if normalized else 1)


def cost(x, u, ref, wu=WU):
    import numpy as np

    return float(np.dot(W, (x - ref) ** 2) + wu * np.dot(u, u))


def gradient(x, u, ref, jac, wu=WU):
    import numpy as np

    return 2 * jac.T @ (np.array(W) * (x - ref)) + 2 * wu * u


def radial(v):
    import numpy as np

    n = np.linalg.norm(v)
    return v * min(1.0, KP / n) if n else v


def g(e):
    return 277.13 * e**4 - 11.71 * e**3 + 0.78 * e**2


def candidates(error, abs_error=False):
    import numpy as np

    if abs_error:
        error = np.abs(error)
    vals = np.asarray([g(e) for e in error])
    return [radial(vals * np.array((a, b))) for a in (1, -1) for b in (1, -1)]


def source_gradient_audit():
    import numpy as np

    compiled = compile_euler()
    errors = {
        k: 0.0
        for k in (
            "compiler",
            "causal_euler_jac",
            "sequential_jac",
            "sequential_cost_gradient",
            "normalized_jac",
            "normalized_literal_jac",
            "native_halving",
            "native_vs_printed_mechanics",
            "causal_vs_printed_cost_gradient",
            "native_vs_printed_cost_gradient",
            "hybrid_causal_jac",
            "hybrid_sequential_jac",
        )
    }
    ratios = []
    lipschitz = []
    per_j = []
    for j in JS:
        H = 2 * printed_jac(j).T @ np.diag(W) @ printed_jac(j) + 2 * WU * np.eye(2)
        hl = 2 * (WH[0] * (DT * KT / j) ** 2 + WH[1] * (DT**2 * KT / j) ** 2 + WIQ)
        lipschitz.append(
            dict(
                j=j,
                full_eigenvalues=np.linalg.eigvalsh(H).tolist(),
                printed_Lf=float(H[1, 1]),
                printed_Lh=hl,
            )
        )
        jw = []
        for w in (-50.0, 0.0, 50.0):
            for q in (-3.0, 0.0, 3.0):
                x = np.array((0.7, q, w, 0.005))
                u = np.array((10.0, -23.0))
                old = np.array((-4.0, 8.0))
                load = 0.3
                ref = np.array((0.0, 2.0, w + 0.2, 0.0045))
                x1 = euler(x, old, j, load)
                out = compiled.step(
                    dict(
                        d=float(x[0]),
                        q=float(x[1]),
                        w=float(x[2]),
                        t=float(x[3]),
                        vd=float(old[0]),
                        vq=float(old[1]),
                        load=load,
                        j=j,
                    )
                )
                errors["compiler"] = max(
                    errors["compiler"],
                    float(
                        np.max(
                            abs(
                                np.array([out["outputs"][n] for n in ("dn", "qn", "wn", "tn")]) - x1
                            )
                        )
                    ),
                )
                expected = printed_jac(j)
                causal = expected.copy()
                causal[2:] = 0.0
                strict = partial(step_condition, x=x1, j=j, load=load)
                seq = partial(step_condition, x=x1, j=j, load=load, sequential=True)
                ni = partial(step_condition, x=x1, j=j, load=load, is_native=True)
                jc = finite_jac(strict, u)
                js = finite_jac(seq, u)
                jn = finite_jac(ni, u)
                jn16 = finite_jac(
                    partial(step_condition, x=x1, j=j, load=load, is_native=True, subdivisions=16),
                    u,
                )
                jnormal = finite_jac(lambda v, seq=seq: seq(KP * v), u / KP, 0.0005)
                errors["causal_euler_jac"] = max(
                    errors["causal_euler_jac"], float(np.max(abs(jc - causal)))
                )
                errors["sequential_jac"] = max(
                    errors["sequential_jac"], float(np.max(abs(js - expected)))
                )
                errors["normalized_jac"] = max(
                    errors["normalized_jac"], float(np.max(abs(jnormal - KP * expected)))
                )
                errors["normalized_literal_jac"] = max(
                    errors["normalized_literal_jac"], float(np.max(abs(jnormal - expected)))
                )
                errors["native_halving"] = max(
                    errors["native_halving"], float(np.max(abs(jn - jn16)))
                )
                errors["native_vs_printed_mechanics"] = max(
                    errors["native_vs_printed_mechanics"], float(np.max(abs(jn[2:] - expected[2:])))
                )
                gp = gradient(seq(u), u, ref, expected)
                fd = finite_jac(
                    lambda v, seq=seq, ref=ref: np.array([cost(seq(v), v, ref)]), u
                ).ravel()
                errors["sequential_cost_gradient"] = max(
                    errors["sequential_cost_gradient"], float(np.max(abs(fd - gp)))
                )
                for name, fn, jac in (("causal", strict, causal), ("native", ni, jn)):
                    exact = gradient(fn(u), u, ref, jac)
                    bad = gradient(fn(u), u, ref, expected)
                    k = name + "_vs_printed_cost_gradient"
                    errors[k] = max(errors[k], float(np.max(abs(exact - bad))))
                ratios.append([float(jn[2, 1] / expected[2, 1]), float(jn[3, 1] / expected[3, 1])])
                jw.append(jn[:, 1].tolist())

                # Hybrid ideal current reference as immediate mechanical input.
                def hybrid(i, sequential, x1=x1, j=j, load=load):
                    wn = x1[2] + DT * (KT * i[0] - B * x1[2] - load) / j
                    return np.array([wn, x1[3] + DT * (wn if sequential else x1[2])])

                h_expected = np.array([[DT * KT / j], [DT**2 * KT / j]])
                hc = h_expected.copy()
                hc[1] = 0.0
                for k, seq_flag, ex in (
                    ("hybrid_causal_jac", False, hc),
                    ("hybrid_sequential_jac", True, h_expected),
                ):
                    got = finite_jac(partial(hybrid, sequential=seq_flag), np.array([2.0]))
                    errors[k] = max(errors[k], float(np.max(abs(got - ex))))
        per_j.append(
            dict(
                j=j,
                native_q_sensitivity_min=np.min(jw, axis=0).tolist(),
                native_q_sensitivity_max=np.max(jw, axis=0).tolist(),
            )
        )
    return dict(
        cases=27,
        compiler_sha=document_hash(compiled.description),
        max_errors=errors,
        native_ratio_range=np.ptp(ratios, axis=0).tolist(),
        native_ratio_min=np.min(ratios, axis=0).tolist(),
        native_ratio_max=np.max(ratios, axis=0).tolist(),
        native_per_j=per_j,
        lipschitz=lipschitz,
    )


def pvvs(j, reference, mode):
    """Conditional native current-axis control, no author outer-loop/observer recreation."""
    import numpy as np

    x = np.zeros(4)
    old = np.zeros(2)
    err = []
    clipped = 0
    max_current = 0.0
    max_voltage = 0.0
    for k in range(400):
        ref = np.array([0.0, reference if 40 <= k < 240 else -reference if k >= 240 else 0.0])
        x1 = euler(x, old, j, 0.0)
        if mode == "pred_k1_signed":
            e = ref - x1[:2]
        elif mode == "pred_k2_old_signed":
            e = ref - euler(x1, old, j, 0.0, frozen_speed=x[2])[:2]
        elif mode == "pred_k1_abs":
            e = ref - x1[:2]
        else:
            raise ValueError("unconfirmed PVVS candidate epoch")
        options = candidates(e, mode == "pred_k1_abs")
        volt = min(
            options,
            key=lambda u: float(np.sum((euler(x1, u, j, 0.0, frozen_speed=x[2])[:2] - ref) ** 2)),
        )
        max_voltage = max(max_voltage, float(np.linalg.norm(volt)))
        clipped += bool(np.linalg.norm(volt) > 99.999999)
        x = native(x, old, j, 0.0, 4)
        old = volt
        err.append(float(x[1] - ref[1]))
        max_current = max(max_current, float(np.max(abs(x[:2]))))
    return dict(
        j=j,
        reference_A=reference,
        mode=mode,
        ticks=400,
        q_rmse_A=math.sqrt(math.fsum(e * e for e in err) / len(err)),
        current_abs_max_A=max_current,
        voltage_norm_max_V=max_voltage,
        voltage_limit_ticks=clipped,
    )


def run(pdf):
    source_identity(pdf)
    grad = source_gradient_audit()
    rows = [
        pvvs(j, r, m)
        for j in JS
        for r in (1.0, 4.0)
        for m in ("pred_k1_signed", "pred_k2_old_signed", "pred_k1_abs")
    ]
    return dict(
        doi=DOI,
        source=SOURCE,
        source_sha256=PDF_SHA,
        table4=dict(
            dt=DT, R=R, L=L, flux=FLUX, p=P, Kt_table=KT, Kt_eq2=1.5 * P * FLUX, J=JS, B=B, Kp=KP
        ),
        gradient=grad,
        pvvs=rows,
        polynomial=dict(
            e_positive=[0.2, 0.78, KP * DT / L],
            positive_volts=[g(e) for e in (0.2, 0.78, KP * DT / L)],
            negative_volts=[g(-e) for e in (0.2, 0.78, KP * DT / L)],
        ),
        source_table5=dict(
            labels=["full CCS", "hybrid CCS", "full FGM-MPPC", "hybrid FGM-MPPC"],
            ise=[1.6373e-5, 1.3125e-5, 1.7955e-5, 1.0226e-5],
            ise_first=[0.1226e-5, 0.1266e-5, 0.0714e-5, 0.0661e-5],
            ise_last=[0.4360e-5, 0.3328e-5, 1.0972e-5, 0.4819e-5],
            iq_ripple=[0.6489, 0.4387, 0.6853, 0.8403],
            speed_ripple=[0.3595, 0.2996, 0.3595, 0.3596],
        ),
        author_normalization_confirmed=False,
        author_epoch_confirmed=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.pdf), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
