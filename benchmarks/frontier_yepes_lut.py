"""Yepes et al. original author H9 LUT and normalized EMF, scoped constraint audit."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/TIE.2026.3688838"
DATASET = "10.5281/zenodo.21041609"
REPO = (
    "agyepes/supplementary-files-current-ref-generation-full-torque-speed-range-"
    "multiphase-pmsms-any-back-emf"
)
COMMIT = "e0bb5cfcda9f1de821622021e883eb972970841c"
TRANSCRIPTION_SHA = "a6500bacb495f3219d81f4d6c8ce1c48184218af19b78f836315159f0be7f0c1"
PINS = {
    "LUTs_data.mat": (
        5957452,
        "a553579a71884cafa5abe6156d34c91e5c4c660041d4b8e41e9292da40e5ed19",
        "5236f2335624ce0271e910783b9d7e09398d3e63",
    ),
    "angleEMF.mat": (
        913,
        "0b328e1eaf3524b431150d0eed0ee4fbbf3b1a7fbbbba34c966c30f2f600ca2a",
        "fea2736a1099d641cf1bf5d48b50aa9353423afb",
    ),
    "backEMF.mat": (
        1187,
        "0b680de669880088051f8853e4e34dde9c061a3a17e94e788940cd9a43930820",
        "1026195b9869cb37276ef15b0f96132ac658119b",
    ),
    "Offline_LUT_generation.m": (
        15464,
        "10c0157978842d0ca1c67c4bbaed4f0b885135b0779a69ae07846cfaa2429cf0",
        "4093c06191b0583d31cfc9012af7dbfb2e310da0",
    ),
    "Readme.txt": (
        1536,
        "05340d6415a68609284e17043e368778c1bb99e5e7cd420cf3635f552b50a60b",
        "d5050666b8bb63394054fc28a39317743b8bc9e8",
    ),
}
H = (1, 3, 5, 7, 9)
HH = np.repeat(H, 2)
LH = np.where(HH % 6 == 3, 0.0094, 0.012)
RS, P, IPK, VPK, RIPPLE = 1.4, 5, 4.34, 290.0, 2.0
L_VSD = np.diag([0.012, 0.012, 0.0113, 0.0113, 0.0094, 0.0094])
KEYS = (
    "torque_error_Nm",
    "torque_ripple_Nm",
    "first_phase_positive_A",
    "all_phase_abs_A",
    "selected_opposite_positive_V",
    "all_line_abs_V",
    "first_phase_abs_A",
    "selected_opposite_abs_V",
    "copper_loss_W",
    "parseval_error_A2",
    "neutral_sum_A",
)
TEXT = (
    "Yepes et al. DOI 10.1109/TIE.2026.3688838, author pinned Offline_LUT_generation.m.\n"
    "Symmetric six-phase reference: i=sum_h (Re_h*cos(h*theta)+Im_h*sin(h*theta)).\n"
    "Time derivative: electrical speed times sum_h h*(-Re_h*sin(h*theta)+Im_h*cos(h*theta)).\n"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_bytes(root):
    out = {}
    for name, (size, digest, blob) in PINS.items():
        p = root / name
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"missing or linked exact author input: {name}")
        with p.open("rb") as stream:
            raw = stream.read(size + 1)
        if len(raw) != size or sha(raw) != digest:
            raise ValueError(f"wrong source identity: {name}")
        # Legacy Git SHA-1 is an independent identity check, SHA-256 above
        # is the actual byte integrity pin.
        if hashlib.sha1(b"blob " + str(size).encode() + b"\0" + raw).hexdigest() != blob:
            raise ValueError(f"wrong commit blob: {name}")
        out[name] = raw
    return out


def source_data(root):
    raw = source_bytes(root)  # verify identities before optional SciPy import
    from scipy.io import loadmat

    d = loadmat(io.BytesIO(raw["LUTs_data.mat"]))
    coeff_fields = tuple(f"I{h}{s}" for h in H for s in ("Re", "Im"))
    axis_fields = ("f1_array", "Tref_array", "f1Low", "f1High", "Tref_min", "Tref_max")
    if set(k for k in d if not k.startswith("__")) != set(coeff_fields + axis_fields):
        raise ValueError("wrong exact LUT field inventory")
    for k in coeff_fields:
        if d[k].shape != (389, 786) or d[k].dtype != np.float32 or not np.all(np.isfinite(d[k])):
            raise ValueError("wrong exact Fourier coefficient shape/type")
    for k in axis_fields:
        size = 389 if k in ("Tref_array", "f1Low", "f1High") else 786
        if d[k].shape != (1, size) or d[k].dtype != np.float32 or not np.all(np.isfinite(d[k])):
            raise ValueError("wrong exact axis shape/type")
    t = d["Tref_array"].ravel().astype(float)
    f = d["f1_array"].ravel().astype(float)
    hi = d["f1High"].ravel().astype(float)
    lo = d["f1Low"].ravel().astype(float)
    if not np.allclose(np.diff(t), 0.1, atol=3e-6) or not np.allclose(np.diff(f), 0.1, atol=2e-5):
        raise ValueError("wrong axis order/units")
    c = np.stack([d[k] for k in coeff_fields], axis=-1).astype(float)
    e = loadmat(io.BytesIO(raw["backEMF.mat"]))["backEMF"]
    a = loadmat(io.BytesIO(raw["angleEMF.mat"]))["angleEMF"]
    if e.shape != (126, 1) or a.shape != (1, 126) or e.dtype != np.float64 or a.dtype != np.float64:
        raise ValueError("wrong normalized EMF table shapes")
    e = e.ravel()
    a = a.ravel()
    if not np.all(np.isfinite(e)) or not np.allclose(a, np.linspace(0, math.tau, 126), atol=1e-12):
        raise ValueError("wrong normalized EMF angle grid")
    valid = f[None, :] <= hi[:, None] + 1e-4
    tlo = np.array([min(t[valid[:, j]]) for j in range(len(f))])
    thi = np.array([max(t[valid[:, j]]) for j in range(len(f))])
    if not np.array_equal(tlo, d["Tref_min"].ravel()) or not np.array_equal(
        thi, d["Tref_max"].ravel()
    ):
        raise ValueError("source boundary array mismatch")
    box = (t[:, None] >= tlo[None, :]) & (t[:, None] <= thi[None, :])
    if not np.array_equal(box, valid) or np.any(c[~valid] != 0.0):
        raise ValueError("unexpected source padding/feasible domain")
    return dict(t=t, f=f, hi=hi, lo=lo, c=c, e=e, a=a, valid=valid, tlo=tlo, thi=thi)


def model():
    digest = sha(TEXT.encode())
    if digest != TRANSCRIPTION_SHA:
        raise ValueError("typed source transcription differs")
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
    inputs = {"w": "1/s"}
    terms = []
    slope = []
    for h in H:
        inputs.update({f"r{h}": "A", f"m{h}": "A", f"c{h}": "1", f"s{h}": "1"})
        terms.append(f"(r{h}*c{h}+m{h}*s{h})")
        slope.append(f"{h}*(-r{h}*s{h}+m{h}*c{h})")
    # This is an evaluation clock only: references are static harmonic maps,
    # not a paper-defined real-time sample period.
    eqs = []
    for name, expr, unit, prefix in (
        ("i", "+".join(terms), "A", "Symmetric"),
        ("di", "w*(" + "+".join(slope) + ")", "A/s", "Time derivative"),
    ):
        start = TEXT.index(prefix)
        end = TEXT.index("\n", start)
        eqs.append(
            dict(
                name=name,
                expr=expr,
                unit=unit,
                anchor=dict(page=1, start=start, end=end, sha256=sha(TEXT[start:end].encode())),
            )
        )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="yepes-H9-current",
            source_sha256=digest,
            period_s=0.001,
            assumptions=[
                "Harmonic coefficient inputs amps; trigonometric angle "
                "basis external and electrical speed rad/s.",
                "Static reference probe index, not actual control clock.",
            ],
            inputs=inputs,
            parameters={},
            states={},
            equations=eqs,
            outputs={"i": "i", "di": "di"},
            updates={},
        ),
        source,
    )


def vsd():
    p = np.arange(6) * math.tau / 6
    d = (2 / 6) * np.array(
        [
            np.cos(p),
            np.sin(p),
            np.cos(2 * p),
            np.sin(2 * p),
            np.full(6, 0.5),
            0.5 * (-1.0) ** np.arange(6),
        ]
    )
    return d, np.linalg.solve(d, L_VSD @ d)


def bases(theta):
    p = np.asarray(theta)[:, None] - np.arange(6)[None, :] * math.tau / 6
    b = np.empty((*p.shape, 10))
    db = b.copy()
    b[:, :, ::2] = np.cos(p[:, :, None] * HH[::2])
    b[:, :, 1::2] = np.sin(p[:, :, None] * HH[::2])
    db[:, :, ::2] = -b[:, :, 1::2] * HH[::2]
    db[:, :, 1::2] = b[:, :, ::2] * HH[::2]
    return p, b, db


def metrics(c, t, f, a, e, n):
    """Source 50-angle and stricter all-phase/all-line diagnostics in chunks."""
    theta = np.arange(1, n + 1) * math.tau / n
    p, b, db = bases(theta)
    emf = np.interp(np.mod(p, math.tau), a, e)
    tq = (emf[:, :, None] * b).sum(axis=1)
    out = np.zeros((len(c), len(KEYS)))
    for k in range(0, len(c), 512):
        sl = slice(k, k + 512)
        co = c[sl]
        w = f[sl] * math.tau
        tor = co @ tq.T
        iv = (co @ b.reshape(-1, 10).T).reshape(-1, n, 6)
        v = (
            RS * iv
            + w[:, None, None] * (co @ (db * LH).reshape(-1, 10).T).reshape(-1, n, 6)
            + w[:, None, None] * emf[None, :, :] / P
        )
        opposite = v[:, :, 0] - v[:, :, 3]
        rms2 = 0.5 * np.sum(co**2, axis=1)
        out[sl, 0] = tor.mean(axis=1) - t[sl]
        out[sl, 1] = np.ptp(tor, axis=1)
        out[sl, 2] = np.max(iv[:, :, 0], axis=1)
        out[sl, 3] = np.max(np.abs(iv), axis=(1, 2))
        out[sl, 4] = np.max(opposite, axis=1)
        out[sl, 5] = np.max(np.ptp(v, axis=2), axis=1)
        out[sl, 6] = np.max(np.abs(iv[:, :, 0]), axis=1)
        out[sl, 7] = np.max(np.abs(opposite), axis=1)
        out[sl, 8] = RS * 6 * rms2
        out[sl, 9] = np.abs(np.mean(iv[:, :, 0] ** 2, axis=1) - rms2)
        out[sl, 10] = np.max(np.abs(np.sum(iv, axis=2)), axis=1)
    return out


def summarize(z, t, f):
    info = {}
    for j, k in enumerate(KEYS):
        ii = int(np.argmax(np.abs(z[:, j]) if j == 0 else z[:, j]))
        info[k] = dict(
            max=float(abs(z[ii, j]) if j == 0 else z[ii, j]),
            torque_ref_Nm=float(t[ii]),
            frequency_Hz=float(f[ii]),
        )
    # One threshold convention, not authors' optimization tolerance.
    limits = {1: RIPPLE, 2: IPK, 3: IPK, 4: VPK, 5: VPK, 6: IPK, 7: VPK}
    count = {KEYS[j]: int(np.sum(z[:, j] > lim + 0.001)) for j, lim in limits.items()}
    return dict(
        nodes=len(z),
        maxima=info,
        exceeds_limit_plus_0p001=count,
        all_line_over_opposite_abs_plus_0p001=int(np.sum(z[:, 5] > z[:, 7] + 0.001)),
    )


def compiler_reference(data):
    comp = model()
    d, lp = vsd()
    ii, jj = np.where(data["valid"])
    idx = np.linspace(0, len(ii) - 1, 9).astype(int)
    angles = np.arange(1, 13) * math.tau / 13
    p, b, db = bases(angles)
    err_i = err_di = err_l = err_voltage = 0.0
    steps = 0
    for q in idx:
        c = data["c"][ii[q], jj[q]]
        w = float(data["f"][jj[q]]) * math.tau
        for j in range(len(angles)):
            i = b[j] @ c
            di = w * (db[j] @ c)
            phase_v = RS * i + lp @ di
            harmonic_v = RS * i + w * (db[j] @ (LH * c))
            err_voltage = max(err_voltage, float(np.max(np.abs(phase_v - harmonic_v))))
            err_l = max(err_l, float(np.max(np.abs(lp @ db[j] - (db[j] * LH)))))
            for k in range(6):
                sample = {"w": w}
                for m, h in enumerate(H):
                    sample.update(
                        {
                            f"r{h}": float(c[2 * m]),
                            f"m{h}": float(c[2 * m + 1]),
                            f"c{h}": math.cos(h * p[j, k]),
                            f"s{h}": math.sin(h * p[j, k]),
                        }
                    )
                x = comp.step(sample, comp.initial_state)["outputs"]
                err_i = max(err_i, abs(x["i"] - i[k]))
                err_di = max(err_di, abs(x["di"] - di[k]))
                steps += 1
    return dict(
        compiler_probes=steps,
        compiled_current_vs_independent_max_A=err_i,
        compiled_derivative_vs_independent_max_A_per_s=err_di,
        independent_L_mapping_max_H=err_l,
        independent_voltage_max_error_V=err_voltage,
        vsd_invertibility_error=float(np.max(np.abs(np.linalg.inv(d) @ d - np.eye(6)))),
        compiler_spec_sha256=document_hash(comp.description),
        transcription_sha256=sha(TEXT.encode()),
    )


def partial_interpolation(data):
    valid = data["valid"]
    c = data["c"]
    t = data["t"]
    f = data["f"]
    corners = np.stack((valid[:-1, :-1], valid[1:, :-1], valid[:-1, 1:], valid[1:, 1:]))
    partial = np.any(corners, axis=0) & ~np.all(corners, axis=0)
    complete = np.all(corners, axis=0)
    i, j = np.where(partial)
    tm = (t[i] + t[i + 1]) / 2
    fm = (f[j] + f[j + 1]) / 2
    envelope = (tm >= (data["tlo"][j] + data["tlo"][j + 1]) / 2 - 1e-5) & (
        tm <= (data["thi"][j] + data["thi"][j + 1]) / 2 + 1e-5
    )
    naive = (c[i, j] + c[i + 1, j] + c[i, j + 1] + c[i + 1, j + 1]) / 4
    z = metrics(naive, tm, fm, data["a"], data["e"], 50)
    idx = np.flatnonzero(envelope)
    worst = int(idx[np.argmax(np.abs(z[idx, 0]))]) if len(idx) else None
    # Full-support independent midpoint control with deterministic subset.
    si, sj = np.where(complete)
    q = np.linspace(0, len(si) - 1, 256).astype(int)
    si, sj = si[q], sj[q]
    sc = (c[si, sj] + c[si + 1, sj] + c[si, sj + 1] + c[si + 1, sj + 1]) / 4
    sm = metrics(sc, (t[si] + t[si + 1]) / 2, (f[sj] + f[sj + 1]) / 2, data["a"], data["e"], 50)
    return dict(
        partial_cells=int(partial.sum()),
        complete_cells=int(complete.sum()),
        partial_midpoints_inside_interpolated_envelope=int(envelope.sum()),
        partial_envelope_midpoints_torque_error_gt_0p001=int(np.sum(np.abs(z[idx, 0]) > 0.001)),
        worst_partial_midpoint=None
        if worst is None
        else dict(
            torque_ref_Nm=float(tm[worst]),
            frequency_Hz=float(fm[worst]),
            error_Nm=float(z[worst, 0]),
            valid_corners=int(corners[:, i[worst], j[worst]].sum()),
        ),
        complete_midpoint_count=len(q),
        complete_midpoint_max_abs_torque_error_Nm=float(np.max(np.abs(sm[:, 0]))),
        scope="Naive bilinear diagnostic only; no claim about actual Simulink gating.",
    )


def replay(root):
    d = source_data(root)
    i, j = np.where(d["valid"])
    c = d["c"][i, j]
    t = d["t"][i]
    f = d["f"][j]
    coarse = metrics(c, t, f, d["a"], d["e"], 50)
    last = np.max(np.where(d["valid"], np.arange(len(d["f"]))[None, :], -1), axis=1)
    bd = (j == last[i]) | (j == 0) | (abs(f - d["lo"][i]) < 0.001)
    subset = np.unique(np.r_[np.flatnonzero(bd), np.linspace(0, len(i) - 1, 1000).astype(int)])
    z720 = metrics(c[subset], t[subset], f[subset], d["a"], d["e"], 720)
    z1440 = metrics(c[subset], t[subset], f[subset], d["a"], d["e"], 1440)
    zero = np.all(d["c"] == 0.0, axis=-1)
    return dict(
        doi=DOI,
        dataset_doi=DATASET,
        commit=COMMIT,
        source_repository=REPO,
        source_license="CC BY 4.0",
        source_scope="author-supplied main H9 LUT and code; "
        "original IEEE PDF bytes unavailable; no source hardware data",
        original_file_sha256={k: v[1] for k, v in PINS.items()},
        map_shape=list(d["valid"].shape),
        valid_nodes=len(i),
        invalid_zero_padding=int(np.sum(~d["valid"])),
        valid_zero_rows=int(np.sum(zero & d["valid"])),
        frequency_Hz=[float(d["f"][0]), float(d["f"][-1])],
        torque_ref_Nm=[float(d["t"][0]), float(d["t"][-1])],
        source_50_angle_metrics=summarize(coarse, t, f),
        dense_subset_720_angle_metrics=summarize(z720, t[subset], f[subset]),
        dense_subset_1440_angle_metrics=summarize(z1440, t[subset], f[subset]),
        dense_subset_selection_sha256=document_hash(subset.tolist()),
        compiler_and_independent_reference=compiler_reference(d),
        partial_cell_interpolation=partial_interpolation(d),
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked",
        original_pdf_sha256=None,
        original_hardware_data=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(replay(args.source_dir), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
