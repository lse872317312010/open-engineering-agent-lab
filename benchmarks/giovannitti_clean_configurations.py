"""Exact clean source workbook comparison; no optimizer, noise or mechanical model replay."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import secrets
import stat
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1007/s10845-022-01934-z"
COMMIT = "7c81edefe3e61479d234d5080d4627dbbf584733"
TREE = "d185272c73251ddc6b944ca0fa37ef9218d3bdb6"
PINS = {
    "benchmarks/frontier_giovannitti_backlash.py": (
        "a1de4ea94905bd62f18ee3e780c0f9b740f6ae332bad37785559f345de71e360"
    ),
    "benchmarks/giovannitti_noisy_families.py": (
        "e56252ee296fd72ed18f019a23a91e58c729bf8f213a1ef47f19cafd9625bc90"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
}
SOURCES = {
    "Speeddata3.xlsx": (
        47628,
        "b52fbd767ee9fe8754cb990ba8cf1401bcc15ad5e1fe44c85a79bf499fcaabc7",
        "9d52fc81430bd6dcbe76ab53fdb84a0f03eecb9c",
    ),
    "Speeddata4.xlsx": (
        47908,
        "0f440eed3289c769551145db52b380667928556d09e32c004c299edf7d17d83d",
        "7cfae42e2be04cca68170ea7fb89b517705b7a0b",
    ),
    "Speeddata5.xlsx": (
        48188,
        "60985ebcb422743c6174fcd956d42a8175b66643da38acfcac9c50fc0f7ccb19",
        "026c5f9e8e2a25755b925cb3e93c226d7b5d2abc",
    ),
    "Speeddata6.xlsx": (
        48156,
        "ecfaba9d72c65ee747cef40b5e6a53ea96779c4c91e778b1845129e6cd8389ed",
        "7f028a5b2351eb416fee3e222c5d742de574d4ff",
    ),
    "Speeddata7.xlsx": (
        48194,
        "18ee54f8bff0983a4e3669da6524a2ff75adce4a94096273765db37435208af3",
        "1e9209ac6a42f1377797c518907036125c6d2dad",
    ),
    "Speeddata8.xlsx": (
        48399,
        "7820b5f426bf2b2b3abcaae8ac614a169ea23b9bca14215fa0b71834cde0e86a",
        "90341078e501977e47fca3fb6915ba64c866ef51",
    ),
    "Speeddata9.xlsx": (
        48518,
        "7c1b8eeb2b2f04f6b9e6dab064ee1bbf36a01d5e4b436cdb6a07f91be993cac7",
        "971ab7994c3d92a594e5b3322166f65218680e40",
    ),
    "Speeddata10.xlsx": (
        48461,
        "3bfb17f4ea406a99d8801a0c311ac2f66e602accb1cba8d1d5f97c234579b34b",
        "a1fa27e60aba2f482adc3e45dbb521f88dc3aed9",
    ),
    "Speeddata11.xlsx": (
        48353,
        "f50cc8a502f7e357d98fbc4eb7b454b17b15a1cff40231cf6e4065e733e23bee",
        "35141f2bb2ecc3dacffee630f61ea6e3d7b889a6",
    ),
    "Speeddata12.xlsx": (
        48583,
        "fc6dd8de7a125e48964b5a280a4af143845fd0212ca1988218822ff9d96d855c",
        "30c4fc89fe1e579f4ba920cc50806eb24dee0c33",
    ),
    "Speeddata13.xlsx": (
        48334,
        "db7db4fc8810eacfb08e6df0e1a3ed9f406f4291e486e38e42c7cbf9047ed6f2",
        "c3973588d1be98b0663043e1fad4fe8b0863f06f",
    ),
    "LICENSE": (
        13827,
        "6fc9e709ccbfe0d77fbffa2427a983282be2eb88e47b1cdb49f21a83b4d1e665",
        "4153cd377537ff81e00f8a6453dc278600f4ef2b",
    ),
    "README.md": (
        298,
        "a92b209489143ffc876801b0b676437e4beb2fef4584270a30b32aa8aaec8820",
        "3fbb67aba54ef442b0ad18aae385842a37fc86c1",
    ),
}
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
# Positive-backlash theoretical A rows of paper Table 2; not workbook labels.
A_TABLE = (0.2769, 0.4159, 0.5245, 0.6263, 0.7246, 0.8162, 0.8976, 0.9757, 1.0639, 1.1385)
IDS = tuple(range(3, 14))
TOL = 5e-5
N = 2401
M = 2197


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root):
    p = Path(root).absolute()
    if p.resolve() != p or not p.is_dir():
        raise ValueError("exact unlinked source root required")
    for path, d in PINS.items():
        if sha((ROOT / path).read_bytes()) != d:
            raise ValueError("reviewed dependency differs")
    result = {}
    for name, (size, digest, blob) in SOURCES.items():
        path = p / name
        if path.resolve() != path or not path.is_file() or path.stat().st_size != size:
            raise ValueError("source member size or path differs")
        raw = path.read_bytes()
        if (
            sha(raw) != digest
            or hashlib.sha1(b"blob " + str(size).encode() + b"\0" + raw).hexdigest() != blob
        ):
            raise ValueError("source member byte identity differs")
        result[name] = raw
    return result


def read_workbook(raw, n):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = z.infolist()
        if (
            len(files) != 9
            or len({x.filename for x in files}) != 9
            or any(x.file_size > 1000000 for x in files)
        ):
            raise ValueError("workbook member inventory differs")
        book = ET.fromstring(z.read("xl/workbook.xml"))
        if [s.get("name") for s in book.findall(".//s:sheet", NS)] != [f"Speed_data_{n}"]:
            raise ValueError("workbook sheet identity differs")
        tree = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        if tree.find("s:dimension", NS).get("ref") != "A2:B2402":
            raise ValueError("workbook dimensions differ")
        rows = tree.findall(".//s:row", NS)
        if len(rows) != N:
            raise ValueError("blank first row or numeric inventory differs")
        values = []
        for i, row in enumerate(rows, 2):
            if row.get("r") != str(i) or [c.get("r") for c in row] != [f"A{i}", f"B{i}"]:
                raise ValueError("workbook row identity differs")
            if any(c.find("s:f", NS) is not None or c.get("t", "n") != "n" for c in row):
                raise ValueError("formula or nonnumeric source cell")
            values.append([float(c.findtext("s:v", namespaces=NS)) for c in row])
    t, v = np.array(values, dtype=float).T
    if (
        not np.isfinite(v).all()
        or not np.isfinite(t).all()
        or not np.allclose(t, np.arange(N) * 0.002, atol=1e-12, rtol=0)
    ):
        raise ValueError("nonfinite or mismatched workbook clock")
    return t, v


def rms(x):
    return float(np.sqrt(np.mean(x * x)))


def scalar_rms(x):
    return math.sqrt(math.fsum(float(v) ** 2 for v in x) / len(x))


def unit_fft(r):
    # fixed first 2400 timestamps span 12 nominal .4s periods, omit final
    # boundary sample without asserting periodicity/duplicate values.
    x = r[:2400].copy()
    x -= np.mean(x)
    y = np.fft.rfft(x)
    mag = np.abs(y)
    mag[1:-1] *= math.sqrt(2)
    norm = float(np.linalg.norm(mag))
    if norm <= 0:
        raise ValueError("zero spectrum")
    ref = math.sqrt(len(x)) * float(np.linalg.norm(x))
    error = abs(norm - ref)
    # direct independently evaluated two harmonic bins (2.5 and 12.5 Hz)
    defects = []
    for k in (12, 60):
        theta = math.tau * k / len(x)
        direct = complex(
            math.fsum(float(v) * math.cos(theta * i) for i, v in enumerate(x)),
            -math.fsum(float(v) * math.sin(theta * i) for i, v in enumerate(x)),
        )
        defects.append(abs(y[k] - direct))
    return mag / norm, error, max(defects)


def amplitude(r):
    med = float(np.median(r))
    return dict(
        positive_peak_rps=float(max(r)),
        negative_peak_magnitude_rps=-float(min(r)),
        absolute_peak_rps=float(max(abs(r))),
        half_peak_to_peak_rps=float((max(r) - min(r)) / 2),
        median_centered_positive_peak_rps=float(max(r) - med),
        median_centered_absolute_peak_rps=float(max(abs(r - med))),
    )


def analyze(n, r, reference, ref_spectrum):
    amps = amplitude(r)
    amp_matches = {k: [a for a in A_TABLE if abs(v - a) <= TOL] for k, v in amps.items()}
    lag = {}
    errors = []
    for name, k, sign in (
        ("notebook_antirepeat", 100, -1),
        ("paper_antirepeat", 102, -1),
        ("notebook_repeat", 200, 1),
        ("paper_repeat", 204, 1),
    ):
        x = r[k : k + M] - sign * r[:M]
        lag[name] = rms(x)
        errors.append(abs(lag[name] - scalar_rms(x)))
    spectrum, parseval, dft = unit_fft(r)
    ratio = r / max(abs(r))
    ref_ratio = reference / max(abs(reference))
    return dict(
        workbook_id=n,
        rows=N,
        residual_rms_rps=rms(r),
        median_residual_rps=float(np.median(r)),
        amplitudes=amps,
        table2_display_match_candidates=amp_matches,
        common_lag_rows=M,
        lag_rms_rps=lag,
        lag_scalar_reference_max_error_rps=max(errors),
        fixed_grid_normalized_shape_rms=rms(ratio - ref_ratio),
        fixed_grid_correlation=float(np.corrcoef(r, reference)[0, 1]),
        phase_invariant_fft_unit_magnitude_l2_distance=float(
            np.linalg.norm(spectrum - ref_spectrum)
        ),
        fft_parseval_abs_error=parseval,
        fft_direct_two_bins_max_abs_error=dft,
    )


def run(root):
    blobs = pinned(root)
    records = {n: read_workbook(blobs[f"Speeddata{n}.xlsx"], n) for n in IDS}
    ref = records[12][1] - 100
    spec, *_ = unit_fft(ref)
    rows = [analyze(n, records[n][1] - 100, ref, spec) for n in IDS]
    # Exact positive scaling/circular shift of the same finite spectrum is
    # invariant by construction; independent fixed negative control on a
    # single complete reference window, not a physical experiment.
    shifted = np.r_[np.roll(ref[:2400], 17) * 2.3, 0.0]
    shifted_spectrum, *_ = unit_fft(shifted)
    invariant = float(np.linalg.norm(shifted_spectrum - spec))
    return dict(
        doi=DOI,
        source_commit=COMMIT,
        source_tree=TREE,
        source_sha256={k: v[1] for k, v in SOURCES.items()},
        source_git_blob_sha1={k: v[2] for k, v in SOURCES.items()},
        dependency_sha256=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        workbook_count=11,
        new_workbooks=10,
        prior_reference_workbook=12,
        workbook_label_to_paper_backlash_confirmed=False,
        source_paper_positive_backlash_levels=10,
        source_paper_noise_only_no_backlash_evaluation_reported=True,
        table2_theoretical_A_rps=list(A_TABLE),
        table2_display_half_last_digit_rps=TOL,
        nearest_any_stored_amplitude_to_table2_positive_A_rps=min(
            abs(v - a) for q in rows for v in q["amplitudes"].values() for a in A_TABLE
        ),
        any_exact_amplitude_match=any(
            any(q["table2_display_match_candidates"].values()) for q in rows
        ),
        simulation_record_scope_only=True,
        new_native_dynamic_steps=0,
        fixed_circular_shift_scale_invariant_l2_distance=invariant,
        original_numerical_acceptance=False,
        independent_hardware=False,
        original_optimizer_replayed=False,
        noise_comparisons_replayed=False,
        rows=rows,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)

    def check(path):
        return atom.checked_output(
            atom.checked_output(path, ROOT, a.verify_only), a.source, a.verify_only
        )

    path = check(a.output)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(run(a.source), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        check(path)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or (stream.read(len(raw) + 1) != raw)
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".giov-clean-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            check(path)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
