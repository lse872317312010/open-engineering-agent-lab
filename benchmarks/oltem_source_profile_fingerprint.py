"""OLTEM source Figure12 holdout profile identity diagnostic; no author model inference."""
import argparse
import hashlib
import itertools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as thermal

DOI = "10.3390/ai6080173"
PDF_SHA = "66fa55725a4bd296954e31da8f262d701dd3156d8a64e1eb95eb1ce4e6383417"
PDF_BYTES = 4246244
IMAGE_SHA = "f239b672ac22c3bd189f0f6a6fb5aede7a8239a446ea90c4a9d79fa89b013c6f"
IMAGE_SIZE = (1557, 822)
BASELINE_SHA = "e152cb275c833f667786892645394891c89f06ef7130bc47aa42278a809c3102"
BASE_ENTRY_SHA = "e13a89f6aaed991dd2b00b4b78b4d4f89d615af0757caf3ef2301ab2e342d73f"
# Fig12 visible segment edges, plot y range, two y axis ticks, legend exclusion
# (minimum x, top y, bottom y); selected without access to author code.
CAL = (
    ((75, 227, 496, 745), (42, 373), (65, 90), (372, 20), (500, 264, 331)),
    ((855, 1007, 1273, 1520), (42, 374), (51, 100), (372, 20), (1275, 293, 357)),
    ((74, 228, 496, 745), (446, 787), (498, 100), (785, 20), (500, 680, 770)),
    ((866, 1013, 1276, 1520), (446, 783), (485, 120), (779, 20), (1280, 705, 773)),
)
GREEN = ((15, 8), (20, 10), (30, 15))
SHIFT = (-2, 0, 2)
FIG12_MSE = (3.63, .84, 1.94, 3.74)
FIG12_MAX = (5.83, 4.34, 6.02, 8.21)
# Table3 separate reported MSE/Max.Abs observations, not overridden by Figure12.
TABLE3 = {
    "TNN": ((5.16, 2.32, 3.38, 6.38), (6.6, 6.1, 6.9, 9.8)),
    "CNN-RNN": ((4.36, 1.51, 2.15, 5.22), (5.3, 6.2, 5.2, 9.0)),
    "OLTEM-SC-SE": ((3.94, 1.52, 2.4, 4.08), (6.4, 4.4, 6.4, 7.9)),
    "OLTEM-loss": ((4.58, 1.99, 3.04, 4.37), (6.3, 5.1, 6.2, 8.6)),
    "OLTEM": ((3.77, .91, 2.11, 3.31), (5.7, 5.4, 7.3, 9.1)),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def source_image(pdf):
    pdf = Path(pdf)
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("OLTEM exact source PDF identity/size mismatch")
    raw = pdf.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("OLTEM exact source PDF SHA mismatch")
    if not shutil.which("pdfimages"):
        raise ValueError("Poppler pdfimages required")
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"source.pdf"
        path.write_bytes(raw)
        prefix = Path(d)/"img"
        subprocess.run(["pdfimages", "-f", "14", "-l", "14", "-png", str(path), str(prefix)],
                       check=True, timeout=60, capture_output=True)
        with Image.open(Path(d)/"img-000.png") as im:
            image = im.convert("RGB")
            if image.size != IMAGE_SIZE or sha(image.tobytes()) != IMAGE_SHA:
                raise ValueError("OLTEM exact Fig12 source pixels mismatch")
            return np.asarray(image).astype(np.int16)


def ink_points(image, segment, channel, threshold):
    edges, y_range, _, _, legend = CAL[channel]
    x0, x1 = edges[segment:segment+2]
    lo, hi = y_range
    r, g, b = image[lo:hi, x0+4:x1-4].transpose(2, 0, 1)
    ys, xs = np.where((g-r > threshold[0]) & (g-b > threshold[1]))
    points = []
    rejected = 0
    for px in np.unique(xs):
        x = int(px)+x0+4
        y = ys[xs == px]+lo
        y = y[~((x >= legend[0]) & (y >= legend[1]) & (y <= legend[2]))]
        if not len(y) or np.ptp(y) >= 15:
            rejected += 1
            continue
        points.append((x, float(np.median(y))))
    if len(points) < 60:
        raise ValueError("insufficient unambiguous green source columns")
    return np.asarray(points), rejected


def project(points, segment, channel, dx, dy):
    edges, _, a, b, _ = CAL[channel]
    x0, x1 = edges[segment:segment+2]
    x, y = points.T
    fraction = (x-x0-dx)/(x1-x0)
    if np.any(fraction < 0) or np.any(fraction > 1):
        raise ValueError("source projection outside segment")
    temperature = a[1]+(b[1]-a[1])*(y-a[0]-dy)/(b[0]-a[0])
    return fraction, temperature


def rank_profiles(projected, profiles):
    """Rank all profiles; PM discovery independent of other three-channel corroboration."""
    result = []
    for pid, p in profiles.items():
        errors = []
        for channel, (fractions, displayed) in enumerate(projected):
            idx = np.rint(fractions*(len(p)-1)).astype(int)
            errors.append(float(np.sqrt(np.mean((p[idx, channel]-displayed)**2))))
        result.append({"profile": pid, "samples": len(p), "visible_score_rmse_C": errors,
                       "pm_discovery_score": errors[0],
                       "stator_corroboration_score": sum(errors[1:])/3})
    return result


def length_guard(segment):
    """Independent PM x-axis tick guard 0 to 60000, not profile-shape ranking."""
    left, right = CAL[0][0][segment:segment+2]
    values = [60000*(b-a)/(d-c) for a, b, c, d in itertools.product(
        (left-2., left+2.), (right-2., right+2.), (75.-2, 75.+2), (703.-2, 703.+2))]
    return [min(values), max(values)]


def fingerprints(image, profiles):
    result = []
    for seg in range(3):
        trials = []
        nominal_candidates = None
        for threshold in GREEN:
            arrays = [ink_points(image, seg, ch, threshold) for ch in range(4)]
            for dx, dy in itertools.product(SHIFT, SHIFT):
                projected = [project(p, seg, ch, dx, dy) for ch, (p, _) in enumerate(arrays)]
                rank = rank_profiles(projected, profiles)
                pm = sorted(rank, key=lambda x: (x["pm_discovery_score"], x["profile"]))
                stator = sorted(rank, key=lambda x: (x["stator_corroboration_score"], x["profile"]))
                trials.append({"green_threshold": threshold, "x_shift_px": dx, "y_shift_px": dy,
                               "visible_columns": [len(p) for p, _ in arrays],
                               "rejected_ambiguous_columns": [n for _, n in arrays],
                               "pm_top_two": pm[:2], "stator_top_two": stator[:2]})
                if threshold == (20, 10) and dx == dy == 0:
                    nominal_candidates = rank
        winners = {row["pm_top_two"][0]["profile"] for row in trials}
        holdout = {row["stator_top_two"][0]["profile"] for row in trials}
        candidate = next(iter(winners)) if len(winners) == 1 and winners == holdout else None
        guard = length_guard(seg)
        length = len(profiles[candidate]) if candidate is not None else None
        result.append({"segment_index": seg, "variants": trials,
                       "nominal_all_69_candidate_scores": nominal_candidates,
                       "pm_winner_ids": sorted(winners), "stator_winner_ids": sorted(holdout),
                       "candidate_profile": candidate,
                       "candidate_length": length, "display_length_guard_samples": guard,
                       "candidate_length_in_guard":
                           length is not None and guard[0] <= length <= guard[1],
                       "pm_min_runner_margin_C": min(t["pm_top_two"][1]["pm_discovery_score"]
                                                     - t["pm_top_two"][0]["pm_discovery_score"]
                                                     for t in trials),
                       "stator_min_runner_margin_C": min(
                           t["stator_top_two"][1]["stator_corroboration_score"]
                           - t["stator_top_two"][0]["stator_corroboration_score"] for t in trials)})
    return result


def baseline_context(path, candidates):
    if path is None:
        return None
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != 7740:
        raise ValueError("reviewed prior baseline summary identity/size mismatch")
    raw = path.read_bytes()
    if sha(raw) != BASELINE_SHA:
        raise ValueError("reviewed prior baseline summary SHA mismatch")
    x = json.loads(raw)
    if x["test_ids"] != candidates or x["source_sha256"] != thermal.DATA_SHA256:
        raise ValueError("prior measured baseline profile/source mismatch")
    rmse = x["test_sample_weighted_rmse_C"]
    return {"reviewed_baseline_summary_sha256": BASELINE_SHA,
            "prior_baseline_sample_weighted_mse_C2": [[v*v for v in row] for row in rmse],
            "prior_baseline_order": ["independent_positive_rates", "independent_reciprocal_rates"],
            "prior_test_transitions": x["test_transitions"],
            "training_split_and_model_equal_to_oltem_verified": False}


def reported_metric_audit():
    full = TABLE3["OLTEM"]
    return {"figure12": {"mse_C2": FIG12_MSE, "maximum_C": FIG12_MAX},
            "table3": TABLE3,
            "table3_oltem_minus_fig12_mse_C2":
                 [a-b for a, b in zip(full[0], FIG12_MSE, strict=True)],
            "table3_oltem_minus_fig12_max_C":
                 [a-b for a, b in zip(full[1], FIG12_MAX, strict=True)],
            "table3_oltem_lower_mse_all_nodes_vs_all": all(
                a < b for label, model in TABLE3.items() if label != "OLTEM"
                for a, b in zip(full[0], model[0], strict=True)),
            "table3_maximum_other_model_better": {
                name: [node for node, a, b in zip(thermal.NAMES, m[1], full[1], strict=True)
                       if a < b] for name, m in TABLE3.items() if name != "OLTEM"},
            "same_split_and_run_for_fig12_table3_verified": False}


def run(pdf, dataset, baseline, out):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError("fresh output required")
    parser = Path(__file__).resolve().parents[1]/"benchmarks/f_tnn_real_data.py"
    if Path(thermal.__file__).resolve() != parser or sha(parser.read_bytes()) != BASE_ENTRY_SHA:
        raise ValueError("prior exact data parser identity mismatch")
    image = source_image(pdf)
    data = thermal.read_source(dataset)
    ids = data[:, -1].astype(int)
    profiles = {int(pid): thermal.ports(data[ids == pid])[0] for pid in sorted(set(ids))}
    if len(profiles) != 69:
        raise ValueError("unexpected exact source profile inventory")
    results = fingerprints(image, profiles)
    candidates = [seg["candidate_profile"] for seg in results]
    # Never silently promote ambiguous matching or claim unknown author split.
    matched = None not in candidates and len(set(candidates)) == 3 and all(
        seg["candidate_length_in_guard"] for seg in results)
    if baseline is not None and not matched:
        raise ValueError("cannot compare prior baseline to unresolved source profiles")
    result = {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_pdf_bytes": PDF_BYTES,
              "source_fig12_rgb_sha256": IMAGE_SHA, "source_paper_license": "CC BY 4.0",
              "data_doi": thermal.DATA_DOI, "data_sha256": thermal.DATA_SHA256,
              "data_license": "CC BY-SA 4.0", "candidate_profiles": candidates,
              "candidate_matching_unique_under_guards": matched,
              "candidate_profile_rows":
                  sum(len(profiles[p]) for p in candidates) if matched else None,
              "author_profile_ids_explicit": False,
              "author_train_validation_split_known": False, "author_model_weights_available": False,
              "all_profile_count": len(profiles), "all_sample_count": len(data),
              "source_fingerprint_segments": results,
              "reported_metrics": reported_metric_audit(),
              "prior_measured_baseline_context": baseline_context(baseline, candidates),
              "original_numerical_reproduction": False, "hardware_acceptance": False,
              "limitations": [
                  "Source image visible green ink only, partly occluded by prediction line/labels.",
              "Candidate IDs inferred from exact data and display, not author metadata.",
              "Nearest normalized sample matching; shifts not complete image uncertainty.",
                  "Independent stator corroboration, no training or fitting model here.",
                  "Author 8:2 partition and preprocessing, weights and seed not disclosed.",
                  "Prior baseline uses different training setup and no author-model claim.",
                  "Figure12 and Table3 reported metrics both retained, no author error assertion."],
              "entry_sha256": sha(Path(__file__).read_bytes())}
    encoded = encode(result)
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        stage = Path(d)/"stage"
        stage.mkdir()
        (stage/"result.json").write_bytes(encoded)
        (stage/"receipt.json").write_bytes(encode({"source_pdf_sha256": PDF_SHA,
                                                   "source_data_sha256": thermal.DATA_SHA256,
                                                   "result_sha256": sha(encoded)}))
        if out.exists() or out.is_symlink():
            raise ValueError("fresh output required")
        stage.rename(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--dataset", required=True, type=Path)
    p.add_argument("--baseline-result", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    run(args.source_pdf, args.dataset, args.baseline_result, args.out)
