"""Zezula author Fig. 5 paired-log and source Eq. (2)-(3) conditional verification."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/TIE.2026.3755345"
DATASET = "10.5281/zenodo.21717722"
SOURCE = "https://arxiv.org/pdf/2607.29195v1"
PINS = {
    "paper.pdf": (17430431, "8ae073fcafa32adc0d50608018b52bc6054f9b3f6785551067610a51d556f4c1"),
    "ISC_6turns.mlx": (365651, "c2f6fec178a5aad8e4db228c6079fbb51f39c89e148dc8e000deedfeebb35674"),
    "ISC_6turns_Speed_1400_Load_1p0.mat": (
        63846024,
        "40042f293bae50c015dff10beb2e0d0f59d1ee2f3d7bed382decbbb708abebd7",
    ),
}
TEXT = (
    "Zezula et al. author arXiv v1, DOI 10.1109/TIE.2026.3755345. "
    "Eq2 if_next=a*if_previous+b*(c*ud-s*uq); Eq3 id=idh+g*c*if, iq=iqh-g*s*if. "
    "a=exp(-Rf*Ts/Lf), b=(1-a)/Rf, g=2*sigma/(3*ns); phi=0 for phase a. "
    "Eq5 Rf=np*(1-sigma/ns)*Rs+(sigma/(3*ns))*Rs+ns/sigma*Rsc; "
    "Lf=2*sigma/(3*ns)*np*(ns-1)*Leq+sigma/(3*ns)*(np*(ns-1)+1)*L0."
)
TS, SIGMA, RS, LEQ, LZERO = 1e-4, 0.24, 0.630, 0.00168, 0.00137
RSC = (0.456, 0.0614, 0.0200, 0.0161)
G = 2 * SIGMA / 9


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_inputs(root):
    for name, (size, digest) in PINS.items():
        path = root / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size != size:
            raise ValueError(f"wrong source identity: {name}")
        with path.open("rb") as stream:
            h = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
            actual = h.hexdigest()
        if actual != digest:
            raise ValueError(f"wrong source identity: {name}")


def coefficients(sigma, rsc):
    if not (math.isfinite(sigma) and 0 < sigma < 1 and math.isfinite(rsc) and rsc >= 0):
        raise ValueError("invalid fault domain")
    rf = (1 - sigma / 3) * RS + sigma / 9 * RS + 3 / sigma * rsc
    lf = 2 * sigma / 9 * 2 * LEQ + sigma / 9 * 3 * LZERO
    a = math.exp(-rf * TS / lf)
    return rf, lf, a, -math.expm1(-rf * TS / lf) / rf


def compile_fault(rsc):
    _, _, a, b = coefficients(SIGMA, rsc)
    digest = sha(TEXT.encode())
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
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    equations = (("n", "a*f+b*(c*ud-s*uq)"), ("d", "idh+g*c*f"), ("q", "iqh-g*s*f"))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zezula-isc-eq2-eq3",
            period_s=TS,
            source_sha256=digest,
            assumptions=[
                "Phase a emulated fault; f at k; issued voltage, not measured terminal voltage."
            ],
            inputs=dict(c="1", s="1", ud="V", uq="V", idh="A", iqh="A"),
            parameters=dict(
                a=dict(unit="1", value=a), b=dict(unit="A/V", value=b), g=dict(unit="1", value=G)
            ),
            states=dict(f=dict(unit="A", initial=0.0)),
            equations=[dict(name=n, expr=e, unit="A", anchor=anchor) for n, e in equations],
            outputs=dict(id="d", iq="q", if_next="n"),
            updates=dict(f="n"),
        ),
        source,
    )


def compiled_probe():
    worst = 0.0
    wrong_epoch = 0.0
    hashes = []
    for rsc in RSC:
        rf, lf, _, _ = coefficients(SIGMA, rsc)
        model = compile_fault(rsc)
        hashes.append(document_hash(model.description))
        state = model.initial_state
        prev = 0.0
        for k in range(160):
            theta = k * 1400 * TS
            c, s = math.cos(theta), math.sin(theta)
            u = -11.5 * c - 14.5 * s
            # Independent scalar solution for fixed projected voltage; no compiler coefficients.
            nxt = u / rf + (prev - u / rf) * math.exp(-TS * rf / lf)
            expect = (-1 + G * c * prev, 4.5 - G * s * prev, nxt)
            step = model.step(dict(c=c, s=s, ud=-11.5, uq=14.5, idh=-1.0, iqh=4.5), state)
            got = tuple(step["outputs"][n] for n in ("id", "iq", "if_next"))
            worst = max(worst, *(abs(a - b) for a, b in zip(got, expect, strict=True)))
            wrong_epoch = max(wrong_epoch, abs(got[0] - (-1 + G * c * nxt)))
            prev, state = nxt, step["state"]
    return dict(
        cases=len(RSC),
        ticks=160 * len(RSC),
        max_abs_A=worst,
        wrong_epoch_max_A=wrong_epoch,
        model_hashes=hashes,
    )


def decode(root):
    verify_inputs(root)  # before optional dependency imports
    import importlib.metadata

    import matio
    import numpy as np

    if importlib.metadata.version("mat-io") != "1.0.1":
        raise ValueError("reviewed MCOS decoder version required")
    raw = matio.load_from_mat(str(root / list(PINS)[-1]), raw_data=True)
    signals = ("Pin", "Pout", "Pseg", "idq", "idqh", "if", "sgm", "sincos", "udq", "we")
    # 20 named objects plus two fault times. No unnamed opaque-array index guess.
    if set(raw) != {f"{n}_{s}" for n in signals + ("tf",) for s in ("comp", "flt")}:
        raise ValueError("wrong named MCOS inventory")
    out = {}
    for k, v in raw.items():
        if k.startswith("tf_"):
            out[k] = float(np.asarray(v).item())
            continue
        p = v.properties
        if v.classname != "timeseries" or not p["IsTimeFirst_"].item():
            raise ValueError(f"wrong timeseries representation: {k}")
        info = p["TimeInfo"].properties
        if info["Units"].item() != "seconds":
            raise ValueError(f"wrong clock units: {k}")
        t = np.asarray(info["Time_"], dtype=float).reshape(-1)
        x = np.asarray(p["Data_"], dtype=float)
        power = k.startswith(("Pin_", "Pseg_"))
        suffix = k.split("_")[-1]
        count = (994 if suffix == "comp" else 986) if power else 500001
        cols = 2 if k.startswith(("idq_", "idqh_", "sincos_", "udq_")) else 1
        if (
            x.shape != (count, cols)
            or t.shape != (count,)
            or not np.all(np.isfinite(x))
            or not np.all(np.isfinite(t))
            or not np.allclose(np.diff(t), 0.05 if power else TS, atol=1e-10, rtol=0)
        ):
            raise ValueError(f"wrong timeseries domain/clock: {k}")
        out[k] = (t, x)
    return out


def metrics(data):
    import numpy as np

    out = {}
    windows = ((18.5, 19.5), (26.5, 27.5))
    for s in ("comp", "flt"):
        a = {}
        for n in ("Pin", "Pseg", "Pout"):
            t, x = data[f"{n}_{s}"]
            m = [(t >= lo) & (t < hi) for lo, hi in windows]
            a[n] = dict(
                means_W=[float(x[w].mean()) for w in m],
                counts=[int(w.sum()) for w in m],
                first_s=float(t[0]),
                period_s=float(np.median(np.diff(t))),
            )
        t, total = data[f"idq_{s}"]
        others = [data[f"{n}_{s}"] for n in ("idqh", "if", "sincos", "sgm", "udq", "we")]
        if not all(np.array_equal(t, ti) for ti, _ in others):
            raise ValueError("source controller clock mismatch")
        (h, f, sc, sg, u, we) = [x for _, x in others]
        w = (t >= 26.5) & (t < 27.5)
        # Stored sin,cos order checked against recorded electrical-speed sign.
        # Measured fault current is not independent observer ground truth.
        v = sc[:, [1, 0]] * [1, -1]
        wrong = sc * [1, -1]
        theta = np.unwrap(np.arctan2(sc[w, 0], sc[w, 1]))
        a["angle_clock"] = dict(
            median_angle_speed_rad_s=float(np.median(np.diff(theta) / TS)),
            mean_recorded_speed_rad_s=float(we[w].mean()),
            max_unit_norm_error=float(np.max(np.abs(np.linalg.norm(sc[w], axis=1) - 1))),
        )

        def rms(z):
            return np.sqrt(np.mean(z**2, axis=0)).tolist()

        a["eq3_rms_A"] = {
            "true_sigma": rms((total - h - G * v * f)[w]),
            "estimated_sigma": rms((total - h - 2 / 9 * sg * v * f)[w]),
            "swapped_trig_negative": rms((total - h - G * wrong * f)[w]),
            "reversed_sign_negative": rms((total - h + G * v * f)[w]),
        }
        # One-step conditional Eq2 from actual measured state and issued voltage;
        # most severe Table I Rsc4 assumed window, not independently measured resistance.
        rf, lf, aa, bb = coefficients(SIGMA, RSC[-1])
        sel = w[:-1] & w[1:]
        pred = aa * f[:-1, 0] + bb * np.sum(v[:-1] * u[:-1], axis=1)
        a["eq2_issued_voltage_one_step_rms_A"] = float(
            np.sqrt(np.mean((pred - f[1:, 0])[sel] ** 2))
        )
        a["eq2_zero_order_baseline_rms_A"] = float(
            np.sqrt(np.mean((f[:-1, 0] - f[1:, 0])[sel] ** 2))
        )
        a["detected_fault_s"] = data[f"tf_{s}"]
        out[s] = a
    reduction = {}
    for n in ("Pin", "Pseg"):
        deltas = [out[s][n]["means_W"][1] - out[s][n]["means_W"][0] for s in ("comp", "flt")]
        if deltas[1] <= 0:
            raise ValueError("nonpositive comparison denominator")
        reduction[n] = 100 * (1 - deltas[0] / deltas[1])
    return dict(
        windows_s=windows,
        paired_runs=out,
        reduction_percent=reduction,
        scope="one author's paired Fig5 condition; independent chosen windows, not hardware repeat",
    )


def replay(root):
    data = decode(root)
    return dict(
        source=DOI,
        dataset=DATASET,
        author_preprint=SOURCE,
        model=compiled_probe(),
        source_comparison=metrics(data),
        hardware_acceptance=False,
        original_full_algorithm_acceptance=False,
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source_dir", type=Path)
    args = ap.parse_args(argv)
    print(json.dumps(replay(args.source_dir), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
