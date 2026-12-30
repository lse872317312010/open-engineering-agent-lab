"""Private Kurniawan BLDC diagnostic on four exact author CSV files.

Separate data rights are unverified. Operator must authorize local private use.
No raw or per-row export, author code execution, network, closed-loop or hardware
acceptance. Use a trusted interpreter, checkout and private output parent.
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

BASE = "6fa721e0b65d97e465d37c390f553f6ec1617ab6"
AUTHOR_REF = "e5da3e5536a11dbe173d8ce2db644902c3ccb8c1"
REPO = Path(__file__).resolve().parents[1]
PINS = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
CAL = "data/raw/loadcell_calibration_raw.csv"
DYN = "data/raw/dynamic_load_step_raw.csv"
DUP = "data/processed/dynamic_response_processed.csv"
CURVE = "data/processed/model_vs_experiment.csv"
SOURCES = {
    CAL: (
        148,
        "43b8e4e0dda0a7e5fb2fecda116ddbd69ceed76f1ded3e04c61dfae0a043e99e",
        "e1d4fe7c70b51cc1a2531b68422c5ba3ec073d53",
    ),
    DYN: (
        2909,
        "33141f605a5f927200702cf1eaecfd14c10a60212b10a29f89f39b560e286b5d",
        "f8fb97dc6b3cdece87065a7817ee48375d037ce1",
    ),
    DUP: (
        2909,
        "33141f605a5f927200702cf1eaecfd14c10a60212b10a29f89f39b560e286b5d",
        "f8fb97dc6b3cdece87065a7817ee48375d037ce1",
    ),
    CURVE: (
        3238,
        "16f10ead45ab7629ef314cc65f24c46eea17db349a0fa714a0a5748cf589300d",
        "62442dd50d2c9fbc52848cf0d418058d8959f5a6",
    ),
}
CAL_COLS = ("mass_kg", "lever_arm_m", "angle_deg", "adc_counts", "applied_torque_Nm")
DYN_COLS = ("time_s", "current_A", "speed_rpm", "torque_Nm", "load_state")
CURVE_COLS = ("time_s", "model_speed_rpm", "experimental_speed_rpm", "error_rpm")
NOTE = (
    "Kurniawan, Faridah, Sunarno; HardwareX 26 e00799 DOI 10.1016/j.ohx.2026.e00799. "
    "Publisher PDF pages 5,6,17 rendered; original binary not acquired.\n"
    "Eq5 mechanical form: inertia times speed derivative equals electromagnetic torque "
    "minus load torque minus viscous damping torque. Eq6 uses Kt multiplied by bus current. "
    "Section 7.3.2 Kt=.32 Nm/A. Table5 J=.002 kg m2, B=.001 Nm s/rad, P=8 versus Table2 "
    "14 pole pairs. Reported speed axis and mechanical shaft coordinates not confirmed.\n"
    "Eq7 load torque equals vertical force multiplied by 0.1 m lever and cos(40 deg); "
    "Eq8 motor torque equals load torque divided by 1.57 chain ratio.\n"
)
J, B, KT, DT, RATIO = 0.002, 0.001, 0.32, 0.1, 1.57


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def verify_native():
    for mod, digest in PINS.items():
        p = REPO / "src/oeal" / (mod.__name__.split(".")[-1] + ".py")
        if Path(mod.__file__).resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError(f"Native source identity mismatch: {mod.__name__}")


def read_sources(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Missing or linked author CSV root")
    files = {}
    for name, identity in SOURCES.items():
        p = root / name
        if not p.is_file() or any(q.is_symlink() for q in (p, p.parent, p.parent.parent)):
            raise ValueError(f"Missing or linked author CSV: {name}")
        raw = p.read_bytes()
        if (len(raw), sha(raw), blob(raw)) != identity:
            raise ValueError(f"Author CSV identity mismatch: {name}")
        files[name] = raw
    return files


def parse(raw, header, n, *, label=False, cadence=False):
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
    if not rows or tuple(rows[0]) != header:
        raise ValueError("Author CSV header mismatch")
    if len(rows) != n + 1 or any(len(r) != len(header) for r in rows[1:]):
        raise ValueError("Author CSV dimensions mismatch")
    try:
        data = np.array([r[:-1] if label else r for r in rows[1:]], dtype=float)
    except ValueError as error:
        raise ValueError("Non-numeric author CSV field") from error
    if not np.isfinite(data).all():
        raise ValueError("Nonfinite author CSV field")
    labels = tuple(r[-1] for r in rows[1:]) if label else ()
    if label and not (set(labels) == {"baseline", "load"}):
        raise ValueError("Author load labels mismatch")
    if cadence and not np.allclose(data[:, 0], np.arange(n) * DT, rtol=0, atol=1e-9):
        raise ValueError("Author CSV cadence mismatch")
    return data, labels


def compile_expr(name, inputs, params, expr, startstr, endstr=None):
    digest = sha(NOTE.encode())
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": (
                "Kurniawan et al. 2026 DOI10.1016/j.ohx.2026.e00799; "
                "derived scoped transcription of publisher PDF pages 5,6,17; "
                "PDF binary unverified; author data exact GitHub commit " + AUTHOR_REF
            ),
            "source_kind": "transcription",
            "source_sha256": digest,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": NOTE, "sha256": digest}],
        }
    )
    start = NOTE.index(startstr)
    end = NOTE.index(endstr, start) if endstr else len(NOTE)
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": name,
        "source_sha256": digest,
        "period_s": DT,
        "assumptions": [
            "Inputs and outputs are scalar magnitudes normalized by named SI unit; adapter "
            "restores the nominated physical unit. No plant or torque controller admission."
        ],
        "inputs": dict.fromkeys(inputs, "1"),
        "parameters": {k: {"unit": "1", "value": float(v)} for k, v in params.items()},
        "states": {},
        "equations": [
            {
                "name": "out",
                "unit": "1",
                "expr": expr,
                "anchor": {
                    "page": 1,
                    "start": start,
                    "end": end,
                    "sha256": sha(NOTE[start:end].encode()),
                },
            }
        ],
        "outputs": {"out": "out"},
        "updates": {},
    }
    return compile_model(spec, source), spec


def metric(x):
    x = np.asarray(x)
    return {
        "rmse": float(np.sqrt(np.mean(x**2))),
        "mae": float(np.mean(abs(x))),
        "max_abs": float(np.max(abs(x))),
    }


def replay(files):
    if files[DYN] != files[DUP]:
        raise ValueError("Raw/processed duplicate identity mismatch")
    dr, labels = parse(files[DYN], DYN_COLS, 101, label=True, cadence=True)
    curve, _ = parse(files[CURVE], CURVE_COLS, 121, cadence=True)
    ca, _ = parse(files[CAL], CAL_COLS, 4)
    a = math.exp(-B * DT / J)
    gain = -math.expm1(-B * DT / J) / B
    model, mspec = compile_expr(
        "kurniawan-2026-eq5-6-conditional-zoh",
        ["speed_rad_s", "bus_current_a", "load_nm"],
        {"a": a, "gain": gain, "kt": KT},
        "a*speed_rad_s+gain*(kt*bus_current_a-load_nm)",
        "Eq5",
        "Eq7",
    )
    calibration, cspec = compile_expr(
        "kurniawan-2026-eq7-8-calibration",
        ["mass_kg", "lever_m", "cos_angle"],
        {"g": 9.80665},
        "mass_kg*g*lever_m*cos_angle",
        "Eq7",
    )

    err = curve[:, 2] - curve[:, 1]
    e = metric(err)
    stored = metric(curve[:, 3])
    residual = float(np.max(abs(err - curve[:, 3])))
    x = curve[:, 1]
    design = np.c_[x[:-1], np.ones(len(x) - 1)]
    aa, cc = np.linalg.lstsq(design, x[1:], rcond=None)[0]
    if not 0 < aa < 1:
        raise RuntimeError("Fitted table exponential is not stable")
    fit = aa * x[:-1] + cc

    cal_delta = []
    cal_residual = []
    for mass, lever, angle, _, torque in ca:
        cos = math.cos(math.radians(angle))
        ref = mass * 9.80665 * lever * cos
        native = calibration.step(
            {
                "mass_kg": float(mass),
                "lever_m": float(lever),
                "cos_angle": cos,
            }
        )["outputs"]["out"]
        cal_delta.append(native - ref)
        cal_residual.append(native - torque)
    train, hold = ca[1:3], ca[3:]
    factor = float(train[:, 3] @ train[:, 4] / (train[:, 3] @ train[:, 3]))
    hold_error = hold[:, 3] * factor - hold[:, 4]
    angles = [
        (math.cos(math.radians(40 + d)) / math.cos(math.radians(40)) - 1) * 100 for d in (-1, 1)
    ]

    branches, worst = {}, 0.0
    for speed_scale in (1.0, RATIO):
        for torque_scale in (1.0, 1.0 / RATIO):
            w = dr[:, 2] * 2 * math.pi / 60 * speed_scale
            torque, current = dr[:, 3] * torque_scale, dr[:, 1]
            pred, roll, delta = [], [w[0]], []
            for wi, ii, ti in zip(w[:-1], current[:-1], torque[:-1], strict=True):
                ref = a * wi + gain * (KT * ii - ti)
                native = model.step(
                    {
                        "speed_rad_s": float(wi),
                        "bus_current_a": float(ii),
                        "load_nm": float(ti),
                    }
                )["outputs"]["out"]
                delta.append(abs(native - ref))
                pred.append(native)
                roll.append(
                    model.step(
                        {
                            "speed_rad_s": float(roll[-1]),
                            "bus_current_a": float(ii),
                            "load_nm": float(ti),
                        }
                    )["outputs"]["out"]
                )
            f = 60 / (2 * math.pi * speed_scale)
            one = metric((np.array(pred) - w[1:]) * f)
            rollout = metric((np.array(roll) - w) * f)
            branches[f"speed_scale={speed_scale:g},torque_scale={torque_scale:.17g}"] = {
                "one_step_rpm": one,
                "rollout_rpm": rollout,
                "native_ref_max_rad_s": max(delta),
                "steps": len(pred),
                "measurement_agreement": False,
            }
            worst = max(worst, max(delta))
    # Preserve original negative findings independently of implementation parity.
    if (
        worst > 1e-10
        or max(abs(np.asarray(cal_delta))) > 1e-12
        or not 7.36 < e["rmse"] < 7.38
        or not 10.35 < e["max_abs"] < 10.37
        or residual > 0.011
        or not 0.899 < -0.1 / math.log(aa) < 0.901
        or max(abs(hold_error)) > 4e-6
        or any(
            not 170 < v["one_step_rpm"]["rmse"] < 345 or not 2600 < v["rollout_rpm"]["rmse"] < 5200
            for v in branches.values()
        )
    ):
        raise RuntimeError("Scoped diagnostic numeric regression")
    return {
        "schema": "oeal.kurniawan.private-bldc-diagnostic/1",
        "paper_doi": "10.1016/j.ohx.2026.e00799",
        "related_author_archive_doi": "10.5281/zenodo.20035899",
        "author_commit": AUTHOR_REF,
        "reference_oeal_commit": BASE,
        "source_hashes": {
            k: {"bytes": n, "sha256": h, "git_blob_sha1": b} for k, (n, h, b) in SOURCES.items()
        },
        "native_source_hashes": {m.__name__: h for m, h in PINS.items()},
        "data_rights_verified": False,
        "pdf_binary_verified": False,
        "paper_pole_metadata_discrepancy": "Table5 P=8; Table2 14 pole pairs",
        "calibration": {
            "rows": len(ca),
            "native_ref_max_Nm": max(abs(np.asarray(cal_delta))),
            "eq7_author_label_error_Nm": metric(cal_residual),
            "eq8_motor_error_is_derived_not_measured": True,
            "fit_first_two_nonzero_Nm_per_count": factor,
            "single_held_row_error_Nm": metric(hold_error),
            "angle_pm1_relative_torque_percent": angles,
            "paper_alignment_claim_percent": 0.015,
        },
        "curve_audit": {
            "rows": len(curve),
            "computed_error_rpm": e,
            "provided_error_rpm": stored,
            "error_column_residual_max_rpm": residual,
            "paper_claim_rpm": 14.8,
            "model_exp_fit_a": float(aa),
            "model_exp_fit_tau_s": -0.1 / math.log(aa),
            "model_exp_fit_residual_rpm": metric(fit - x[1:]),
            "paper_claim_matches_exact_table": False,
        },
        "dynamic": {
            "rows": len(dr),
            "label_counts": {k: labels.count(k) for k in sorted(set(labels))},
            "raw_processed_byte_identical": True,
            "independent_processed_validation": False,
            "branches": branches,
            "compiler_parity_max_rad_s": worst,
            "one_steps": 400,
            "rollout_steps": 400,
            "all_four_measurement_branches_failed": True,
            "current_torque_proxy_verified": False,
        },
        "compiled_specs": [mspec, cspec],
        "compiler_descriptions": [model.description, calibration.description],
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "scientific_acceptance": False,
        "author_code_executed": False,
        "scope": (
            "Private aggregate diagnostic on exact author tabulated data, not full "
            "paper reproduction. No independent raw ADC, phase current, ESC or shaft-axis truth."
        ),
    }


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(source_root, out, *, authorized_private_use=False, verify_only=False):
    if authorized_private_use is not True:
        raise ValueError("Confirm authorized private use of these exact CSVs")
    target = Path(out)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory must be fresh")
    verify_native()
    report = replay(read_sources(source_root))
    report["operator_confirmed_authorized_private_use"] = True
    result = json_bytes(report)
    receipt = json_bytes(
        {
            "schema": "oeal.kurniawan.private-receipt/1",
            "author_commit": AUTHOR_REF,
            "reference_oeal_commit": BASE,
            "artifacts": {"result.json": {"bytes": len(result), "sha256": sha(result)}},
            "scope": "Private aggregate diagnostic; no raw or per-row files.",
        }
    )
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if target.is_symlink() or not target.is_dir():
            raise ValueError("Missing or linked output directory")
        if set(p.name for p in target.iterdir()) != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, expected in files.items():
            p = target / name
            if p.is_symlink() or not p.is_file() or p.read_bytes() != expected:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp) / "result"
            stage.mkdir(mode=0o700)
            for name, payload in files.items():
                p = stage / name
                p.write_bytes(payload)
                p.chmod(0o600)
                if p.read_bytes() != payload:
                    raise RuntimeError(f"Staged bytes differ: {name}")
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory must remain fresh")
            stage.rename(target)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--confirm-authorized-private-use", action="store_true", required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(
            args.source_root,
            args.out,
            authorized_private_use=args.confirm_authorized_private_use,
            verify_only=args.verify_only,
        )
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
