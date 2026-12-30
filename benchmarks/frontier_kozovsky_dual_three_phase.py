"""Kaufmann/Kozovsky 10 kHz two healthy dyno recordings, source-scoped diagnostics."""

import argparse
import hashlib
import io
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, paper_source, transforms

BASE = "433933085603fae741006f7c62c0f74933398bc9"
REPO = Path(__file__).resolve().parents[1]
DOI = "10.4230/OASIcs.DX.2024.18"
DATASET = "10.5281/zenodo.13889418"
PAPER = "paper.pdf"
META = "meta.json"
PAPER_SHA = "7778c631178219937dc28b7239405f73ce90966a4224712985c6ef216ba2a99f"
PINS = {
    "spd10-5000rpm_flt0z_0NM.mat": (
        21868833, "68c12378db1a4c1f8b9599a3d370a4bd",
        "84febf7d90621a0875d4f55f3193d9e6206717e2a3874df8223dcd1983ca0bfd",
    ),
    "spd10-5000rpm_flt0z_25NM.mat": (
        23893309, "c5cd94592549ed56a5fb1b7a0c1fef6d",
        "71fd7681a9a85f809b72261f19dda70b71a18591b28c053930a32711a6344b89",
    ),
}
DEPS = {
    algorithm_model: (
        "src/oeal/algorithm_model.py",
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    paper_source: (
        "src/oeal/paper_source.py",
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    ),
    transforms: (
        "src/oeal/transforms.py",
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ),
}
N = 415001
FS = 10000
POLES = 10
ANCHOR = (
    "Kaufmann et al. VOR page 18:12 Algorithm 1 line 3 uses nearest integer of "
    "120/(reference speed rpm * pole pairs) times period count times sampling rate; "
    "page 18:12 text declares 10 pole pairs, three periods and 10000 Hz. "
    "The alternative 60 factor is an independent physical rpm-to-cycle conversion, "
    "not a silent change to Algorithm 1."
)
FIELDS = tuple(
    [f"Currents_SubSys{k}_{x}" for k in (1, 2) for x in ("A", "B", "C", "d", "q")]
    + ["SinCos_Electrical_Cos", "SinCos_Electrical_Sin", "Speed_rad_el",
       "Speed_requred_rad_el", "Speed_requred_rpm", "Speed_rpm", "Time"]
    + [f"Voltage_SubSys{k}_{x}" for k in (1, 2) for x in ("d", "q")]
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bounded(path, size):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular authorized local input")
    with path.open("rb") as reader:
        raw = reader.read(size+1)
    if len(raw) > size or not raw:
        raise ValueError("Input length exceeds bound")
    return raw


def read_pinned(path, size, digest, md5=None):
    raw = read_bounded(path, size)
    if len(raw) != size or sha(raw) != digest:
        raise ValueError("Source identity mismatch")
    if md5 is not None and hashlib.md5(raw).hexdigest() != md5:
        raise ValueError("Source MD5 mismatch")
    return raw


def validate_meta(raw):
    m = json.loads(raw)
    try:
        md = m["metadata"]
        w = (
            m["id"] == 13889418 and md["doi"] == DATASET
            and str(md["version"]) == "1.0" and md["license"]["id"] == "cc-by-4.0"
            and md["publication_date"] == "2024-10-04"
            and md["access_right"] == "open"
        )
        files = {f["key"]: f for f in m["files"]}
        for name, (size, checksum, _) in PINS.items():
            w = w and files[name]["size"] == size and files[name]["checksum"] == "md5:"+checksum
        w = w and len(files) == 56
        w = w and any(
            r["identifier"].lower() == DOI.lower() and r["relation"] == "isReferencedBy"
            for r in md["related_identifiers"]
        )
    except (KeyError, TypeError) as exc:
        raise ValueError("Dataset metadata missing fields") from exc
    if not w:
        raise ValueError("Dataset metadata/rights mismatch")


def build_window_model():
    for mod, (rel, digest) in DEPS.items():
        p = REPO / rel
        if Path(mod.__file__).resolve() != p.resolve() or sha(p.read_bytes()) != digest:
            raise ValueError("OEAL source pin mismatch")
    raw = ANCHOR.encode()
    src = {
        "schema": "oeal.paper-source/1", "source_kind": "transcription",
        "citation": DOI+" verified VOR p18:12 Algorithm 1 and independent dimensional check",
        "source_sha256": sha(raw), "extractor": "utf8",
        "pages": [{"page": 1, "text": ANCHOR, "sha256": sha(raw)}],
    }
    anc = {"page": 1, "start": 0, "end": len(ANCHOR), "sha256": sha(raw)}
    spec = {
        "schema": "oeal.algorithm-spec/1", "id": "kaufmann-adaptive-window",
        "source_sha256": sha(raw), "period_s": 1 / FS,
        "assumptions": [
            "Window count from reference rpm only after positive-speed host check.",
            "Literal 120 factor retained beside independent 60 conversion.",
            "Host nearest-100 speed bins, nearest integer, causal trailing windows; "
            "not proven identical to author preprocessing.",
            "Normalized scalar ports: units are documented counts/rpm, not a plant model.",
        ],
        "inputs": {"rpm": "1", "factor": "1"},
        "parameters": {k: {"value": v, "unit": "1"} for k, v in
                       {"pole_pairs": POLES, "periods": 3, "fs": FS}.items()},
        "states": {},
        "equations": [{"name": "window", "unit": "1",
                       "expr": "factor*periods*fs/(rpm*pole_pairs)", "anchor": anc}],
        "outputs": {"window": "window"}, "updates": {},
    }
    return algorithm_model.compile_model(spec, src)


def window_length(model, rpm, factor):
    if not math.isfinite(rpm) or rpm <= 0 or factor not in (60, 120):
        raise ValueError("Window undefined outside positive-speed 60/120 hypotheses")
    predicted = model.step({"rpm": float(rpm), "factor": factor})["outputs"]["window"]
    reference = factor*3*FS/(rpm*POLES)
    if not math.isclose(predicted, reference, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError("Window compiler/reference mismatch")
    length = round(predicted)
    if length < 1:
        raise ValueError("Window rounded to zero samples")
    return length


def load_record(raw):
    try:
        from scipy.io import loadmat, whosmat
    except ImportError as exc:
        raise ValueError("Optional scipy.io required to read pinned MATLAB files") from exc
    inventory = whosmat(io.BytesIO(raw))
    expected = {k: ((N, 1), "double" if k == "Time" else "single") for k in FIELDS}
    actual_inventory = {k: (shape, dtype) for k, shape, dtype in inventory}
    if len(inventory) != len(FIELDS) or actual_inventory != expected:
        raise ValueError("Unexpected MAT variable schema")
    obj = loadmat(io.BytesIO(raw), variable_names=list(FIELDS), squeeze_me=True,
                  verify_compressed_data_integrity=True)
    d = {}
    for k in FIELDS:
        v = obj[k]
        if v.shape != (N,) or not np.all(np.isfinite(v)):
            raise ValueError("Invalid shape or nonfinite MAT data")
        d[k] = v.astype(float)
    if not np.allclose(d["Time"], np.arange(N)/FS, rtol=0, atol=1e-10):
        raise ValueError("Time-grid identity mismatch")
    return d


def err(actual, reference):
    e = abs(actual-reference)
    return {"vector_rms": float(np.sqrt(np.mean(e*e))), "maximum": float(np.max(e))}


def phase_current(d, k):
    return np.column_stack([d[f"Currents_SubSys{k}_{x}"] for x in ("A", "B", "C")])


def transform_audit(abc, theta, cosine, sine, logged):
    aa, bb, cc = abc.T
    z = (2*aa-bb-cc)/3+1j*(bb-cc)/np.sqrt(3)
    zero = (aa+bb+cc)/3
    unit_reference = z*np.exp(-1j*theta)
    native = np.empty(len(abc), dtype=complex)
    measured_basis = np.empty(len(abc), dtype=complex)
    inverse_error = 0.0
    for i, (a, b, c) in enumerate(abc):
        alpha, beta, o = transforms.clarke(float(a), float(b), float(c))
        dd, qq = transforms.park(alpha, beta, float(theta[i]))
        native[i] = complex(dd, qq)
        measured_basis[i] = complex(
            alpha*cosine[i]+beta*sine[i], -alpha*sine[i]+beta*cosine[i]
        )
        if i % 100 == 0:
            rec = transforms.inverse_clarke(*transforms.inverse_park(dd, qq, float(theta[i])), o)
            inverse_error = max(
                inverse_error, *(abs(v-w) for v, w in zip(rec, (a,b,c), strict=True))
            )
    direct = z*(cosine-1j*sine)
    native_parity = err(native, unit_reference)
    measured_parity = err(measured_basis, direct)
    if max(native_parity["maximum"], measured_parity["maximum"], inverse_error) > 1e-10:
        raise ValueError("OEAL transform/reference mismatch")
    return {
        "native_unit_angle_vs_independent": native_parity,
        "native_clarke_logged_basis_vs_independent": measured_parity,
        "native_unit_angle_vs_logged_dq_A": err(native, logged),
        "native_clarke_logged_basis_vs_logged_dq_A": err(measured_basis, logged),
        "inverse_with_zero_every_100th_max_A": inverse_error,
        "measured_zero_rms_A": float(np.sqrt(np.mean(zero*zero))),
        "measured_zero_max_abs_A": float(np.max(abs(zero))),
        "negative_wrong_rotation_vs_logged_dq_A": err(z*np.exp(1j*theta), logged),
        "negative_reconstructed_third_phase_vs_logged_dq_A": err(
            (aa+1j*(aa+2*bb)/np.sqrt(3))*np.exp(-1j*theta), logged
        ),
    }


def rms_audit(abc, ref, phase, model, factor):
    # Host conditional discretization, not a claim about undocumented author rounding.
    bins = np.rint(ref/100).astype(int)*100
    changes = np.r_[0, np.flatnonzero(bins[1:] != bins[:-1])+1]
    start_of_bin = np.maximum.accumulate(np.where(np.isin(np.arange(len(ref)), changes),
                                                 np.arange(len(ref)), 0))
    prefix = np.vstack((np.zeros(abc.shape[1]), np.cumsum(abc*abc, axis=0)))
    invalid = {"nonpositive_speed_bin": 0, "insufficient_history": 0, "cross_speed_bin": 0}
    admitted = []
    cycles = []
    lengths = []
    max_delta = 0.0
    for end in range(0, len(ref), 100):
        rpm = int(bins[end])
        if rpm <= 0:
            invalid["nonpositive_speed_bin"] += 1
            continue
        length = window_length(model, rpm, factor)
        start = end+1-length
        if start < 0:
            invalid["insufficient_history"] += 1
            continue
        if start < start_of_bin[end]:
            invalid["cross_speed_bin"] += 1
            continue
        direct = np.sqrt(np.mean(abc[start:end+1]**2, axis=0))
        sums = (prefix[end+1]-prefix[start])/length
        if np.any(sums < 0):
            raise ValueError("Negative prefix energy")
        fast = np.sqrt(sums)
        max_delta = max(max_delta, float(np.max(abs(fast-direct))))
        admitted.append(fast)
        cycles.append(abs(float(phase[end]-phase[start]))/(2*math.pi))
        lengths.append(length)
    if not admitted or max_delta > 1e-8:
        raise ValueError("Adaptive RMS independent comparison failed")
    m = np.asarray(admitted)
    return {
        "factor": factor, "admitted": len(admitted), "rejected": invalid,
        "candidate_count": len(range(0, len(ref), 100)),
        "reference_periods": factor/60*3,
        "window_length_samples_min_max": [min(lengths), max(lengths)],
        "measured_electrical_cycles_min_median_max": [
            min(cycles), float(np.median(cycles)), max(cycles)
        ],
        "rms_channel_mean_A": [float(v) for v in np.mean(m, axis=0)],
        "prefix_vs_direct_rms_max_A": max_delta,
    }


def analyze(d, model):
    cosine, sine = d["SinCos_Electrical_Cos"], d["SinCos_Electrical_Sin"]
    radius = np.hypot(cosine, sine)
    if np.any(radius < .999) or np.any(radius > 1.001):
        raise ValueError("Logged sine/cosine pair outside admitted unit-vector neighbourhood")
    theta = np.arctan2(sine, cosine)
    phase = np.unwrap(theta)
    rpm, ref = d["Speed_rpm"], d["Speed_requred_rpm"]
    electrical = d["Speed_rad_el"]
    audits = {}
    for k in (1, 2):
        abc = phase_current(d, k)
        logged = d[f"Currents_SubSys{k}_d"]+1j*d[f"Currents_SubSys{k}_q"]
        audits[str(k)] = transform_audit(abc, theta, cosine, sine, logged)
    abc = np.column_stack((phase_current(d, 1), phase_current(d, 2)))
    return {
        "samples": len(ref), "duration_s": float(d["Time"][-1]-d["Time"][0]),
        "nominal_sample_period_s": 1/FS,
        "max_time_grid_error_s": float(np.max(abs(d["Time"]-np.arange(N)/FS))),
        "ref_speed_min_max_rpm": [float(ref.min()), float(ref.max())],
        "measured_speed_min_max_rpm": [float(rpm.min()), float(rpm.max())],
        "speed_tracking_rms_rpm": err(rpm, ref)["vector_rms"],
        "pole_pair_speed_unit_conversion_max_rad_s": err(
            electrical, rpm*POLES*2*np.pi/60
        )["maximum"],
        "reference_unit_conversion_max_rad_s": err(
            d["Speed_requred_rad_el"], ref*POLES*2*np.pi/60
        )["maximum"],
        "logged_sincos_norm_min_max": [float(radius.min()), float(radius.max())],
        "transform_audit": audits,
        "adaptive_rms": [rms_audit(abc, ref, phase, model, factor) for factor in (120, 60)],
        "scope": "Healthy data, load target only, not measured torque or voltage at terminals.",
    }


def render(root):
    meta = read_bounded(root/META, 100000)
    validate_meta(meta)
    paper = read_pinned(root/PAPER, 17698095, PAPER_SHA)
    if not paper.startswith(b"%PDF-"):
        raise ValueError("Expected exact VOR PDF")
    model = build_window_model()
    runs = {}
    for name, (size, md5, digest) in PINS.items():
        raw = read_pinned(root/name, size, digest, md5)
        d = load_record(raw)
        runs[name] = analyze(d, model)
    return {
        "schema": "oeal.kozovsky-dual-three-phase-data/1", "reference_oeal_commit": BASE,
        "paper_doi": DOI, "dataset_doi": DATASET, "dataset_version": "1.0",
        "paper_edition": "Verified 21-page VOR CC BY 4.0, DOI publication 2024-11-26",
        "dataset_license": "CC BY 4.0", "paper_sha256": PAPER_SHA,
        "source_files": {k: {"bytes": n, "md5": m, "sha256": h} for k,(n,m,h) in PINS.items()},
        "paper_reported_duration_s": 54.0, "paper_reported_reference_max_rpm": 4700,
        "actual_files_have_shorter_duration": True,
        "paper_factor_120_vs_dimensional_factor_60_both_retained": True,
        "compiler_description": model.description,
        "runs": runs, "samples_total": sum(v["samples"] for v in runs.values()),
        "raw_data_exported": False, "author_code_or_FMU_executed": False,
        "author_fault_classifier_reproduced": False, "native_dynamic_simulation_verified": False,
        "independent_hardware_verified": False, "full_scientific_acceptance": False,
    }


def json_bytes(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def run(root, out, *, verify_only=False):
    target = Path(out)
    if verify_only:
        if not target.is_dir() or target.is_symlink():
            raise ValueError("Missing or linked output directory")
    elif target.exists() or target.is_symlink():
        raise ValueError("Output exists")
    result = json_bytes(render(Path(root)))
    receipt = json_bytes({
        "schema": "oeal.kozovsky-data-receipt/1", "dataset_doi": DATASET,
        "reference_oeal_commit": BASE,
        "artifacts": {"result.json": {"bytes": len(result), "sha256": sha(result)}},
    })
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if set(files) != {p.name for p in target.iterdir()}:
            raise ValueError("Unexpected receipt inventory")
        for name, data in files.items():
            p = target/name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != data:
                raise ValueError("Receipt replay mismatch")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp)/"result"
            stage.mkdir()
            for name, data in files.items():
                (stage/name).write_bytes(data)
            if target.exists() or target.is_symlink():
                raise ValueError("Output exists")
            stage.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args()
    try:
        run(a.source_root, a.out, verify_only=a.verify_only)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
