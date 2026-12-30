"""OLTEM exact comparator displays: source-dataset identity, not model replay."""
import argparse
import hashlib
import itertools
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as data_reader
from benchmarks import oltem_source_profile_fingerprint as prior

PRIOR_CODE = "e5c3dff056d916ebc94ddd75244d31913699399013ad8138fcc286b4000e7f3d"
PRIOR_RESULT = "36627d826efb36ab8e4f7f030c4c9268a1a69b6d33fc0376cd8dab16280e950a"
# Per figure, independent display calibration: edges, range, y tick pairs, legend exclusion.
FIGURES = {
    14: {
        "page": 15, "image": 1, "size": (1587, 795),
        "sha": "8e2bb98699101eaf2984f81e05180fef2a9571a1d1f3e5b01b1ef566762bb683",
        "label": "CNN-RNN",
        "cal": (
            ((60, 219, 497, 755), (36, 377), (59, 90), (375, 20), (590, 317, 365)),
            ((860, 1017, 1292, 1548), (36, 377), (43, 100), (375, 20), (1390, 317, 365)),
            ((65, 222, 497, 754), (431, 772), (485, 100), (766, 20), (580, 716, 760)),
            ((859, 1017, 1292, 1548), (429, 773), (475, 120), (765, 20), (1390, 716, 760)),
        ),
        "mse": (4.36, 1.51, 2.15, 5.22), "max": (5.3, 6.2, 5.2, 9.0),
    },
    16: {
        "page": 17, "image": 0, "size": (1623, 846),
        "sha": "2b50eca10b626be4b53108f84dc6d8508ca216e9d837f54a7cc285d086bf122d",
        "label": "OLTEM-SC-SE",
        "cal": (
            ((76, 231, 508, 765), (45, 384), (68, 90), (383, 20), (520, 304, 371)),
            ((896, 1053, 1327, 1581), (47, 389), (62, 100), (382, 20), (1340, 300, 376)),
            ((79, 237, 510, 765), (479, 817), (533, 100), (812, 20), (525, 744, 809)),
            ((897, 1053, 1327, 1582), (478, 818), (527, 120), (813, 20), (1340, 744, 810)),
        ),
        "mse": (3.94, 1.52, 2.40, 4.08), "max": (6.4, 4.4, 6.4, 7.9),
    },
    17: {
        "page": 18, "image": 0, "size": (1624, 851),
        "sha": "7f036b9513a572a76ee809f3757769f17c4f3abbe6c1b0c21df9bf6d74dcc77f",
        "label": "OLTEM-loss",
        "cal": (
            ((85, 241, 518, 773), (44, 384), (68, 90), (382, 20), (530, 304, 373)),
            ((899, 1055, 1327, 1581), (45, 383), (63, 100), (378, 20), (1345, 304, 373)),
            ((84, 241, 515, 773), (483, 822), (538, 100), (817, 20), (530, 744, 812)),
            ((899, 1057, 1325, 1582), (483, 822), (535, 120), (817, 20), (1340, 744, 812)),
        ),
        "mse": (4.58, 1.99, 3.04, 4.37), "max": (6.3, 5.1, 6.2, 8.6),
    },
}
SHIFTS = (-2, 0, 2)
THRESHOLDS = ((15, 8), (20, 10), (30, 15))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, size, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact input size/path mismatch")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact input SHA mismatch")
    return raw


def extract(pdf):
    from PIL import Image

    raw = exact(pdf, prior.PDF_BYTES, prior.PDF_SHA)
    result = {}
    with tempfile.TemporaryDirectory() as d:
        pd = Path(d) / "source.pdf"
        pd.write_bytes(raw)
        for n, f in FIGURES.items():
            prefix = Path(d) / f"fig{n}"
            subprocess.run(
                ["pdfimages", "-f", str(f["page"]), "-l", str(f["page"]),
                 "-png", str(pd), str(prefix)],
                check=True, timeout=60, capture_output=True,
            )
            with Image.open(Path(f"{prefix}-{f['image']:03}.png")) as im:
                rgb = im.convert("RGB")
                if rgb.size != f["size"] or sha(rgb.tobytes()) != f["sha"]:
                    raise ValueError(f"Figure {n} exact embedded RGB mismatch")
                result[n] = np.asarray(rgb).astype(np.int16)
    return result


def ink(image, cal, segment, threshold):
    edges, (lo, hi), _, _, legend = cal
    x0, x1 = edges[segment:segment+2]
    r, g, b = image[lo:hi, x0+4:x1-4].transpose(2, 0, 1)
    ys, xs = np.where((g-r > threshold[0]) & (g-b > threshold[1]))
    points = []
    for px in np.unique(xs):
        x = int(px)+x0+4
        y = ys[xs == px]+lo
        y = y[~((x >= legend[0]) & (y >= legend[1]) & (y <= legend[2]))]
        if len(y) and np.ptp(y) < 15:
            points.append((x, float(np.median(y))))
    if len(points) < 40:
        raise ValueError("insufficient unambiguous green measured-reference columns")
    return np.asarray(points)


def project(points, cal, segment, dx, dy):
    edges, _, a, b, _ = cal
    x0, x1 = edges[segment:segment+2]
    x, y = points.T
    fraction = (x-x0-dx)/(x1-x0)
    if np.any(fraction < 0) or np.any(fraction > 1):
        raise ValueError("outside displayed segment")
    return fraction, a[1]+(b[1]-a[1])*(y-a[0]-dy)/(b[0]-a[0])


def compare(image, f, profiles):
    results = []
    for seg in range(3):
        pm, stator, pm_margin, st_margin, counts = [], [], [], [], []
        for threshold in THRESHOLDS:
            pts = [ink(image, cal, seg, threshold) for cal in f["cal"]]
            counts.append(list(map(len, pts)))
            for dx, dy in itertools.product(SHIFTS, SHIFTS):
                projected = [
                    project(p, cal, seg, dx, dy)
                    for p, cal in zip(pts, f["cal"], strict=True)
                ]
                rank = prior.rank_profiles(projected, profiles)
                a = sorted(rank, key=lambda x: (x["pm_discovery_score"], x["profile"]))
                b = sorted(rank, key=lambda x: (x["stator_corroboration_score"], x["profile"]))
                pm.append(a[0]["profile"])
                stator.append(b[0]["profile"])
                pm_margin.append(a[1]["pm_discovery_score"]-a[0]["pm_discovery_score"])
                st_margin.append(b[1]["stator_corroboration_score"]-b[0]["stator_corroboration_score"])
        ids = sorted(set(pm))
        sid = sorted(set(stator))
        results.append({
            "segment": seg, "variant_count": len(pm), "pm_candidate_ids": ids,
            "stator_candidate_ids": sid,
            "common_unique_id": ids[0] if len(ids) == 1 and ids == sid else None,
            "pm_min_runner_margin_C": min(pm_margin),
            "stator_min_runner_margin_C": min(st_margin),
            "visible_columns_min": np.min(counts, axis=0).tolist(),
        })
    return results


def analyze(pdf, dataset, prior_result):
    for mod, digest in ((prior, PRIOR_CODE), (data_reader, prior.BASE_ENTRY_SHA)):
        path = Path(__file__).resolve().parent / Path(mod.__file__).name
        if Path(mod.__file__).resolve() != path or sha(path.read_bytes()) != digest:
            raise ValueError("reviewed prior parser identity mismatch")
    reviewed = json.loads(exact(prior_result, 248128, PRIOR_RESULT))
    previous = reviewed["candidate_profiles"]
    if previous != [60, 62, 74] or reviewed["data_sha256"] != data_reader.DATA_SHA256:
        raise ValueError("prior Fig12 evidence differs")
    images = extract(pdf)
    path = Path(dataset).absolute()
    if path.resolve() != path or not path.is_file() or path.stat().st_size != 300061411:
        raise ValueError("dataset exact path/size mismatch")
    data = data_reader.read_source(path)
    ids = data[:, -1].astype(int)
    profiles = {int(p): data_reader.ports(data[ids == p])[0] for p in sorted(set(ids))}
    results = []
    for n, f in FIGURES.items():
        segments = compare(images[n], f, profiles)
        candidates = [s["common_unique_id"] for s in segments]
        table = prior.TABLE3[f["label"]]
        results.append({
            "figure": n, "label": f["label"], "source_rgb_sha256": f["sha"],
            "source_rgb_size": f["size"], "source_figure_segments": segments,
            "candidate_profiles": candidates,
            "matches_prior_fig12_candidates": candidates == previous,
            "printed_mse_C2": f["mse"], "printed_max_abs_scalar": f["max"],
            "table3_scalar_matches": [
                a == b for figure, tab in ((f["mse"], table[0]), (f["max"], table[1]))
                for a, b in zip(figure, tab, strict=True)
            ],
            "max_abs_pm_printed_unit": "C2" if n == 17 else "C",
        })
    return {
        "doi": prior.DOI, "source_pdf_sha256": prior.PDF_SHA,
        "source_data_sha256": data_reader.DATA_SHA256, "source_data_doi": data_reader.DATA_DOI,
        "source_data_license": "CC BY-SA 4.0", "prior_fig12_result_sha256": PRIOR_RESULT,
        "prior_fig12_profiles": previous, "all_profile_count": len(profiles),
        "all_sample_count": len(data), "source_comparator_results": results,
        "author_training_split_known": False, "author_weights_available": False,
        "exact_source_samples_or_metric_aperture_verified": False,
        "full_paper_acceptance": False, "hardware_acceptance": False,
        "runner_sha256": sha(Path(__file__).read_bytes()),
    }


def encode(report):
    return (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def publish(path, raw, verify):
    p = Path(path).absolute()
    if p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unsafe output path")
    if verify:
        if not p.is_file() or p.read_bytes() != raw:
            raise ValueError("reviewed result differs")
        return
    if p.exists():
        raise ValueError("fresh result required")
    fd, temp = tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(temp, p)
    finally:
        os.unlink(temp)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source-pdf", "dataset", "prior-result", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.out, encode(analyze(a.source_pdf, a.dataset, a.prior_result)), a.verify_only)
