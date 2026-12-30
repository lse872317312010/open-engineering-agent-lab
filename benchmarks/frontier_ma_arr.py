"""Ma ARR source-indexed, fixed-speed conditional prediction diagnostic."""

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

DOI = "10.1109/TIE.2025.3629372"
URL = "https://www.researchgate.net/publication/399713026_Adaptive_Ridge_Regression-Based_Data-Driven_Current_Prediction_Modeling_for_PMSM_Drives_With_High_Robustness_Against_Data_Noises"
TS, R, L, PSI, P = 1e-4, 0.71, 0.0095, 0.421, 4
TEXT = (
    "Ma et al. IEEE TIE 73(5), 6619–6632, source-indexed mathematical notes.\n"
    "Table I: R=.71 ohm, Ld=Lq=.0095 H, psi=.421 Wb, p=4, Ts=.0001 s.\n"
    "Eq4: next_d=add*id+adq*iq+bdd*ud+bdq*uq+ed; "
    "next_q=aqd*id+aqq*iq+bqd*ud+bqq*uq+eq.\n"
    "Eq21 ridge: coefficients minimize residual squares plus lambda "
    "times all coefficient squares.\n"
    "Eq26: lambda=10/(1+exp(-(VIF-8))); Eq18 text says lambda in [0,1].\n"
)
TRANSCRIPTION_SHA = "0a87942dae818c1943bf1040ae916dfafd431f4afc13ea0725af63d5f679ff90"
SOURCE_TABLE = {
    "table_II_100rpm": {"LS": [0.1637, 0.1676], "RLS": [0.1913, 0.1672], "ARR": [0.1143, 0.1031]},
    "table_III_N40": [0.0501, 0.0469],
    "table_IV_300rpm": {
        "0": [[0.1332, 0.0887], [0.1211, 0.0895], [0.1175, 0.0867]],
        "0.05": [[0.4163, 0.3460], [0.3254, 0.3183], [0.3224, 0.3168]],
        "0.1": [[0.5711, 0.5014], [0.4390, 0.4347], [0.4221, 0.4228]],
        "0.15": [[0.6272, 0.5957], [0.5257, 0.5217], [0.5095, 0.5098]],
    },
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compile_prediction():
    digest = sha(TEXT.encode())
    if digest != TRANSCRIPTION_SHA:
        raise ValueError("source-note hash differs")
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )
    start = TEXT.index("Eq4:")
    end = TEXT.index("\n", start)
    anchor = dict(page=1, start=start, end=end, sha256=sha(TEXT[start:end].encode()))
    inputs = {"id": "A", "iq": "A", "ud": "V", "uq": "V", "ed": "A", "eq": "A"}
    inputs.update({a: "1" for a in ("add", "adq", "aqd", "aqq")})
    inputs.update({a: "A/V" for a in ("bdd", "bdq", "bqd", "bqq")})
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="ma-arr-prediction",
            period_s=TS,
            source_sha256=digest,
            assumptions=[
                "Fixed speed, conditional stationary voltage port; learned coefficients "
                "supplied externally.",
                "Causal prediction only, not original predictive controller.",
            ],
            inputs=inputs,
            parameters={},
            states={},
            equations=[
                dict(name="nextd", unit="A", expr="add*id+adq*iq+bdd*ud+bdq*uq+ed", anchor=anchor),
                dict(name="nextq", unit="A", expr="aqd*id+aqq*iq+bqd*ud+bqq*uq+eq", anchor=anchor),
            ],
            outputs={"d": "nextd", "q": "nextq"},
            updates={},
        ),
        source,
    )


def exact_matrix(w, rotation=1):
    return _exp(
        TS
        * np.array(
            [
                [-R / L, w, 1 / L, 0, 0],
                [-w, -R / L, 0, 1 / L, -w * PSI / L],
                [0, 0, 0, rotation * w, 0],
                [0, 0, -rotation * w, 0, 0],
                [0, 0, 0, 0, 0],
            ],
            float,
        )
    )[:2]


def trace(rpm, mode, n=400):
    w = rpm * math.tau * P / 60
    motor = MotorParameters(R, L, L, PSI, P, 0.01)  # unused fixed-speed inertia
    case = SimpleNamespace(w=w, h=TS)
    x = np.zeros((n + 1, 2))
    u = np.zeros((n, 2))
    exact = exact_matrix(w)
    errors = []
    reversed_errors = []
    reversed_matrix = exact_matrix(w, -1)
    rng = np.random.default_rng(20260125)
    for k in range(n):
        k0 = k // 5
        # Deterministic common excitation, unlike unavailable source MPC voltage trace.
        d = 5 * math.sin(0.33 * k0) + 3 * math.cos(0.67 * k0)
        q = 3 * math.cos(0.23 * k0) + 2 * math.sin(0.71 * k0)
        if mode == "correlated":
            q = d
        elif mode == "constant":
            d = q = 0.0
        elif mode == "rich":
            d += rng.uniform(-3, 3)
            q += rng.uniform(-3, 3)
        else:
            raise ValueError("unknown excitation")
        u[k] = [d, w * PSI + q]
        x[k + 1] = advance_electrical(
            case, motor, x[k], k * TS, *inverse_park(*u[k], w * k * TS), 8
        )
        z = np.r_[x[k], u[k], 1.0]
        errors.append(np.max(np.abs(x[k + 1] - exact @ z)))
        reversed_errors.append(np.max(np.abs(x[k + 1] - reversed_matrix @ z)))
    return (
        x,
        u,
        dict(
            periods=n,
            native_exact_max_A=max(errors),
            reversed_hold_max_A=max(reversed_errors),
            peak_voltage_V=float(np.max(np.linalg.norm(u, axis=1))),
            peak_current_A=float(np.max(np.linalg.norm(x, axis=1))),
        ),
    )


def vif(h):
    # Standard centered q-response VIF, source Eq22 indexed layout ambiguous.
    # h columns id,iq,ud,uq,1. No finite value for constant q or exact collinearity.
    z = h[:, :4] - np.mean(h[:, :4], axis=0)
    q = z[:, 1]
    a = z[:, [0, 2, 3]]
    total = float(q @ q)
    if total < 1e-20:
        return None
    residual = q - a @ np.linalg.lstsq(a, q, rcond=None)[0]
    ratio = float(residual @ residual) / total
    return None if ratio < 1e-12 else 1 / ratio


def penalty(v):
    if v is None or not math.isfinite(v) or v < 1 - 1e-8:
        raise ValueError("VIF not finite/identifiable")
    return 10 / (1 + math.exp(max(-700, 8 - v)))


def fit(h, y, lam, scale=None, intercept=True):
    if (
        not np.all(np.isfinite(h))
        or not np.all(np.isfinite(y))
        or not math.isfinite(lam)
        or lam < 0
    ):
        raise ValueError("invalid regression")
    rank = int(np.linalg.matrix_rank(h))
    if rank < 5:
        return None, rank, None
    scale = np.ones(5) if scale is None else np.asarray(scale, float)
    if np.any(~np.isfinite(scale)) or np.any(scale <= 0):
        raise ValueError("invalid scale")
    a = h * scale
    regular = np.eye(5) * lam
    if not intercept:
        regular[-1, -1] = 0
    beta = np.linalg.solve(a.T @ a + regular, a.T @ y)
    aug = np.vstack([a, np.sqrt(regular)])
    ref = np.linalg.lstsq(aug, np.vstack([y, np.zeros((5, 2))]), rcond=None)[0]
    error = float(np.max(np.abs(a @ (beta - ref))))
    return scale[:, None] * beta, rank, error


def _window(z, u, k, n, stale=False):
    j = np.arange(k - n, k)
    return np.column_stack((z[j], u[j - 1 if stale else j], np.ones(n))), z[j + 1]


def replay():
    compiler = compile_prediction()
    cases = []
    max_compiled = 0.0
    max_reference = 0
    probes = 0
    for rpm in (100, 300):
        for mode in ("rich", "correlated", "constant"):
            x, u, meta = trace(rpm, mode)
            for variance in (0.0, 0.05, 0.1, 0.15):
                rng = np.random.default_rng(19126)
                noisy = x + rng.normal(0, math.sqrt(variance), x.shape)
                for n in (20, 40):
                    errors = {
                        name: []
                        for name in (
                            "ls",
                            "eq26",
                            "clamp1",
                            "mV",
                            "free_intercept",
                            "stale_voltage",
                        )
                    }
                    observed_errors = {name: [] for name in errors}
                    rejected = {name: 0 for name in errors}
                    vifs = []
                    ranks = []
                    lambdas = []
                    for k in range(n + 1, len(u)):
                        h, y = _window(noisy, u, k, n)
                        v = vif(h)
                        vifs.append(v)
                        rank = int(np.linalg.matrix_rank(h))
                        ranks.append(rank)
                        if len(vifs) < 10:
                            continue
                        past = vifs[-10:]
                        ridge = (
                            penalty(sum(past) / 10) if all(a is not None for a in past) else None
                        )
                        if ridge is not None:
                            lambdas.append(ridge)
                        target = np.r_[noisy[k], u[k], 1.0]
                        branches = [
                            ("ls", 0.0, h, None, True),
                            ("eq26", ridge, h, None, True),
                            ("clamp1", None if ridge is None else min(ridge, 1.0), h, None, True),
                            ("mV", ridge, h, [1, 1, 1000, 1000, 1], True),
                            ("free_intercept", ridge, h, None, False),
                            ("stale_voltage", ridge, _window(noisy, u, k, n, True)[0], None, True),
                        ]
                        for name, lam, hh, scale, intercept in branches:
                            if lam is None:
                                rejected[name] += 1
                                continue
                            b, rank, err = fit(hh, y, lam, scale, intercept)
                            if b is None:
                                rejected[name] += 1
                                continue
                            max_reference = max(max_reference, err)
                            t = target.copy()
                            if name == "stale_voltage":
                                t[2:4] = u[k - 1]
                            pred = t @ b
                            if name == "eq26" and k % 17 == 0:
                                out = compiler.step(
                                    {
                                        k: float(v)
                                        for k, v in dict(
                                            id=t[0],
                                            iq=t[1],
                                            ud=t[2],
                                            uq=t[3],
                                            add=b[0, 0],
                                            adq=b[1, 0],
                                            aqd=b[0, 1],
                                            aqq=b[1, 1],
                                            bdd=b[2, 0],
                                            bdq=b[3, 0],
                                            bqd=b[2, 1],
                                            bqq=b[3, 1],
                                            ed=b[4, 0],
                                            eq=b[4, 1],
                                        ).items()
                                    }
                                )["outputs"]
                                max_compiled = max(
                                    max_compiled, float(np.max(np.abs(pred - [out["d"], out["q"]])))
                                )
                                probes += 1
                            errors[name].append(pred - x[k + 1])
                            observed_errors[name].append(pred - noisy[k + 1])
                    cases.append(
                        dict(
                            rpm=rpm,
                            excitation=mode,
                            noise_variance_A2=variance,
                            N=n,
                            native=meta,
                            minimum_raw_rank=min(ranks),
                            finite_vif=sum(v is not None for v in vifs),
                            lambda_above_one=sum(a > 1 for a in lambdas),
                            lambda_max=max(lambdas, default=None),
                            branches={
                                name: dict(
                                    predictions=len(e),
                                    rejected=rejected[name],
                                    truth_rmse_A=None
                                    if not e
                                    else np.sqrt(np.mean(np.square(e), axis=0)).tolist(),
                                    noisy_observation_rmse_A=None
                                    if not e
                                    else np.sqrt(
                                        np.mean(np.square(observed_errors[name]), axis=0)
                                    ).tolist(),
                                )
                                for name, e in errors.items()
                            },
                        )
                    )
    return dict(
        doi=DOI,
        source_url=URL,
        source_note_sha256=TRANSCRIPTION_SHA,
        source_binary=False,
        original_author_data=False,
        author_table_context=SOURCE_TABLE,
        original_table_comparison="not possible; no same excitation, data, tuning or voltage epoch",
        native_unique_periods=2400,
        compiler_probes=probes,
        compiler_difference_max_A=max_compiled,
        independent_augmented_lstsq_max_A=max_reference,
        cases=cases,
        scope="Conditional one-step held-out truth prediction at fixed speed; "
        "no original closed-loop/hardware claims.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
