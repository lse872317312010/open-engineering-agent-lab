"""Zhu Eq10/13/15-23 bounded fixed-speed sixth-harmonic replay.

Native OEAL compiler and electrical plant; independently coded controller
and exact stationary hold. Synthetic disturbance, no author VSI/hardware.
"""

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import reproduce_hu_fscd as plant
from oeal import algorithm_model, paper_source, transforms
from oeal.models import pmsm

BASE = "16ee3aed32eced3660cf187d3bc334fd26417e4d"
REPO = Path(__file__).resolve().parents[1]
NOTE = Path(__file__).with_suffix(".md")
NOTE_SHA = "3aa262c3da4eb2ec4e2ed6e3e39aa1e0342bfad0622578d479d343d6252e6278"
PINS = {
    plant: (
        "benchmarks/reproduce_hu_fscd.py",
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    ),
    pmsm: (
        "src/oeal/models/pmsm.py",
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    ),
    transforms: (
        "src/oeal/transforms.py",
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ),
    algorithm_model: (
        "src/oeal/algorithm_model.py",
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    paper_source: (
        "src/oeal/paper_source.py",
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    ),
}
R, L, POLES, PSI, H, ALPHA, OMEGA, DC = 1.6, 0.005075, 4, 0.0825, 1e-4, 197.0, 92.0, 310.0
B1, B2 = 2 * OMEGA * H, OMEGA**2 * H
EPS, GAMMA = 1e-6, 0.01
REF = 0.64 / (1.5 * POLES * PSI)
N = 4000
SPEEDS = (50, 100, 250)
MODES = ("baseline", "base_prior", "total_prior", "total_reproject", "wrong_sign")
EXPECTED = (
    4000,
    3188,
    4000,
    4000,
    2438,
    4000,
    3157,
    4000,
    4000,
    2193,
    4000,
    2386,
    4000,
    4000,
    2034,
)
EXPECTED_RMS = (
    0.28446242029944685,
    3.78040671654027,
    0.3442302162724989,
    0.34567968243196645,
    4.126967231438966,
    0.26067350483614105,
    6.052921250950661,
    0.527420393811174,
    0.5223576371368123,
    4.840803847046224,
    0.17802898249987167,
    6.1462814067298135,
    0.02065791581569525,
    0.020873554990824085,
    5.748224833203701,
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build_controller():
    for module, (relative, digest) in PINS.items():
        p = REPO / relative
        if Path(module.__file__).resolve() != p.resolve() or sha(p.read_bytes()) != digest:
            raise ValueError(f"OEAL source pin mismatch: {module.__name__}")
    raw = NOTE.read_bytes()
    if NOTE.is_symlink() or sha(raw) != NOTE_SHA:
        raise ValueError("Zhu source transcription identity mismatch")
    txt = raw.decode()
    source = paper_source.verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": "Zhu et al. Energies 2026 19(23)5925 DOI10.3390/en19235925; "
            "technical transcription of VOR HTML, PDF binary not verified",
            "source_kind": "transcription",
            "source_sha256": sha(raw),
            "extractor": "utf8",
            "pages": [{"page": 1, "text": txt, "sha256": sha(raw)}],
        }
    )

    def anchor(label):
        start = txt.index(label)
        end = txt.index("\n\n", start)
        return {"page": 1, "start": start, "end": end, "sha256": sha(txt[start:end].encode())}

    inputs = ["c", "s", "enable", "feedback_sign"]
    for ax in ("d", "q"):
        inputs.extend(
            [f"{var}_{ax}" for var in ("i", "ih", "F", "prior", "w0", "w1", "w2", "v0", "v1")]
        )
    equations = []

    def equation(name, expr, label):
        equations.append({"name": name, "unit": "1", "expr": expr, "anchor": anchor(label)})

    for ax in ("d", "q"):
        equation(f"h6_{ax}", f"w1_{ax}*c+w2_{ax}*s", "Eq15-17")
        equation(f"est_{ax}", f"w0_{ax}+h6_{ax}", "Eq15-17")
    equation("sq", "h6_d*h6_d+h6_q*h6_q", "Eq21-23")
    equation("f", "sq/(sq+gamma)", "Eq21-23")
    equation("mu", "(f+1e-5)/(2+eps)", "Eq21-23")
    equation("eta", "(0.5*f+1e-5)/(1+eps)", "Eq21-23")
    for ax, ref in (("d", "0"), ("q", "ref")):
        equation(f"err_{ax}", f"ih_{ax}-i_{ax}", "Eq10")
        equation(f"ihn_{ax}", f"ih_{ax}+h*(F_{ax}+alpha*prior_{ax})-b1*err_{ax}", "Eq10")
        equation(f"Fn_{ax}", f"F_{ax}-b2*err_{ax}", "Eq10")
        equation(f"base_{ax}", f"({ref}-ihn_{ax})/(alpha*h)-Fn_{ax}/alpha", "Eq13")
        equation(f"comp_{ax}", f"enable*(v0_{ax}*c+v1_{ax}*s)", "Eq19")
        equation(f"total_{ax}", f"base_{ax}+comp_{ax}", "Eq19")
        for j, reg in enumerate(("1", "c", "s")):
            equation(f"wn{j}_{ax}", f"w{j}_{ax}+mu*(i_{ax}-est_{ax})*{reg}", "Eq21-23")
        for j, reg in enumerate(("c", "s")):
            equation(f"vn{j}_{ax}", f"v{j}_{ax}+enable*feedback_sign*eta*h6_{ax}*{reg}", "Eq21-23")
    outputs = ["mu", "eta"]
    for ax in ("d", "q"):
        outputs.extend(
            f"{var}_{ax}"
            for var in (
                "h6",
                "ihn",
                "Fn",
                "base",
                "comp",
                "total",
                "wn0",
                "wn1",
                "wn2",
                "vn0",
                "vn1",
            )
        )
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": "zhu-2026-conditional-eso-nvss",
        "source_sha256": sha(raw),
        "period_s": H,
        "assumptions": [
            "All ports normalized by 1 A, 1 V, 1 A/s or state-scale 1; "
            "numeric values passed through the historical SI fixture unchanged.",
            "Trig basis supplied by host; simultaneous old-state weights.",
            "Feedback sign and enable are discrete host-selected hypotheses.",
            "Current/voltage guard and one-period delayed stationary hold live in host.",
            "Not author VSI or speed-loop reproduction.",
        ],
        "inputs": dict.fromkeys(inputs, "1"),
        "parameters": {
            k: {"unit": "1", "value": float(v)}
            for k, v in dict(h=H, alpha=ALPHA, b1=B1, b2=B2, ref=REF, gamma=GAMMA, eps=EPS).items()
        },
        "states": {},
        "equations": equations,
        "outputs": dict(zip(outputs, outputs, strict=True)),
        "updates": {},
    }
    return algorithm_model.compile_model(spec, source)


def exact_hold(i, w, t, u):
    a = complex(-R / L, -w)
    g = cmath.exp(a * H)
    return (
        g * i
        + u * cmath.exp(-1j * w * (t + H)) * (-math.expm1(-R / L * H)) / R
        + (-1j * w * PSI / L) * (g - 1) / a
    )


def direct_controller(i, ih, F, prior, W, V, y, mode):
    """Independent archived vector equations; no compiler invoked."""
    x = np.r_[1.0, y]
    current = np.array([i.real, i.imag])
    h6 = W[:, 1:] @ y
    decomp = W @ x
    sq = float(h6 @ h6)
    f = sq / (sq + GAMMA)
    mu = (f + 1e-5) / (2 + EPS)
    eta = (0.5 * f + 1e-5) / (1 + EPS)
    e = ih - i
    nh = ih + H * (F + ALPHA * prior) - B1 * e
    nF = F - B2 * e
    cmd = (1j * REF - nh) / (ALPHA * H) - nF / ALPHA
    comp = 0j if mode == "baseline" else complex(*(V @ y))
    Wnew = W + mu * np.outer(current - decomp, x)
    sign = 1 if mode == "wrong_sign" else -1
    Vnew = V + sign * eta * np.outer(h6, y) if mode != "baseline" else V
    return nh, nF, cmd, comp, cmd + comp, Wnew, Vnew, h6, mu, eta


def compiled_controller(model, i, ih, F, prior, W, V, y, mode):
    values = {
        "c": float(y[0]),
        "s": float(y[1]),
        "enable": float(mode != "baseline"),
        "feedback_sign": 1.0 if mode == "wrong_sign" else -1.0,
    }
    for ax, j in (("d", 0), ("q", 1)):
        for var, vec in (("i", i), ("ih", ih), ("F", F), ("prior", prior)):
            values[f"{var}_{ax}"] = float(vec.real if j == 0 else vec.imag)
        for k in range(3):
            values[f"w{k}_{ax}"] = float(W[j, k])
        for k in range(2):
            values[f"v{k}_{ax}"] = float(V[j, k])
    out = model.step(values)["outputs"]

    def pair(name):
        return complex(out[f"{name}_d"], out[f"{name}_q"])

    Wnew = np.array([[out[f"wn{k}_{ax}"] for k in range(3)] for ax in ("d", "q")])
    Vnew = np.array([[out[f"vn{k}_{ax}"] for k in range(2)] for ax in ("d", "q")])
    return (
        pair("ihn"),
        pair("Fn"),
        pair("base"),
        pair("comp"),
        pair("total"),
        Wnew,
        Vnew,
        np.array([out["h6_d"], out["h6_q"]]),
        out["mu"],
        out["eta"],
    )


def max_controller_delta(a, b):
    return max(
        float(np.max(np.abs(np.asarray(x) - np.asarray(y)))) for x, y in zip(a, b, strict=True)
    )


def guard(i, u):
    if not np.isfinite([u.real, u.imag, i.real, i.imag]).all():
        return "nonfinite"
    if abs(u) > DC / math.sqrt(3):
        return "voltage_ceiling"
    if abs(i) > 8:
        return "current_ceiling"
    return None


def run_case(rpm, mode, model=None, *, steps=N):
    """Native+compiled path if model supplied, independent otherwise."""
    if rpm not in SPEEDS or mode not in MODES or not 1 <= steps <= N:
        raise ValueError("Unsupported bounded case")
    w = POLES * rpm * 2 * math.pi / 60
    c = plant.Case(R, L, w / (2 * math.pi), H, 1, 1)
    m = pmsm.MotorParameters(R, L, L, PSI, POLES, 0.001)
    eq = 1j * REF
    base = (R + 1j * w * L) * eq + 1j * w * PSI
    i = eq
    ih = eq
    F = -ALPHA * base
    held = base * cmath.exp(-1j * w * H)
    prior_base = prior_total = base
    W = np.zeros((2, 3))
    W[1, 0] = REF
    V = np.zeros((2, 2))
    rows = []
    errmax = controller_delta = maxv = 0.0
    stop = None
    for k in range(steps):
        t = k * H
        y = np.array([math.cos(6 * w * t), math.sin(6 * w * t)])
        usig = prior_base if mode in ("baseline", "base_prior") else prior_total
        if mode == "total_reproject":
            usig = held * cmath.exp(-1j * w * t)
        ref = direct_controller(i, ih, F, usig, W, V, y, mode)
        if model is not None:
            control = compiled_controller(model, i, ih, F, usig, W, V, y, mode)
            controller_delta = max(controller_delta, max_controller_delta(control, ref))
        else:
            control = ref
        nh, nF, cmd, comp, u, Wnew, Vnew, h6, mu, eta = control
        reason = guard(i, u)
        if reason:
            stop = {
                "tick": k,
                "t_s": t,
                "reason": reason,
                "current_A": abs(i),
                "candidate_voltage_V": abs(u),
            }
            break
        dist = complex(1.0 * y[0], 0.2 * y[1]) * cmath.exp(1j * w * t)
        actual = held + dist
        xp = exact_hold(i, w, t, actual)
        if model is not None:
            nr = plant.advance_electrical(
                c, m, np.array([i.real, i.imag]), t, actual.real, actual.imag, 4
            )
            nx = complex(*nr)
            errmax = max(errmax, abs(nx - xp))
        else:
            nx = xp
        rows.append(
            [
                k,
                t,
                i.real,
                i.imag,
                usig.real,
                usig.imag,
                cmd.real,
                cmd.imag,
                comp.real,
                comp.imag,
                actual.real,
                actual.imag,
                h6[0],
                h6[1],
                mu,
                eta,
                nh.real,
                nh.imag,
                nF.real,
                nF.imag,
                nx.real,
                nx.imag,
            ]
        )
        maxv = max(maxv, abs(u))
        held = complex(*transforms.inverse_park(u.real, u.imag, w * t))
        prior_base, prior_total = cmd, u
        i, ih, F, W, V = nx, nh, nF, Wnew, Vnew
    arr = np.asarray(rows)
    n = len(arr)
    last = arr[-int(round(1 / (6 * w / (2 * math.pi) * H))) :, 2:4]
    data = {
        "rpm": rpm,
        "mode": mode,
        "outcome": "guard_stop" if stop else "complete",
        "stop": stop,
        "n": n,
        "peak_current_A": float(np.max(np.linalg.norm(arr[:, 2:4], axis=1))),
        "pp_d_A": float(np.ptp(last[:, 0])),
        "pp_q_A": float(np.ptp(last[:, 1])),
        "last_window_kind": "pre_stop_not_steady_state" if stop else "last_sixth_period",
        "vector_rms_A": float(np.sqrt(np.mean(last[:, 0] ** 2 + (last[:, 1] - REF) ** 2))),
        "peak_voltage_V": maxv,
        "one_step_exact_error_A": errmax,
        "compiler_direct_step_max": controller_delta,
        "final_mu": float(arr[-1, 14]),
        "final_eta": float(arr[-1, 15]),
    }
    return arr, data


def render(with_trace=False):
    model = build_controller()
    summary = []
    trace = io.StringIO()
    writer = csv.writer(trace, lineterminator="\n")
    writer.writerow(
        [
            "rpm",
            "mode",
            "k",
            "t",
            "id",
            "iq",
            "eso_prior_d",
            "eso_prior_q",
            "base_d",
            "base_q",
            "comp_d",
            "comp_q",
            "actual_alpha",
            "actual_beta",
            "h6d",
            "h6q",
            "mu_eff",
            "eta_eff",
            "ih_next_d",
            "ih_next_q",
            "F_next_d",
            "F_next_q",
            "next_id",
            "next_iq",
        ]
    )
    for rpm in SPEEDS:
        for mode in MODES:
            arr, s = run_case(rpm, mode, model)
            ref, r = run_case(rpm, mode)
            if len(arr) != len(ref) or s["outcome"] != r["outcome"]:
                raise RuntimeError("Independent full replay stop mismatch")
            if s["stop"] is not None and s["stop"]["reason"] != r["stop"]["reason"]:
                raise RuntimeError("Independent guard reason mismatch")
            s["independent_full_current_max_A"] = float(np.max(abs(arr[:, 2:4] - ref[:, 2:4])))
            s["reference_n"] = len(ref)
            s["reference_outcome"] = r["outcome"]
            if (
                s["independent_full_current_max_A"] > 2e-6
                or s["one_step_exact_error_A"] > 1e-8
                or s["compiler_direct_step_max"] > 1e-8
            ):
                raise RuntimeError("Native/reference numeric parity regression")
            idx = len(summary)
            if s["n"] != EXPECTED[idx] or abs(s["vector_rms_A"] - EXPECTED_RMS[idx]) > 1e-5:
                raise RuntimeError("Historical replay condition drift")
            summary.append(s)
            if with_trace:
                for row in arr:
                    writer.writerow([rpm, mode] + [format(v, ".17g") for v in row])
    n = sum(s["n"] for s in summary)
    stops = sum(s["outcome"] == "guard_stop" for s in summary)
    result = {
        "schema": "oeal.frontier-zhu-harmonic/1",
        "reference_oeal_commit": BASE,
        "doi": "10.3390/en19235925",
        "source_kind": "VOR HTML transcription",
        "source_pdf_binary_verified": False,
        "historical_archive_sha256": (
            "2e732960619eb091af4ce7e6f54d8bbc1b54609f20c270b03a92b4b224dae9d1"
        ),
        "historical_summary_sha256": (
            "b8e5de343e00e2f131feff4629462f430c3815ea583b65289b4a41a1f6dbebe8"
        ),
        "historical_trace_sha256": (
            "e7e78e9e0784a7736707c3a8d25bc5221f70d2edce4995032441d1633633a511"
        ),
        "scope": "Fixed-speed synthetic electrical closed loop only, no author VSI, "
        "outer speed loop, source numerical waveform or hardware.",
        "native_case_count": len(summary),
        "native_tick_count": n,
        "complete_count": len(summary) - stops,
        "guard_stop_count": stops,
        "cases": summary,
        "compiler_description": model.description,
        "paper_claims_not_reproduced": True,
        "author_VSI_reproduced": False,
        "full_scientific_acceptance": False,
        "independent_hardware_verified": False,
    }
    files = {"result.json": json_bytes(result)}
    if with_trace:
        files["trace.csv"] = trace.getvalue().encode()
    files["receipt.json"] = json_bytes(
        {
            "schema": "oeal.zhu-harmonic-receipt/1",
            "source_doi": result["doi"],
            "reference_oeal_commit": BASE,
            "artifacts": {
                name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()
            },
        }
    )
    return files


def json_bytes(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(out, *, with_trace=False, verify_only=False):
    target = Path(out)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory already exists")
    if verify_only and (not target.is_dir() or target.is_symlink()):
        raise ValueError("Missing or linked output directory")
    files = render(with_trace)
    if verify_only:
        if {p.name for p in target.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, raw in files.items():
            p = target / name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != raw:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            for name, raw in files.items():
                (stage / name).write_bytes(raw)
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory already exists")
            stage.rename(target)
    return json.loads(files["result.json"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    try:
        run(args.out, with_trace=args.trace, verify_only=args.verify_only)
    except (ValueError, RuntimeError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
