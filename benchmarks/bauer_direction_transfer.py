"""Matched nominal direction transfer on two disjoint original Bauer identification logs."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import bauer_transmission_subset as prior
from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI = prior.PAPER_DOI
REGISTRY_SHA = "9c8601f911a93d1aea8dd58a4da687406f453e31d0cda1bde7d2163fe89292e5"
PRIOR_SHA = "f6d4618420bb7ba91b8417b9ac35a0de8d033c2b100edcc976e3c80d5ffa3f52"
PINS = (
    (
        366059,
        "tau_load=-333.0_theta_dot=0.1745_T=40.4.csv",
        2804080,
        "aca9b8cd12522c100579de6506abb7f9",
        "904696766179b9ea2249d5ad8265f88d3c4c13544cc271bded04025f45caa681",
        1,
    ),
    (
        366100,
        "tau_load=-333.0_theta_dot=-0.1745_T=40.4.csv",
        2875709,
        "ca505fd1217b0125608e8f782eac7273",
        "28bc8b128b327f4302e926fceb7b360cdff2d53787c3d1c0b1a529105d36f064",
        -1,
    ),
)
TEXT = (
    "Bauer Eq1/3: TE=q-theta; theta is motor angle divided by 185; stationary angular "
    "Fourier series. Matched direction-transfer diagnostic with fixed source frequencies; "
    "no fitted operating-region extension."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(p, size, digest):
    p = Path(p).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact source hash differs")
    return raw


def source(root):
    root = Path(root).absolute()
    if root.resolve() != root or sha(Path(prior.__file__).read_bytes()) != PRIOR_SHA:
        raise ValueError("reviewed source root/prior code differs")
    prior.verify_native()
    registry = json.loads(exact(root / "registry.json", 235865, REGISTRY_SHA))["data"][
        "latestVersion"
    ]
    if (
        registry["versionNumber"],
        registry["versionMinorNumber"],
        registry["license"]["name"],
        registry["datasetPersistentId"],
    ) != (1, 1, "CC BY 4.0", "doi:10.18419/DARUS-4454"):
        raise ValueError("registry version or rights differs")
    files = {f["dataFile"]["id"]: f for f in registry["files"]}
    if set(p[0] for p in PINS) & set(x[0] for x in prior.MANIFEST):
        raise ValueError("already used by prior subset")
    out = {}
    for fid, name, size, md5, digest, sign in PINS:
        f = files[fid]
        d = f["dataFile"]
        if (f["directoryLabel"], d["originalFileName"], d["originalFileSize"], d["checksum"]) != (
            "identification",
            name,
            size,
            {"type": "MD5", "value": md5},
        ):
            raise ValueError("registry source identity differs")
        raw = exact(root / f"{fid}.csv", size, digest)
        if hashlib.md5(raw).hexdigest() != md5:
            raise ValueError("source MD5 differs")
        a = prior.parse_csv(raw, 72014)
        step = np.diff(a[:, 0]) * sign
        if np.min(step) < 0 or np.max(step) <= 0:
            raise ValueError("recorded angle does not match nominal direction")
        out[sign] = a
    return out


def fit(a):
    X = prior.basis(a[:, 0])
    y = a[:, 1]
    c, _, rank, s = np.linalg.lstsq(X, y, rcond=None)
    if rank != len(c) or not np.isfinite(c).all():
        raise ValueError("Fourier design rank differs")
    q, r = np.linalg.qr(X, mode="reduced")
    check = np.linalg.solve(r, q.T @ y)
    if np.max(abs(c - check)) > 1e-10:
        raise ValueError("independent QR fit differs")
    return c, dict(
        rank=int(rank),
        condition=float(s[0] / s[-1]),
        fit_rmse_rad=float(np.sqrt(np.mean((X @ c - y) ** 2))),
        independent_coeff_max_rad=float(np.max(abs(c - check))),
    )


def compile_fourier(c):
    h = sha(TEXT.encode())
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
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
    n = len(prior.FREQ)
    keys = [f"c{k}" for k in range(n)] + [f"s{k}" for k in range(n)]
    coeff = dict(zip([f"a{k}" for k in range(2 * n)], map(float, c[:-1]), strict=True))
    coeff["off"] = float(c[-1])
    coeff.update({f"f{k}": float(v) for k, v in enumerate(prior.FREQ)})
    pterms = [f"a{k}*{v}" for k, v in enumerate(keys)]
    dterms = [f"f{k}*(a{k + n}*c{k}-a{k}*s{k})" for k in range(n)]
    parts = []
    for pref, terms in [("p", pterms), ("d", dterms)]:
        for i in range(0, len(terms), 5):
            parts.append(
                dict(
                    name=f"{pref}{i // 5}", expr="+".join(terms[i : i + 5]), unit="1", anchor=anchor
                )
            )
    pp = "+".join(f"p{k}" for k in range(8))
    dd = "+".join(f"d{k}" for k in range(4))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="bauer-direction-transfer-local",
            period_s=1.0,
            source_sha256=h,
            assumptions=[
                "Host supplies angular sine/cosine, stateless diagnostic period not acquisition; "
                "normalized radian numeric dimensionless, offset diagnostics only."
            ],
            inputs={k: "1" for k in keys},
            parameters={k: dict(unit="1", value=v) for k, v in coeff.items()},
            equations=parts
            + [
                dict(name="periodic", expr=pp, unit="1", anchor=anchor),
                dict(name="full", expr="periodic+off", unit="1", anchor=anchor),
                dict(name="slope", expr=f"({dd})/185", unit="1", anchor=anchor),
            ],
            outputs={"periodic": "periodic", "full": "full", "slope": "slope"},
            states={},
            updates={},
        ),
        src,
    )


def transfer(test, c):
    theta, y = test.T
    n = len(prior.FREQ)
    model = compile_fourier(c)
    rows = []
    # Evaluate four predeclared coordinate conventions; no best branch selection.
    for angle_sign in (1, -1):
        phase = theta[:, None] * prior.FREQ * angle_sign
        co, si = np.cos(phase), np.sin(phase)
        base = co @ c[:n] + si @ c[n : 2 * n]
        derivative = (
            (-si @ (c[:n] * prior.FREQ) + co @ (c[n : 2 * n] * prior.FREQ))
            * angle_sign
            / prior.RATIO
        )
        probes = np.unique(np.linspace(0, len(theta) - 1, 128, dtype=int))
        gap = 0.0
        for j in probes:
            inp = {f"c{k}": float(co[j, k]) for k in range(n)} | {
                f"s{k}": float(si[j, k]) for k in range(n)
            }
            z = model.step(inp)["outputs"]
            gap = max(
                gap,
                abs(z["periodic"] - base[j]),
                abs(z["full"] - (base[j] + c[-1])),
                abs(z["slope"] * angle_sign - derivative[j]),
            )
        if gap > 1e-12:
            raise ValueError("compiled Fourier/reference mismatch")
        for te_sign in (1, -1):
            pred = te_sign * (base + c[-1])
            err = pred - y
            slope = 1 / prior.RATIO + te_sign * derivative
            # Centering only the evaluation error is a diagnostic (not a fitted offset).
            centered = err - err.mean()
            rows.append(
                dict(
                    angle_sign=angle_sign,
                    te_sign=te_sign,
                    full_rmse_rad=float(np.sqrt(np.mean(err**2))),
                    offset_excluded_rmse_rad=float(np.sqrt(np.mean(centered**2))),
                    mean_error_rad=float(err.mean()),
                    max_abs_error_rad=float(np.max(abs(err))),
                    minimum_kinematic_derivative_rad_per_rad=float(slope.min()),
                    nonpositive_kinematic_count=int(np.count_nonzero(slope <= 0)),
                    compiler_probes=len(probes),
                    compiler_reference_max=gap,
                )
            )
    return rows


def run(root):
    d = source(root)
    fits = {k: fit(a) for k, a in d.items()}
    results = []
    for k in (1, -1):
        c, stat = fits[k]
        k2 = -k
        a = d[k]
        test = d[k2]
        results.append(
            dict(
                train_direction=k,
                test_direction=k2,
                train_rows=len(a),
                train_duplicate_angle_count=int(np.count_nonzero(np.diff(a[:, 0]) == 0)),
                test_duplicate_angle_count=int(np.count_nonzero(np.diff(test[:, 0]) == 0)),
                test_rows=len(test),
                fit=stat,
                train_theta_endpoints_rad=[float(a[0, 0]), float(a[-1, 0])],
                test_theta_endpoints_rad=[float(test[0, 0]), float(test[-1, 0])],
                train_TE_mean_rad=float(a[:, 1].mean()),
                test_TE_mean_rad=float(test[:, 1].mean()),
                comparisons=transfer(test, c),
            )
        )
    return dict(
        doi=DOI,
        dataset="10.18419/DARUS-4454",
        version="1.1",
        license="CC BY 4.0",
        registry_sha256=REGISTRY_SHA,
        source_pins=[list(x) for x in PINS],
        prior_code_sha256=PRIOR_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()),
        nominal_conditions=dict(load_Nm=-333, absolute_velocity_rad_s=0.1745, temperature_C=40.4),
        measured_columns=["theta", "theta_TE"],
        actual_load_speed_temperature_clock_observed=False,
        source_identification_not_author_validation=True,
        author_separate_forward_backward_parameter_sets=True,
        prior_subset_disjoint=True,
        holdout_fit_or_selection=False,
        full_model_or_negative_domain_admitted=False,
        source_raw_redistributed=False,
        hardware_acceptance=False,
        results=results,
    )


def encode(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    raw = encode(run(a.source_root))
    out = a.out.absolute()
    if a.verify_only:
        if exact(out, len(raw), sha(raw)) != raw:
            raise ValueError("reviewed result differs")
        return
    if out.exists() or out.is_symlink() or out.parent.resolve() != out.parent:
        raise ValueError("fresh private output required")
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(raw)
    try:
        os.link(temp, out)
    finally:
        temp.unlink()


if __name__ == "__main__":
    main()
