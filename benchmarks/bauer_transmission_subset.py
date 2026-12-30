"""Offline exact-author-data subset; static periodic transmission error only.

No download, author-code execution, or full cycloidal plant. Raw CSV files are
operator-supplied and private; only identified coefficients and aggregate scores
are exported. Source zero-mean metric and full error are reported separately.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import math
import tempfile
from numbers import Real
from pathlib import Path

import numpy as np

from oeal import algorithm_model, paper_source
from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

BASE = "c2fc817dd39ce5b22c29fec9579bede9829a94b9"
DATA_DOI = "10.18419/DARUS-4454"
PAPER_DOI = "10.1109/ICIT63637.2025.10965256"
DATA_VERSION = "1.1"
LICENSE = "CC BY 4.0"
CITATION = "Christian Johannes Eugen Bauer, DaRUS 2025, 10.18419/DARUS-4454"
NATIVE_PINS = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
SOURCE_TEXT = (
    "Bauer et al, DOI 10.1109/ICIT63637.2025.10965256, author's arXiv 2609."
    "29112v1; experimental source DaRUS DOI 10.18419/DARUS-4454 v1.1.\n"
    "Eq1 TE=q-theta, theta is motor angle divided by 185. Eq3 TE=sum A_k si"
    "n(f_k theta+phi_k)+a0. Eq4 each amplitude, phase, a0 is a quadratic in"
    " torque/velocity/temperature with ten basis terms: x^2,y^2,z^2,x,y,z,x"
    "y,xz,yz,1. Fit standardization from selected training rows only. Sourc"
    "e Eq6/7 printed TE in trig argument; alternative position-domain phase"
    " held separate. No source full dataset fit acceptance.\n"
)
SOURCE_SHA256 = "27170ecd234265d84c7950f5068f03708ba6ae19e33da472a05049780e278cf1"
# id, exact split, original filename, torque Nm/speed rad/s/temp C,
# original byte count, registry published MD5, independently verified SHA256, rows.
MANIFEST = (
    (
        366077,
        "identification",
        "tau_load=-1000.0_theta_dot=0.0873_T=27.7.csv",
        (-1000, 0.0873, 27.7),
        5599202,
        "0f6d2863ea5f17c1e7650fbda0dcb76a",
        "96fa6953c61744677e2c421361c3f3b3df72a7f048459ea1a3731cb30970fa20",
        143945,
    ),
    (
        366097,
        "identification",
        "tau_load=-1000.0_theta_dot=0.0873_T=50.5.csv",
        (-1000, 0.0873, 50.5),
        5606232,
        "8c09ae2a98a5727f8ef850abcc926de6",
        "67262309fb109e743f98858f9b53fad021eb78324b46c33fc765ee8247b0059d",
        143945,
    ),
    (
        365969,
        "identification",
        "tau_load=-1000.0_theta_dot=0.1745_T=28.4.csv",
        (-1000, 0.1745, 28.4),
        2803877,
        "f1708b1fbecff7c973493fdfc082e020",
        "facad5e4bc5162fccc72d7880fb248d643590e23bce8db224c39497bca3a8977",
        72014,
    ),
    (
        365981,
        "identification",
        "tau_load=-1000.0_theta_dot=0.1745_T=50.9.csv",
        (-1000, 0.1745, 50.9),
        2804055,
        "f5117b9512b6643a8eb332d08aea6e45",
        "893e53c67d193ba80f506b01f464d659ad889b19a937a055f0419faad3426f93",
        72014,
    ),
    (
        366057,
        "identification",
        "tau_load=1000.0_theta_dot=0.0873_T=27.6.csv",
        (1000, 0.0873, 27.6),
        5606187,
        "ea6fffb4e5b957be413f5e242f2018b6",
        "ff9a9bc26eb6551bfffbf61c00bc8334145b05ba23978918f6336ce24675f179",
        143945,
    ),
    (
        366101,
        "identification",
        "tau_load=1000.0_theta_dot=0.0873_T=50.6.csv",
        (1000, 0.0873, 50.6),
        5605870,
        "de1dafb2981e416dbdb78955d11a5bbf",
        "37f66faa8b822fad6199e305d9ba95282399833e8f7bddce8ece6b9f05f160d7",
        143945,
    ),
    (
        366096,
        "identification",
        "tau_load=1000.0_theta_dot=0.1745_T=28.3.csv",
        (1000, 0.1745, 28.3),
        2804025,
        "f8f7bfeb5b2dcb44e155f0253d94d13d",
        "9aad7d8e6fd3cc1a139e55682bc08347332bd97cb71986d4ab77288e9368cd31",
        72014,
    ),
    (
        366128,
        "identification",
        "tau_load=1000.0_theta_dot=0.1745_T=50.2.csv",
        (1000, 0.1745, 50.2),
        2803790,
        "10850c7b4d1a562eba25f9f08542258e",
        "8bdeab412393f8cc99d01c0da62c5db5b76ae8befbc23dabbae7af215c52ab12",
        72014,
    ),
    (
        366089,
        "identification",
        "tau_load=0.0_theta_dot=0.1309_T=42.2.csv",
        (0, 0.1309, 42.2),
        3774432,
        "6b5414aca076e2850498f4b8f9cfe57f",
        "83c0554980efd6995a36d824ecab80c31bd031cef907df1ff1bde329445aa01d",
        94500,
    ),
    (
        366047,
        "identification",
        "tau_load=1000.0_theta_dot=0.1309_T=40.9.csv",
        (1000, 0.1309, 40.9),
        3738541,
        "fcf7248f00172a9e1dcd2135e2e54a19",
        "ffb35cc35b5285f7e2b5ce5391199b529487cc2fdd2c0d8428cb75db9929e1fb",
        96000,
    ),
    (
        365902,
        "identification",
        "tau_load=0.0_theta_dot=0.1745_T=42.0.csv",
        (0, 0.1745, 42),
        2841314,
        "b8c9757b24f63d99dbb03630b6d9a906",
        "f0909df5edc5b95b9c63ee0b305ba80ed8fd9ac351af0bec8a69d63d9032508b",
        71144,
    ),
    (
        365954,
        "identification",
        "tau_load=0.0_theta_dot=0.1309_T=50.5.csv",
        (0, 0.1309, 50.5),
        3773101,
        "3d0a2f05ef227b76d4fc9c4627d76827",
        "d19427033e93b30581efbb0097848ff380fca42c07d9f4f0109889c70f96a3a0",
        94468,
    ),
    (
        366083,
        "validation",
        "tau_load=-313.0_theta_dot=0.0982_T=43.5.csv",
        (-313, 0.0982, 43.5),
        5016631,
        "a5eed680d7a51159968073080ed9ebfa",
        "3caaca8a517ba8692f17327643f86266e131e08616e9637500b9d5acc6de73fa",
        127968,
    ),
    (
        365912,
        "validation",
        "tau_load=-625.0_theta_dot=0.1091_T=42.0.csv",
        (-625, 0.1091, 42),
        4485587,
        "81606b195eef224b79e26f7189c2984a",
        "e6280279bc8fcdee80938e83634129261867f3a1a9cb3d80d23ff254409ad78f",
        115183,
    ),
    (
        365932,
        "validation",
        "tau_load=750.0_theta_dot=0.1309_T=46.7.csv",
        (750, 0.1309, 46.7),
        3738482,
        "b656d033924affa401982340786b0300",
        "a8873dc6fa8090ab86ef7701cee9dea96a1afa993976b4170c987469497197f2",
        96000,
    ),
)
FREQ = np.array(
    [1, 3, 6, 9, 13, 14, 18, 19, 27, 4, 12, 46, 92, 138, 184, 276, 24, 90, 135, 180], dtype=float
)
RATIO = 185
HARMONICS = len(FREQ)
TERMS = ("x**2", "y**2", "z**2", "x", "y", "z", "x*y", "x*z", "y*z", "1")
SCOPE = (
    "12 selected positive-direction identification files, 3 independent author "
    "validation files, not the complete 224/19 dataset; no dynamic plant or hardware "
    "admission. Periodic-only prediction excludes load-compliance DC offset."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify_native():
    for module, pin in NATIVE_PINS.items():
        if sha(Path(module.__file__).read_bytes()) != pin:
            raise ValueError("OEAL compiler/source module drift; re-review required")
    if sha(SOURCE_TEXT.encode()) != SOURCE_SHA256:
        raise ValueError("Source transcription identity mismatch")


def verify_bytes(raw, record):
    _, _, _, _, size, md5, digest, _ = record
    if (
        len(raw) != size
        or sha(raw) != digest
        or hashlib.md5(raw, usedforsecurity=False).hexdigest() != md5
    ):
        raise ValueError("Original author CSV identity mismatch")


def parse_csv(raw, rows):
    if not raw.startswith(b"theta,theta_TE\r\n"):
        raise ValueError("Original CSV header mismatch")
    data = np.loadtxt(io.BytesIO(raw), delimiter=",", skiprows=1)
    if data.shape != (rows, 2) or not np.isfinite(data).all():
        raise ValueError("Original CSV shape or nonfinite value")
    if not abs(np.ptp(data[:, 0]) - 2 * math.pi) < 0.001:
        raise ValueError("Original CSV load-equivalent angle span mismatch")
    return data


def load_source(root):
    """Verify the entire pinned original local subset before parsing any CSV."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Missing or linked source directory")
    verified = []
    for record in MANIFEST:
        _, split, name, _, size, *_ = record
        folder = root / split
        path = folder / name
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or linked local author CSV: {split}/{name}")
        with path.open("rb") as handle:
            raw = handle.read(size + 1)
        verify_bytes(raw, record)
        verified.append(raw)
    return [parse_csv(raw, record[-1]) for raw, record in zip(verified, MANIFEST, strict=True)]


def basis(theta):
    phase = theta[:, None] * FREQ
    return np.c_[np.cos(phase), np.sin(phase), np.ones(len(theta))]


def detrend_linear(y):
    """NumPy-only centered OLS linear detrending."""
    n = np.arange(len(y), dtype=float)
    n -= n.mean()
    centered = y - y.mean()
    return centered - n * ((n @ centered) / (n @ n))


def integrate_trapezoid(y, step):
    # Supports NumPy 1.26+ and 2.x without relying on renamed trapz API.
    return (0.5 * (y[:-1] + y[1:])).sum() * step


def rmse(e):
    return float(np.sqrt(np.mean(e * e)))


def summarize(data):
    theta, y = data.T
    order = np.argsort(theta, kind="stable")
    t, z = theta[order], y[order]
    unique, inv, cnt = np.unique(t, return_inverse=True, return_counts=True)
    uniform = np.linspace(unique[0], unique[-1], len(unique))
    yu = np.interp(uniform, unique, np.bincount(inv, weights=z) / cnt)
    step = uniform[1] - uniform[0]
    window = np.hamming(len(yu))
    nfft = 1 << math.ceil(math.log2(10 * len(yu)))
    signal = detrend_linear(yu) * window
    bins = np.rint(FREQ * nfft * step / (2 * math.pi)).astype(int)
    amplitudes = 2 * np.abs(np.fft.rfft(signal, nfft)[bins]) / window.sum()
    # Independent DFT at representative low/mid/high selected bins.
    fft_error = 0.0
    n = np.arange(len(signal))
    for index in (0, 10, 15):
        dft = signal @ np.exp(-2j * math.pi * bins[index] * n / nfft)
        fft_error = max(fft_error, abs(2 * abs(dft) / window.sum() - amplitudes[index]))
    if fft_error > 1e-12:
        raise ValueError("FFT amplitude independent-reference mismatch")

    def phases(angle):
        a = np.array([integrate_trapezoid(yu * np.cos(f * angle), step) / math.pi for f in FREQ])
        b = np.array([integrate_trapezoid(yu * np.sin(f * angle), step) / math.pi for f in FREQ])
        return np.arctan2(a, b)

    phase = phases(uniform)
    literal = phases(yu)  # Eqs6/7 printed TE, not position, in trig argument.
    x = basis(theta)
    c = np.linalg.lstsq(x, y, rcond=None)[0]
    ls_amp = np.hypot(c[:HARMONICS], c[HARMONICS : 2 * HARMONICS])
    ls_phase = np.arctan2(c[:HARMONICS], c[HARMONICS : 2 * HARMONICS])
    offset = float(y.mean())

    def single(p):
        return rmse(np.sin(theta[:, None] * FREQ + p) @ amplitudes + offset - y)

    return {
        "span_rad": float(np.ptp(theta)),
        "nonmonotonic": int(np.sum(np.diff(theta) <= 0)),
        "fft_reference_error_rad": float(fft_error),
        "amp_fft": amplitudes,
        "phase_position": phase,
        "phase_literal": literal,
        "offset": offset,
        "ls_coeff": c,
        "ls_amp": ls_amp,
        "ls_phase": ls_phase,
        "single_ls_rmse_rad": rmse(x @ c - y),
        "single_fft_position_rmse_rad": single(phase),
        "single_fft_literal_rmse_rad": single(literal),
    }


def polynomial(z):
    a, b, c = z.T
    return np.c_[a * a, b * b, c * c, a, b, c, a * b, a * c, b * c, np.ones(len(z))]


def hull_tetrahedra(points):
    """Union of nondegenerate tetrahedra over calibration vertices (no SciPy)."""
    origins, inverses = [], []
    for indexes in itertools.combinations(range(len(points)), 4):
        v = points[list(indexes)]
        m = (v[1:] - v[0]).T
        if abs(np.linalg.det(m)) > 1e-9:
            origins.append(v[0])
            inverses.append(np.linalg.inv(m))
    if not len(origins):
        raise ValueError("Degenerate positive-direction calibration hull")
    return np.array(origins), np.array(inverses)


def in_hull(z, points, tetrahedra):
    if not np.isfinite(z).all():
        return False
    if np.any(z < points.min(axis=0) - 1e-9) or np.any(z > points.max(axis=0) + 1e-9):
        return False
    origins, inverses = tetrahedra
    weights = np.einsum("nij,nj->ni", inverses, z - origins)
    return bool(np.any(np.all(weights >= -1e-9, axis=1) & (weights.sum(axis=1) <= 1 + 1e-9)))


def fit_models(stats, train, design):
    """All scaling, phase alignment and coefficients depend on train only."""
    x = design[train]
    if np.linalg.matrix_rank(x) != 10:
        raise ValueError("Calibration polynomial design rank must equal ten")
    q, r = np.linalg.qr(x, mode="reduced")

    def fit(y):
        target = np.asarray(y)[train]
        beta = np.linalg.lstsq(x, target, rcond=None)[0]
        independent = np.linalg.solve(r, q.T @ target)
        if np.max(abs(beta - independent)) > 1e-11:
            raise ValueError("Polynomial fit independent QR mismatch")
        return beta

    def ap(amp_key, phase_key):
        amp = np.array([s[amp_key] for s in stats])
        phase = np.array([s[phase_key] for s in stats])
        center = np.angle(np.mean(np.exp(1j * phase[train]), axis=0))
        aligned = center + np.angle(np.exp(1j * (phase - center)))
        y = np.c_[amp, aligned, [s["offset"] for s in stats]]
        return fit(y), aligned, center

    fft, aligned, center = ap("amp_fft", "phase_position")
    lit, _, _ = ap("amp_fft", "phase_literal")
    ls, _, _ = ap("ls_amp", "ls_phase")
    direct = fit([s["ls_coeff"] for s in stats])
    resultant = abs(np.mean(np.exp(1j * aligned[train]), axis=0))
    return (
        {
            "source_like_fft_ap": fft,
            "literal_printed_phase_fft_ap": lit,
            "ls_ap_alternative": ls,
            "direct_cos_sin_polynomial_alternative": direct,
        },
        float(min(resultant)),
        float(np.max(np.ptp(aligned[train], axis=0))),
        center,
    )


def compile_components(beta):
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": "Bauer et al 10.1109/ICIT63637.2025.10965256 author arXiv 2609.29112v1, "
            "manual Eq1/3/4 transcription, partial exact author data DaRUS 4454 v1.1",
            "source_kind": "transcription",
            "source_sha256": SOURCE_SHA256,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
        }
    )
    start = SOURCE_TEXT.index("Eq1")
    end = SOURCE_TEXT.index("\n", start)
    anchor = {"page": 1, "start": start, "end": end, "sha256": sha(SOURCE_TEXT[start:end].encode())}

    def make(i, columns):
        params, eq = {}, []
        for label, c in columns:
            names = [f"{label}{j}" for j in range(10)]
            params.update(
                {n: {"unit": "1", "value": float(v)} for n, v in zip(names, c, strict=True)}
            )
            eq.append(
                {
                    "name": label,
                    "unit": "1",
                    "expr": "+".join(n + "*" + term for n, term in zip(names, TERMS, strict=True)),
                    "anchor": anchor,
                }
            )
        return compile_model(
            {
                "schema": "oeal.algorithm-spec/1",
                "id": f"bauer-2025-partial-ap-{i}",
                "source_sha256": SOURCE_SHA256,
                "period_s": 1.0,
                "assumptions": [
                    "normalized host coordinates torque/velocity/temperature, numeric radians; "
                    "positive direction inside selected calibration hull; stateless invocation "
                    "period; source Eq4 polynomial, host trig Eq3; not complete author fit; "
                    "offset diagnostic only and excluded from periodic compensation",
                ],
                "inputs": {"x": "1", "y": "1", "z": "1"},
                "parameters": params,
                "states": {},
                "equations": eq,
                "outputs": {e["name"]: e["name"] for e in eq},
                "updates": {},
            },
            source,
        )

    comps = [
        make(i, [("amp", beta[:, i]), ("phase", beta[:, i + HARMONICS])]) for i in range(HARMONICS)
    ]
    offset = make("offset", [("offset", beta[:, -1])])
    return comps, offset


class PeriodicModel:
    """Qualified scalar static prediction; never apply DC compliance as TE."""

    def __init__(self, beta, calibration, mean, std):
        self.mean, self.std = mean, std
        self.calibration = calibration
        self.tetrahedra = hull_tetrahedra(calibration)
        self.components, self.offset = compile_components(beta)

    def evaluate(self, load_nm, velocity_rad_s, temperature_c, theta_motor_rad):
        args = (load_nm, velocity_rad_s, temperature_c, theta_motor_rad)
        if any(not isinstance(v, Real) or isinstance(v, (bool, np.bool_)) for v in args):
            raise ValueError("Finite real operating point required")
        try:
            inputs = np.asarray(args, dtype=float)
        except OverflowError as exc:
            raise ValueError("Finite real operating point required") from exc
        if not np.isfinite(inputs).all() or inputs[1] <= 0:
            raise ValueError("Outside positive-direction calibration domain")
        z = (inputs[:3] - self.mean) / self.std
        if not in_hull(z, self.calibration, self.tetrahedra):
            raise ValueError("Outside selected calibration hull")
        normalized = dict(zip("xyz", map(float, z), strict=True))
        outs = [m.step(normalized)["outputs"] for m in self.components]
        amplitude = np.array([o["amp"] for o in outs])
        phase = np.array([o["phase"] for o in outs])
        if np.any(amplitude < 0):
            raise ValueError("Unphysical negative amplitude from partial fit")
        # Source θ is load-equivalent input angle; use motor angle/185.
        theta = math.remainder(float(inputs[3]) / RATIO, 2 * math.pi)
        arg = FREQ * theta + phase
        periodic = float(np.sin(arg) @ amplitude)
        derivative = float(np.cos(arg) @ (amplitude * FREQ) / RATIO)
        if not 1 / RATIO + derivative > 0:
            raise ValueError("Nonpositive kinematic derivative")
        return {
            "periodic_te_rad": periodic,
            "d_periodic_te_d_motor_rad": derivative,
            "kinematic_derivative": 1 / RATIO + derivative,
            "offset_diagnostic_only_rad": float(self.offset.step(normalized)["outputs"]["offset"]),
            "offset_applied": False,
        }


def replay(data):
    if len(data) != len(MANIFEST):
        raise ValueError("Exact subset size required")
    stats = [summarize(d) for d in data]
    conditions = np.array([r[3] for r in MANIFEST], dtype=float)
    train = np.array([r[1] == "identification" for r in MANIFEST])
    mean, std = conditions[train].mean(axis=0), conditions[train].std(axis=0)
    scaled = (conditions - mean) / std
    design = polynomial(scaled)
    models, resultant, span, _ = fit_models(stats, train, design)
    beta = models["source_like_fft_ap"]
    model = PeriodicModel(beta, scaled[train], mean, std)
    records = []
    compiled_error = 0.0
    admitted = 0
    for i, (record, d, s) in enumerate(zip(MANIFEST, data, stats, strict=True)):
        file_id, split, name, cond, size, md5, digest, rows = record
        t, y = d.T
        inside = in_hull(scaled[i], model.calibration, model.tetrahedra)
        rec = {
            "file_id": file_id,
            "split": split,
            "name": name,
            "conditions": list(cond),
            "bytes": size,
            "md5": md5,
            "sha256": digest,
            "rows": rows,
            "inside_selected_hull": inside,
            "single_fft_position_rmse_rad": s["single_fft_position_rmse_rad"],
            "single_fft_literal_rmse_rad": s["single_fft_literal_rmse_rad"],
            "single_ls_rmse_rad": s["single_ls_rmse_rad"],
            "fft_reference_error_rad": s["fft_reference_error_rad"],
            "span_rad": s["span_rad"],
            "nonmonotonic": s["nonmonotonic"],
            "models": {},
        }
        for key, b in models.items():
            out = design[i] @ b
            if key.startswith("direct"):
                pred = basis(t) @ out
            else:
                pred = (
                    np.sin(t[:, None] * FREQ + out[HARMONICS : 2 * HARMONICS]) @ out[:HARMONICS]
                    + out[-1]
                )
            e = pred - y
            zero = (pred - out[-1]) - (y - y.mean())
            rec["models"][key] = {
                "full_rmse_rad": rmse(e),
                "offset_excluded_rmse_rad": rmse(zero),
                "offset_diagnostic_error_rad": float(out[-1] - y.mean()),
            }
        if not inside:
            raise ValueError("Pinned selected source point outside selected hull")
        out = design[i] @ beta
        for point in np.linspace(float(t.min()), float(t.max()), 5):
            value = model.evaluate(*cond, point * RATIO)
            ref = float(np.sin(point * FREQ + out[HARMONICS : 2 * HARMONICS]) @ out[:HARMONICS])
            compiled_error = max(
                compiled_error,
                abs(value["periodic_te_rad"] - ref),
                abs(value["offset_diagnostic_only_rad"] - out[-1]),
            )
            admitted += 1
        records.append(rec)
    if compiled_error > 1e-11:
        raise ValueError("Compiled Eq4/host Eq3 independent arithmetic mismatch")
    rejected = 0
    for point in (
        (0, -0.13, 42, 0),
        (0, 0, 42, 0),
        (0, 0.3, 42, 0),
        (2000, 0.13, 42, 0),
        (0, 0.13, 80, 0),
        (float("nan"), 0.13, 42, 0),
    ):
        try:
            model.evaluate(*point)
        except ValueError:
            rejected += 1
        else:
            raise ValueError("Unsupported operating point unexpectedly admitted")
    aggregate = {}
    for key in models:
        aggregate[key] = {}
        for split in ("identification", "validation"):
            group = [r["models"][key] for r in records if r["split"] == split]
            aggregate[key][split] = {
                metric: float(np.mean([r[metric] for r in group])) for metric in group[0]
            }
    return {
        "dataset_doi": DATA_DOI,
        "dataset_version": DATA_VERSION,
        "license": LICENSE,
        "dataset_citation": CITATION,
        "paper_doi": PAPER_DOI,
        "reference_oeal": BASE,
        "source_kind": "transcription",
        "source_transcription_sha256": SOURCE_SHA256,
        "scope": SCOPE,
        "manifest_sha256": sha(json_bytes(MANIFEST)),
        "records": records,
        "source_rows": sum(r[-1] for r in MANIFEST),
        "source_bytes": sum(r[4] for r in MANIFEST),
        "train_files": int(sum(train)),
        "validation_files": int(sum(~train)),
        "frequencies": FREQ.tolist(),
        "train_polynomial_condition": float(np.linalg.cond(design[train])),
        "phase_min_resultant": resultant,
        "phase_aligned_span_rad": span,
        "aggregate": aggregate,
        "normalized_models": {k: b.tolist() for k, b in models.items()},
        "train_input_mean": mean.tolist(),
        "train_input_std": std.tolist(),
        "compiler_spec_sha256": [m.description["spec_sha256"] for m in model.components]
        + [model.offset.description["spec_sha256"]],
        "compiler_guarded_points": admitted,
        "guard_negative_tests": rejected,
        "compiler_max_independent_difference_rad": compiled_error,
        "offset_applied": False,
        "scientific_validation": "not_independently_validated",
        "native_closed_loop": False,
        "original_paper_full_reproduction": False,
        "hardware_acceptance": False,
    }


def run(source_root, output_dir, verify_only=False):
    out = Path(output_dir)
    if out.is_symlink() or (out.exists() and not verify_only):
        raise ValueError("Output directory must be fresh and not linked")
    if not out.parent.is_dir() or out.parent.is_symlink():
        raise ValueError("Output parent must be an existing local directory")
    verify_native()
    result = replay(load_source(source_root))
    payload = json_bytes(result)
    if verify_only:
        p = out / "result.json"
        if not out.is_dir() or p.is_symlink() or not p.is_file() or p.read_bytes() != payload:
            raise ValueError("Replay output differs: result.json")
    else:
        with tempfile.TemporaryDirectory(
            prefix=".bauer-transmission-stage-", dir=out.parent
        ) as temp:
            staged = Path(temp) / "result"
            staged.mkdir()
            p = staged / "result.json"
            p.write_bytes(payload)
            if sha(p.read_bytes()) != sha(payload):
                raise RuntimeError("Staged receipt hash mismatch")
            if out.exists() or out.is_symlink():
                raise ValueError("Output directory must remain fresh")
            staged.rename(out)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.source_root, args.output_dir, args.verify_only)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
