"""Replay exact Tulupov v2 author data; static torque only, no controller admission.

Use a trusted checkout/interpreter and private input/output directories. Source
hashes establish file identity, not independent hardware or hostile-host attestation.
The author Python file is read as text for provenance, NEVER imported/executed.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, paper_source
from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

BASE = "0d39f657a69a3bf1e8d756443e76484cdebed855"
REPO = Path(__file__).resolve().parents[1]
PINS = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
# Byte lengths, SHA-256 and exact Git blob SHA-1 at author's tag v2.0.0.
SOURCES = {
    "LICENSE": (
        644,
        "b9bfae6a87de0921ebe7b73427fcc2203e53d49046c1f72f70bbef8efdebb13a",
        "15cfb5abcb4fd82d25ed11134edfa96f40ef11cd",
    ),
    "README.md": (
        5508,
        "af70017a860e1238fe17e356900284d69e0adfc9b47cf7c7529ad06a83d738e6",
        "38fc94132b15fbb9c4db7dfffbb2a622492b79e1",
    ),
    "data/calibration_100rpm.csv": (
        23056,
        "7331d37b8967425d0d84f3849c865231ad7e28cc311deb22eab37e75c23bad52",
        "c0369660743a8af402596f069f860c65fc735e36",
    ),
    "data/cross_speed_300rpm.csv": (
        24921,
        "455198a4c1ddeec6447d228611ae36a443cc67922a64f6c53dc957acd205b372",
        "6a0b077de9b6dc2e5f679d9e1db84aa5c767f210",
    ),
    "data/random_operating_points.csv": (
        2347,
        "5b3355805a9b24b9cb41b02685d573c4702ccd728dd26f4e4225fc6b7d6e8c07",
        "1d2d50e79e9eb91316c2a52ddc445c226045f2f6",
    ),
    "data/mtpa_validation.csv": (
        3401,
        "e2123b60b4d21f9fd07e06b47c1a5a17ba59b6289a7187838b38404d3895ef49",
        "db4877e1e42769412b5083d68bd8c24aca7871f3",
    ),
    "src/cotm.py": (
        6567,
        "c68d77ba5bbb11a9ea6ba79a3d3054d5a503a505c85b973639be965d525542e3",
        "865468c1cc1cf32575cab94651b3f663880a4d29",
    ),
}
PATHS = tuple(p for p in SOURCES if p.endswith(".csv"))
# CCW audited calibration hull. Verify that every calibration point lies within,
# and every hull vertex is present in the calibration data, on EVERY replay.
HULL = ((-300, 500), (-300, 186), (-229, 14), (0, 14), (0, 500))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_sources(root):
    for module, digest in PINS.items():
        path = REPO / "src/oeal" / (module.__name__.split(".")[-1] + ".py")
        if Path(module.__file__).resolve() != path.resolve() or sha(path.read_bytes()) != digest:
            raise ValueError(f"OEAL native source pin mismatch: {module.__name__}")
    root = Path(root)
    files = {}
    for name, identity in SOURCES.items():
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or linked author source: {name}")
        data = path.read_bytes()
        if (len(data), sha(data), blob_sha(data)) != identity:
            raise ValueError(f"Author source identity mismatch: {name}")
        files[name] = data
    return files


def load_csv(data):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    values = np.array(
        [[float(row[k]) for k in ("Id_A", "Iq_A", "M_true_Nm", "n_rpm")] for row in rows]
    )
    if not np.isfinite(values).all() or np.any(values[:, 1] <= 0):
        raise ValueError("Invalid author motoring data")
    return values, rows


def fit(x):
    """Independent centered OLS per q slice, then scaled QR; fit no holdout data."""
    groups = []
    for iq in sorted(set(x[:, 1])):
        z = x[x[:, 1] == iq]
        d, t = z[:, 0], z[:, 2] / 6
        dn, tn = d - d.mean(), t - t.mean()
        slope = dn @ tn / (dn @ dn)
        groups.append((iq, slope, t.mean() - slope * d.mean()))
    g = np.array(groups)
    q = g[:, 0] / 500

    def qr(m, t):
        a, r = np.linalg.qr(m, mode="reduced")
        return np.linalg.solve(r, a.T @ t)

    k = qr(np.stack([q**4, q**2, q], axis=1), g[:, 1]) / [500**4, 500**2, 500]
    b = qr(np.stack([q**2, q], axis=1), g[:, 2]) / [500**2, 500]
    return np.r_[k, b], len(g)


def offline_prediction(x, coef):
    """Diagnostic only: does not validate extrapolation."""
    d, q = x[:, 0], x[:, 1]
    a, b, c, e, f = coef
    return 6 * ((a * q**4 + b * q**2 + c * q) * d + e * q**2 + f * q)


def in_domain(d, q):
    if not (math.isfinite(d) and math.isfinite(q) and q > 0):
        return False
    if not (-300 <= d <= 0 and 14 <= q <= 500):
        return False
    for (x, y), (nx, ny) in zip(HULL, HULL[1:] + HULL[:1], strict=True):
        dx, dy = nx - x, ny - y
        if (dx * (q - y) - dy * (d - x)) / math.hypot(dx, dy) < -1e-8:
            return False
    return True


def guarded_torque(compiled, d, q):
    """Only public physical torque adapter; normalized output multiplied by 1 Nm."""
    if not in_domain(d, q):
        raise ValueError("Outside fitted positive-Iq calibration hull")
    return float(
        compiled.step({"id_a": float(d), "iq_a": float(q)})["outputs"]["torque_over_one_nm"]
    )


def build_model(coef, data):
    text = data.decode("utf-8")
    digest = sha(data)
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": (
                "Tulupov et al., CC BY 4.0 dataset reproducibility package v2.0.0; "
                "exact author src/cotm.py blob "
                + SOURCES["src/cotm.py"][2]
                + "; related preprint DOI 10.5281/zenodo.22767461 PDF bytes unavailable. "
                "Exact author code used as transcription, not original paper text."
            ),
            "source_kind": "transcription",
            "source_sha256": digest,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": text, "sha256": digest}],
        }
    )
    start = text.index("    b_term =")
    end = text.index("\n\n\ndef _fit_no_constant_polynomial")
    anchor = {"page": 1, "start": start, "end": end, "sha256": sha(text[start:end].encode())}
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": "tulupov-2026-cotm-steady-state-v2",
        "source_sha256": digest,
        "period_s": 1.0,
        "assumptions": [
            "Stateless algebra; period 1 s is compiler convention, not sample time.",
            "Numeric torque port represents shaft Nm divided by 1 Nm; adapter restores Nm.",
            "Coefficient fit uses only 372 processed author calibration rows; factor 6.",
            "No phase RMS interpretation, no dynamic speed/temperature envelope.",
            "Guard rejects nonfinite, nonpositive Iq, and points outside calibration hull.",
        ],
        "inputs": {"id_a": "A", "iq_a": "A"},
        "parameters": {
            k: {"unit": u, "value": float(v)}
            for k, u, v in zip(
                ["a_k", "b_k", "c_k", "a_b", "b_b"],
                ["1/A**5", "1/A**3", "1/A**2", "1/A**2", "1/A"],
                coef,
                strict=True,
            )
        },
        "states": {},
        "equations": [
            {
                "name": "torque_over_one_nm",
                "unit": "1",
                "expr": "6*((a_k*iq_a**4+b_k*iq_a**2+c_k*iq_a)*id_a+a_b*iq_a**2+b_b*iq_a)",
                "anchor": anchor,
            }
        ],
        "outputs": {"torque_over_one_nm": "torque_over_one_nm"},
        "updates": {},
    }
    return compile_model(spec, source), spec


def metrics(y, p):
    if not len(y):
        return None
    err = p - y
    return {
        "n": len(y),
        "rmse_Nm": float(np.sqrt(np.mean(err**2))),
        "max_abs_Nm": float(np.max(np.abs(err))),
    }


def replay(files):
    cal, _ = load_csv(files[PATHS[0]])
    coef, slices = fit(cal)
    if len(cal) != 372 or slices != 18:
        raise ValueError("Unexpected calibration grid")
    if not all(in_domain(d, q) for d, q in cal[:, :2]):
        raise ValueError("Calibration point not in audited hull")
    if not set(HULL).issubset(set(map(tuple, cal[:, :2]))):
        raise ValueError("Audited hull vertices missing")
    compiled, spec = build_model(coef, files["src/cotm.py"])
    records, trace = {}, []
    max_diff = 0.0
    rejected = 0
    torque_residual, speed_residual = [], []
    for path in PATHS:
        x, rows = load_csv(files[path])
        if "M_output_shaft_Nm" in rows[0]:
            torque_residual.extend(
                abs(float(r["M_output_shaft_Nm"]) / 9.765 - float(r["M_true_Nm"])) for r in rows
            )
            speed_residual.extend(
                abs(float(r["output_speed_rpm"]) * 9.765 - float(r["n_rpm"])) for r in rows
            )
        pred = offline_prediction(x, coef)
        y = x[:, 2]
        inside = np.array([in_domain(d, q) for d, q in x[:, :2]])
        result = {
            "all_offline": metrics(y, pred),
            "inside": int(sum(inside)),
            "outside": int(sum(~inside)),
            "inside_metrics": metrics(y[inside], pred[inside]),
            "outside_offline_metrics": metrics(y[~inside], pred[~inside]),
            "ranges": {
                key: [float(min(x[:, idx])), float(max(x[:, idx]))]
                for key, idx in (("id_A", 0), ("iq_A", 1), ("speed_rpm", 3))
            },
        }
        if "M_firmware_Nm" in rows[0]:
            result["author_firmware"] = metrics(
                y, np.array([float(r["M_firmware_Nm"]) for r in rows])
            )
        if "M_model_Nm" in rows[0]:
            result["stored_model_max_discrepancy_Nm"] = float(
                np.max(np.abs(pred - np.array([float(r["M_model_Nm"]) for r in rows])))
            )
        for i, (d, q, torque, speed) in enumerate(x):
            try:
                actual = guarded_torque(compiled, d, q)
            except ValueError:
                if inside[i]:
                    raise RuntimeError("In-domain replay unexpectedly rejected") from None
                actual = None
                rejected += 1
            else:
                if not inside[i]:
                    raise RuntimeError("Out-of-domain point leaked through guard")
                max_diff = max(max_diff, abs(actual - pred[i]))
            trace.append([path, i + 1, d, q, torque, speed, bool(inside[i]), actual, pred[i]])
        records[path] = result
    negative = [
        (-100, -300),
        (-100, 0),
        (1, 300),
        (-300, 14),
        (-301, 400),
        (0, 501),
        (math.nan, 300),
        (0, math.inf),
    ]
    for d, q in negative:
        try:
            guarded_torque(compiled, d, q)
        except ValueError:
            continue
        raise RuntimeError("Negative guard probe unexpectedly accepted")
    cross, _ = load_csv(files[PATHS[1]])
    reciprocal, _ = fit(cross)
    if (
        len(trace) != 797
        or rejected != 22
        or max_diff > 1e-10
        or records[PATHS[1]]["all_offline"]["rmse_Nm"] >= 1.15
    ):
        raise RuntimeError("Scoped replay numerical regression")
    if len(torque_residual) != 768 or max(torque_residual) > 1e-8 or max(speed_residual) > 1e-8:
        raise RuntimeError("Author shaft-to-motor conversion regression")
    return {
        "reference_oeal_commit": BASE,
        "preprint_doi": "10.5281/zenodo.22767461",
        "reproducibility_doi": "10.5281/zenodo.21826940",
        "author_release": "https://github.com/oncominglane/"
        "control_oriented_torque_model_for_IPMSM_drives/tree/v2.0.0",
        "dataset_license": "CC BY 4.0; author code reuse as text only; no redistribution",
        "pdf_binary_verified": False,
        "author_equation_numbers_verified": False,
        "author_processed_torque_data": True,
        "scientific_acceptance": False,
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "source_transcription_compiled": True,
        "gear_ratio_check": {
            "ratio": 9.765,
            "rows": len(torque_residual),
            "max_torque_residual_Nm": max(torque_residual),
            "max_speed_residual_rpm": max(speed_residual),
        },
        "source_files": {
            name: dict(bytes=n, sha256=digest, git_blob_sha1=blob)
            for name, (n, digest, blob) in SOURCES.items()
        },
        "calibration_slices": slices,
        "coefficients": coef.tolist(),
        "hull_id_iq_A": HULL,
        "hull_edge_tolerance_A": 1e-8,
        "records": records,
        "record_count": len(trace),
        "guard_rejected_author_points": rejected,
        "guard_negative_probes": len(negative),
        "compiled_scalar_max_diff_Nm": max_diff,
        "reciprocal_fit_diagnostic": metrics(cal[:, 2], offline_prediction(cal, reciprocal)),
        "negative_iq_offline_unvalidated_Nm": offline_prediction(
            np.array([[-100, 300], [-100, -300]]), coef
        ).tolist(),
        "description": compiled.description,
        "spec": spec,
    }, trace


def run(root, out, with_trace=False):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError("Output directory already exists")
    result, trace = replay(read_sources(root))
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        (stage / "result.json").write_text(
            json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        if with_trace:
            with (stage / "trace.csv").open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(
                    [
                        "source",
                        "row",
                        "id_A",
                        "iq_A",
                        "author_processed_Nm",
                        "speed_rpm",
                        "in_domain",
                        "guarded_compiled_Nm",
                        "offline_diagnostic_Nm",
                    ]
                )
                writer.writerows(trace)
        if out.exists() or out.is_symlink():
            raise ValueError("Output directory already exists")
        stage.rename(out)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    try:
        run(args.source_root, args.out, args.trace)
    except (ValueError, RuntimeError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
