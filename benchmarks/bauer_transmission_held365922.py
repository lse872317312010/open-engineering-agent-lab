"""Train-only regeneration and one exact new validation trial; no old validation replay."""

import argparse
import hashlib
import json
import os
import secrets
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import bauer_transmission_subset as old
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/bauer_transmission_subset.py": (
        "f6d4618420bb7ba91b8417b9ac35a0de8d033c2b100edcc976e3c80d5ffa3f52"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
TRAIN_ZIP = (24972813, "a6d7600aec05c5ba1c0896cf68d4c31e8695a2214305f9fc524e458a21661e4a")
METADATA = (235865, "9c8601f911a93d1aea8dd58a4da687406f453e31d0cda1bde7d2163fe89292e5")
RECORD = (
    365922,
    "validation",
    "tau_load=500.0_theta_dot=0.0873_T=30.3.csv",
    (500.0, 0.0873, 30.3),
    5750009,
    "6eb27971f04f852af66892e0f2e6afa6",
    "ac4f0e3fae77732be33b1e88e4f915a8ba81cafe5a38343ac12883e250fce311",
    143945,
)
TRAIN = tuple(r for r in old.MANIFEST if r[1] == "identification")
TRAIN_RUNNER = "f8723dd4525ba60f8791c3a5828747eb6301145ba662431f82a6aea3c5c5d540"
FROZEN_SHA = "03d17fa2ee183f528736b904de32447653079b6a8357cc0a828f022ed109ce86"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, ident):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != ident[0]:
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != ident[1]:
        raise ValueError("source identity differs")
    return raw


def dependencies():
    for name, digest in PINS.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("dependency differs")
    old.verify_native()


def train_only(archive):
    dependencies()
    pin(archive, TRAIN_ZIP)
    stats = []
    records = []
    with zipfile.ZipFile(archive) as z:
        for record in TRAIN:
            i, split, name, cond, size, md5, digest, n = record
            member = f"{split}/{name}"
            matches = [x for x in z.infolist() if x.filename == member]
            if len(matches) != 1 or matches[0].file_size != size:
                raise ValueError("exact training member required")
            raw = z.read(matches[0])
            old.verify_bytes(raw, record)
            stats.append(old.summarize(old.parse_csv(raw, n)))
            records.append(
                {"id": i, "condition": cond, "bytes": size, "sha256": digest, "md5": md5, "rows": n}
            )
    cond = np.array([r[3] for r in TRAIN], float)
    mean, std = cond.mean(0), cond.std(0)
    scaled = (cond - mean) / std
    design = old.polynomial(scaled)
    models, resultant, span, _ = old.fit_models(stats, np.ones(len(TRAIN), bool), design)
    return {
        "schema": "oeal.bauer.recreated-train-only/1",
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "dependency_sha256": PINS,
        "train_zip": TRAIN_ZIP,
        "numpy": np.__version__,
        "training_records": records,
        "training_count": len(TRAIN),
        "validation_records_read": 0,
        "scaled_mean": mean.tolist(),
        "scaled_std": std.tolist(),
        "models": {k: v.tolist() for k, v in models.items()},
        "design_condition": float(np.linalg.cond(design)),
        "phase_min_resultant": resultant,
        "phase_aligned_span_rad": span,
        "scope": "Original 12 source training files only, original unchanged fit_models. "
        "Recreated coefficients, not historical frozen coefficient hash. No old validation read.",
    }


def report(frozen, frozen_sha, metadata, trial, archive):
    dependencies()
    frozen = Path(frozen).absolute()
    if frozen.resolve() != frozen or not frozen.is_file() or frozen.stat().st_size > 100000:
        raise ValueError("canonical frozen training receipt required")
    raw = frozen.read_bytes()
    if frozen_sha != FROZEN_SHA or sha(raw) != frozen_sha:
        raise ValueError("frozen training digest differs")
    f = json.loads(raw)
    expected = [
        {
            "id": r[0],
            "condition": list(r[3]),
            "bytes": r[4],
            "sha256": r[6],
            "md5": r[5],
            "rows": r[7],
        }
        for r in TRAIN
    ]
    if (
        f["schema"] != "oeal.bauer.recreated-train-only/1"
        or f["training_records"] != expected
        or f["validation_records_read"] != 0
        or f["training_count"] != 12
        or f["runner_sha256"] != TRAIN_RUNNER
        or f["dependency_sha256"] != PINS
        or f["train_zip"] != list(TRAIN_ZIP)
        or f["numpy"] != np.__version__
    ):
        raise ValueError("training receipt identity differs")
    j = json.loads(pin(metadata, METADATA))["data"]["latestVersion"]
    entries = j["files"]
    split = {
        s: sum(v.get("directoryLabel") == s for v in entries)
        for s in ("identification", "validation")
    }
    matches = [v for v in entries if v["dataFile"]["id"] == RECORD[0]]
    if (j["versionNumber"], j["versionMinorNumber"], len(entries), split) != (
        1,
        1,
        245,
        {"identification": 224, "validation": 19},
    ) or len(matches) != 1:
        raise ValueError("official release inventory differs")
    row = matches[0]
    rd = row["dataFile"]
    if (
        row["directoryLabel"],
        rd["originalFileName"],
        rd["originalFileSize"],
        rd["checksum"]["value"],
    ) != (RECORD[1], RECORD[2], RECORD[4], RECORD[5]):
        raise ValueError("official validation identity differs")
    if RECORD[0] in {r[0] for r in old.MANIFEST}:
        raise ValueError("duplicate old validation")
    raw = pin(trial, (RECORD[4], RECORD[6]))
    old.verify_bytes(raw, RECORD)
    data = old.parse_csv(raw, RECORD[-1])
    theta, y = data.T
    cond = np.array([r[3] for r in TRAIN], float)
    mean, std = np.array(f["scaled_mean"]), np.array(f["scaled_std"])
    if not np.array_equal(mean, cond.mean(0)) or not np.array_equal(std, cond.std(0)):
        raise ValueError("frozen scaling differs")
    scaled = (cond - mean) / std
    z = (np.array(RECORD[3]) - mean) / std
    if not old.in_hull(z, scaled, old.hull_tetrahedra(scaled)):
        raise ValueError("new trial outside selected hull")
    design = old.polynomial(z[None, :])[0]
    results = {}
    for key, b in f["models"].items():
        out = design @ np.array(b)
        if key.startswith("direct"):
            pred = old.basis(theta) @ out
        else:
            pred = (
                np.sin(theta[:, None] * old.FREQ + out[old.HARMONICS : 2 * old.HARMONICS])
                @ out[: old.HARMONICS]
                + out[-1]
            )
        zero = (pred - out[-1]) - (y - y.mean())
        results[key] = {
            "full_rmse_rad": old.rmse(pred - y),
            "offset_excluded_rmse_rad": old.rmse(zero),
            "offset_diagnostic_error_rad": float(out[-1] - y.mean()),
        }
    beta = np.array(f["models"]["source_like_fft_ap"])
    model = old.PeriodicModel(beta, scaled, mean, std)
    out = design @ beta
    # Certified simple sufficient derivative bound for this one fixed predicted point, not global.
    derivative_lower = (1 - float(np.sum(abs(out[: old.HARMONICS] * old.FREQ)))) / old.RATIO
    wrong = []
    # The gate acts at fixed condition before the angle argument has any effect.
    # Record a single rejected operating point, not 65 supposedly independent failures.
    try:
        model.evaluate(*RECORD[3], float(theta[0] * old.RATIO))
    except ValueError as exc:
        rejection = str(exc)
    else:
        raise ValueError("frozen negative-amplitude rejection not reproduced")
    if rejection != "Unphysical negative amplitude from partial fit":
        raise ValueError("unexpected operating point guard")
    normalized = dict(zip("xyz", map(float, z), strict=True))
    compiled = [m.step(normalized)["outputs"] for m in model.components]
    diagnostic_parity = float(
        np.max(
            np.abs(
                np.r_[
                    [v["amp"] for v in compiled],
                    [v["phase"] for v in compiled],
                    model.offset.step(normalized)["outputs"]["offset"],
                ]
                - out
            )
        )
    )
    if diagnostic_parity > 1e-11:
        raise ValueError("component arithmetic parity differs")
    # Independent closest train condition in original standardized coordinates:
    # read only one exact source training file, no model fit or old validation.
    pin(archive, TRAIN_ZIP)
    distances = np.linalg.norm(scaled - z, axis=1)
    nearest = int(np.argmin(distances))
    train_record = TRAIN[nearest]
    with zipfile.ZipFile(archive) as zz:
        raw_near = zz.read(f"{train_record[1]}/{train_record[2]}")
    old.verify_bytes(raw_near, train_record)
    near_stats = old.summarize(old.parse_csv(raw_near, train_record[-1]))
    near_pred = old.polynomial(scaled[nearest : nearest + 1])[0] @ beta
    offending = []
    for i, amp in enumerate(out[: old.HARMONICS]):
        if amp < 0:
            measured = float(near_stats["amp_fft"][i])
            offending.append(
                {
                    "harmonic": int(old.FREQ[i]),
                    "predicted_amplitude_rad": float(amp),
                    "nearest_training_fft_amplitude_rad": measured,
                    "nearest_training_model_amplitude_rad": float(near_pred[i]),
                    "difference_to_nearest_training_fft_rad": float(amp - measured),
                }
            )
    if not offending:
        raise ValueError("expected negative amplitude missing")
    for point in ((500.0, -0.0873, 30.3, 0.0), (500.0, 0.0873, 90.0, 0.0)):
        try:
            model.evaluate(*point)
        except ValueError:
            wrong.append("rejected")
        else:
            raise ValueError("unsupported branch admitted")
    source_only = old.summarize(data)
    wrong_angle = (
        np.sin(theta[:, None] * old.FREQ / old.RATIO + out[old.HARMONICS : 2 * old.HARMONICS])
        @ out[: old.HARMONICS]
    )
    return {
        "schema": "oeal.bauer.held365922/1",
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "dependency_sha256": PINS,
        "frozen_train_sha256": frozen_sha,
        "training_count": 12,
        "validation_count": 1,
        "old_validation_replayed": False,
        "metadata": METADATA,
        "official_split": split,
        "record": RECORD,
        "inside_selected_hull": True,
        "models": results,
        "measured_centered_rms_rad": old.rmse(y - y.mean()),
        "measured_offset_rad": float(y.mean()),
        "source_single_trial_diagnostic": {
            k: v for k, v in source_only.items() if isinstance(v, (int, float))
        },
        "wrong_double_ratio_offset_excluded_rmse_rad": old.rmse(wrong_angle - (y - y.mean())),
        "native_guarded_points": 0,
        "native_attempted_conditions": 1,
        "native_rejected_conditions": 1,
        "native_rejection": rejection,
        "diagnostic_component_max_parity": diagnostic_parity,
        "negative_harmonics": offending,
        "nearest_training_id": train_record[0],
        "nearest_training_condition": train_record[3],
        "nearest_standardized_distance": float(distances[nearest]),
        "train_runner_sha256": TRAIN_RUNNER,
        "fixed_point_derivative_sufficient_lower_bound": derivative_lower,
        "negative_guard": wrong,
        "offset_applied": False,
        "scope": "One additional original processed validation trial; "
        "primary native guard rejection. "
        "All prediction errors and component arithmetic are offline diagnostics, "
        "not qualified native output. "
        "No coefficient tuning or old "
        "validation replay. Existing static polynomial compiler, host trigonometry, no dynamic "
        "joint plant, new hardware or complete 224/19 source acceptance. Single-trial own Fourier "
        "fit is descriptive only, not a prediction baseline.",
    }


def publish(out, value):
    with output_directory(out) as (p, fd):
        try:
            os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("output exists")
        raw = old.json_bytes(value)
        tmp = ".bauer-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    t = sub.add_parser("train")
    t.add_argument("--archive", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    v = sub.add_parser("validate")
    v.add_argument("--frozen", type=Path, required=True)
    v.add_argument("--frozen-sha", required=True)
    v.add_argument("--metadata", type=Path, required=True)
    v.add_argument("--trial", type=Path, required=True)
    v.add_argument("--archive", type=Path, required=True)
    v.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.mode == "train":
        publish(a.out, train_only(a.archive))
    else:
        publish(a.out, report(a.frozen, a.frozen_sha, a.metadata, a.trial, a.archive))


if __name__ == "__main__":
    main()
