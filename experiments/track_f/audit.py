"""Offline integrity checks. These do not grant controller or scientific admission."""

import csv
import hashlib
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from experiments import track_f_checkout as checkout
from oeal.ir import document_hash
from oeal.paper_source import ingest_source, read_json, validate_anchors, verify_source
from oeal.refined_thermal import CAPACITIES, LINKS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = checkout.PINS
HEAD, BASE = checkout.identify(ROOT)
THEOREMS = {
    "wrobel": ["wrobelError", "wrobelPolePolynomial", "wrobelFusion", "wrobelConvexBound"],
    "yan": ["yanTorque", "yanStationarity", "yanRoot", "yanCircle", "yanDenominator"],
    "thermal": ["kirchgaessnerScale", "kirchgaessnerDetuning", "thermalMinimum"],
    "sheng": ["shengReciprocal", "shengAffine", "thermalMinimum"],
}


def sha(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("expected an ordinary file")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_checkout():
    """Refuse a different base, shadow OEAL installation or modified native modules."""
    import oeal

    receipt = checkout.review()
    if (receipt["actual_head"], receipt["evidence_base"]) != (HEAD, BASE):
        raise ValueError("checkout changed since import")
    for name, module in tuple(sys.modules.items()):
        if module is oeal or name.startswith("oeal."):
            path = getattr(module, "__file__", None)
            if not path or not Path(path).resolve().is_relative_to(ROOT/"src/oeal"):
                raise ValueError("set PYTHONPATH=src:. to select this checkout")
    return receipt


def bound_inputs(key, path=None):
    """Anchor derived local notes, never label them as a publisher PDF."""
    path = path or HERE / key
    profile = read_json(HERE / "profiles.json")[key]
    source = ingest_source(path / "source.md", citation=profile["doi"], source_kind="transcription")
    verify_source(source, path / "source.md")
    data = read_json(path / "input.json")
    if (sha(path / "source.md") != profile["source_sha256"]
            or source["source_sha256"] != profile["source_sha256"]
            or sha(path / "input.json") != profile["input_sha256"]
            or data["doi"] != profile["doi"]):
        raise ValueError("source or input differs from pinned scope")
    validate_anchors(source, profile["anchors"].values())
    return profile, source, data


def check_axioms(text):
    """Fail closed as in formal/hu-fscd/audit_axioms.py, with fixed expected names."""
    expected = {"TrackF."+t for ts in THEOREMS.values() for t in ts}
    reports = re.findall(
        r"^'([^']+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])$",
        text, re.M,
    )
    if (len(text.strip().splitlines()) != len(reports) or len(reports) != len(expected)
            or {key for key, _ in reports} != expected):
        raise ValueError("missing or repeated theorem report")
    for _, dependencies in reports:
        used = {s.strip() for s in dependencies.split(",") if s.strip()}
        if used - {"propext", "Classical.choice", "Quot.sound"}:
            raise ValueError("disallowed axiom")
    return sorted(expected)


def lean_audit(required=False):
    proof = HERE / "Algebra.lean"
    result = {"proof_sha256": sha(proof), "scope": "Rational statements only, Std, no Mathlib."}
    exe = shutil.which("lean")
    if not exe:
        if required:
            raise ValueError("Lean 4.29.0 required but unavailable")
        return result | {"status": "not_run", "reason": "lean not on PATH"}
    version = subprocess.check_output([exe, "--version"], text=True).strip()
    if not version.startswith("Lean (version 4.29.0,"):
        raise ValueError("use OEAL's Lean 4.29.0")
    log = subprocess.check_output(
        [exe, "-DwarningAsError=true", proof.name], cwd=HERE, text=True,
        stderr=subprocess.STDOUT, timeout=120,
    )
    return result | {"version": version, "status": "checked", "stdout": log,
                     "theorems": check_axioms(log)}


def verify_lean(proof):
    """Read stored output as evidence, without implying that Lean ran on this machine."""
    if proof["proof_sha256"] != sha(HERE / "Algebra.lean"):
        raise ValueError("proof source changed")
    if proof["status"] == "checked":
        if (not proof["version"].startswith("Lean (version 4.29.0,")
                or proof["theorems"] != check_axioms(proof["stdout"])):
            raise ValueError("incomplete Lean evidence")
    elif proof["status"] != "not_run" or "theorems" in proof:
        raise ValueError("ambiguous Lean status")


def numeric_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        values = np.array([[float(x) for x in row] for row in reader])
    if (not header or not all(header) or len(set(header)) != len(header)
            or not values.size or values.ndim != 2 or values.shape[1] != len(header)
            or not np.isfinite(values).all()):
        raise ValueError("malformed numeric evidence")
    return header, values


def _observer(data, series, report):
    if not np.array_equal(series["tick"], np.arange(2000)):
        raise ValueError("observer ticks differ")
    h, case = data["period_s"], data["test1"]
    if not np.array_equal(series["time_s"], h*series["tick"]):
        raise ValueError("observer clock mismatch")
    if not np.array_equal(series["load_pu"], np.where(series["tick"] < 1000, -1.25, .75)):
        raise ValueError("wrong load boundary")
    peak = max(float(max(abs(series[k]-series["oracle_"+k])))
               for k in series if k.startswith(("bank1_", "single_", "bank3_")))
    mae = np.array([np.mean(abs(series["single_"+s+"_pu"])) for s in ("w1", "w2", "ms", "ml")])
    ref = report["source_comparison"]
    flags = (abs(mae-case["table2_single_mae_pu"]) <= case["table2_single_half_ulp_pu"])
    if (not np.allclose(mae, ref["single_mae_pu"], atol=1e-12, rtol=0)
            or flags.tolist() != ref["inside_printed_intervals"] or peak > 1e-10):
        raise ValueError("observer reference or Table 2 discrepancy not preserved")
    load = np.stack([series[p+"_ml_pu"] for p in ("bank1", "single", "bank3")])
    distance = np.maximum.reduce((load.min(0), -load.max(0), np.zeros(load.shape[1])))
    # Allow the best point of each interval separately, independent of the cost law.
    unconstrained = float(np.mean(distance))
    reduction = float(np.mean(abs(load[1])-distance))
    bounds = ref["convex_ml_bounds"]
    if (not 0 <= unconstrained - bounds["lower_two_layer_ml_mae"]["pu"] <= 5e-12
            or not 0 <= bounds["upper_ml_mae_reduction_any_common_tail"]["pu"]-reduction <= 5e-12
            or bounds["step_incompatible"] != (unconstrained > .0485)
            or bounds["joint_comparison_incompatible"] != (reduction < .062)):
        raise ValueError("convex observer bound disagrees with exhaustive sample intervals")
    return {"bank_vs_oracle_max_pu": peak, "table2_single_matches": int(flags.sum()),
            "minimum_load_mae_per_sample_simplex_pu": unconstrained,
            "maximum_load_reduction_per_sample_simplex_pu": reduction}


def _torque(data, s):
    expected = [(i, j, a) for i, m in enumerate(data["motors"], 1)
                for a in m["phase_peak_a"] for j in (1, 2, 3)]
    actual = list(zip(s["motor"], s["scheme"], s["phase_peak_a"], strict=True))
    if expected != actual:
        raise ValueError("missing, reordered or repeated current command")
    # Differentiate the torque along the angular coordinate, independently of Eq. (20).
    derivative, mismatch, outside = 0., 0., 0
    for k, (i, scheme, amp) in enumerate(expected):
        m = data["motors"][i-1]
        angle = math.atan2(s["id_a"][k], s["iq_a"][k])

        def torque(z, law, motor=m, radius=amp):
            q, x = radius * math.cos(z), radius * math.sin(z)
            flux, saliency = motor["e_wb"], motor["ld_h"]-motor["c_h"]
            if law == 3:
                flux += q*motor["d_wb_per_a"]
            if law >= 2:
                saliency -= q*(motor["b_h_per_a"]+q*motor["a_h_per_a2"])
            return 1.5*motor["pole_pairs"]*q*(flux+saliency*x)

        lo, hi = m["approx_common_iq_support_a"]
        inside = int(lo <= s["iq_a"][k] <= hi)
        if inside != s["within_fit_overlap"][k]:
            raise ValueError("fit support flag disagrees with marker data")
        outside += 1-inside
        step = 1e-5
        derivative = max(derivative, abs(torque(angle+step, scheme)-torque(angle-step, scheme))
                         / (2*step))
        mismatch = max(mismatch, abs(torque(angle, 3)-s["torque_nm"][k]))
        if (s["iq_a"][k] < 0 or s["id_a"][k] > 0
                or abs(math.hypot(s["id_a"][k], s["iq_a"][k])-amp) > 1e-10):
            raise ValueError("wrong motoring branch or current amplitude")
    if derivative > 1e-7 or mismatch > 1e-10:
        raise ValueError("torque or angular derivative mismatch")
    return {"abs_angular_derivative_nm_per_rad": derivative, "full_map_error_nm": mismatch,
            "points_outside_overlap": outside}


def _heat(data, s, thermal):
    """Recompute incoming power edge by edge on the retained states of the two cells."""
    config = data["native_component" if thermal else "native_fixture"]
    start, end = ("t_s", "end_s") if thermal else ("time_s", "next_time_s")
    n = 200 if thermal else 6
    t = np.arange(n)*.5
    if not np.array_equal(s[start], t) or not np.array_equal(s[end], t+.5):
        raise ValueError("thermal clock mismatch")
    names = ("winding", "core", "case", "junction", "board", "sink")
    active = [0, 1, 3, 4]
    power = np.broadcast_to(config["powers_w"], (n, 6)).astype(float)
    residual = 0.
    for local in ([False] if thermal else [True, False]):
        temp, target = np.empty((n, 6)), np.empty((n, 4))
        for i in (2, 5):
            temp[:, i] = s[("native_" if thermal else "")+names[i]+"_c"]
        for j, i in enumerate(active):
            name = names[i]
            if thermal:
                old, new = "cell_"+name+"_c", "cell_next_"+name+"_c"
            else:
                old = name+("_c" if local else "_rollout_c")
                new = name+("_eq4_next_c" if local else "_rollout_next_c")
                if not np.array_equal(power[:, i], s[name+"_power_w"]):
                    raise ValueError("held power mismatch")
            temp[:, i], target[:, j] = s[old], s[new]
            if not local and not np.allclose(s[old][1:], s[new][:-1], rtol=0, atol=1e-11):
                raise ValueError("thermal state discontinuity")
        if not np.allclose(temp[0], config["initial_c"], rtol=0, atol=1e-11):
            raise ValueError("wrong initial temperatures")
        net = power.copy()
        for left, right, resistance in LINKS:
            flow = (temp[:, left]-temp[:, right])/resistance
            net[:, left] -= flow
            net[:, right] += flow
        residual = max(residual, float(np.max(abs(
            (target-temp[:, active])*CAPACITIES[active]/.5 - net[:, active]
        ))))
    if residual > 5e-10:
        raise ValueError("per-node energy mismatch")
    return {"max_port_power_residual_w": residual}


def inspect_trace(key, path, profile, inputs, report):
    cols, rows = numeric_csv(path)
    if (set(report["units"]) != set(cols) or document_hash(
        [(name, report["units"][name]) for name in cols]
    ) != profile["column_unit_sha256"]):
        raise ValueError("trace schema or units differ")
    s = dict(zip(cols, rows.T, strict=True))
    if key == "wrobel":
        audit = _observer(inputs, s, report)
    elif key == "yan":
        audit = _torque(inputs, s)
    else:
        audit = _heat(inputs, s, key == "thermal")
    return cols, rows, audit
