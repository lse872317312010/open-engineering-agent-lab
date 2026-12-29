"""Kahsay supplementary Track E sensitivity. Usage and limits in README.md."""

import argparse
import hashlib
import json
import platform
import re
import subprocess
from importlib.metadata import version
from pathlib import Path

import numpy as np
from benchmarks.track_e import evidence as ev
from benchmarks.track_e import kahsay as k
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

import consistency
import native
import readback
from transfer import COMPARATORS, direct_gains

HERE = Path(__file__).resolve().parent
BINDING = "kahsay"
SCRIPTS = ["replay.py", "native.py", "transfer.py", "readback.py",
           "consistency.py", "Readback.lean"]
PATCH = {
    "joint.py": "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "kahsay.py": "2ebcf83958c05c7e4c15fe1fcc2b22801066edc6e67b96d341856ac0891211a5",
    "evidence.py": "85a32c1973488819a4b27a263e76f55975d0e87e4537d826078e19fed86e835b",
}
SCOPE = ("Conditional controller and command sensitivity. The area calibration uses only "
         "Fig. 9b. The exact printed gains and common input assumptions give unresolved "
         "Table 3 and 4 discrepancies. No author waveform or performance validation.")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def lean():
    release = subprocess.check_output(["lean", "--version"], text=True).strip()
    check(release.startswith("Lean (version 4.29.0,"), "requires Lean 4.29.0")
    output = subprocess.check_output(["lean", "Readback.lean"], cwd=HERE, text=True)
    reports = {}
    for line in output.splitlines():
        match = re.fullmatch(r"'KahsayReadback\.(\w+)' depends on axioms: \[([^\]]*)\]", line)
        check(match is not None and match[1] not in reports, "unexpected Lean output")
        reports[match[1]] = match[2].split(", ")
        check(set(reports[match[1]]) <= {"propext", "Classical.choice", "Quot.sound"},
              "unexpected axiom")
    check(set(reports) == {"area", "channels", "noLinearTerm", "reverseTriangle", "tableThree"},
          "incomplete Lean report")
    return dict(version=release, axioms=reports, scope="algebraic implications only")


def inputs():
    prov = ev.provenance(BINDING)
    for filename, digest in PATCH.items():
        check(prov["adapter_sha256"]["benchmarks/track_e/"+filename] == digest,
              f"unreviewed {filename}")
    return prov, {name: sha(HERE/name) for name in SCRIPTS}


def parameters(cal, code):
    return dict(
        source=k.URL, doi=k.DOI, ref63="https://www.mdpi.com/1996-1073/17/19/4786",
        companion="https://www.red.pe.org.pl/articles/2025/6/19.pdf#page=3",
        companion_doi="10.15199/48.2025.06.19", supplement_code_sha256=code,
        target_figures_sha256={str(i): v for i, v in readback.RENDERS.items()},
        units="Normalized speeds and torques, artificial reporting bases 1 rad/s and 1 N m",
        t1_s=k.T1, t2_s=list(k.T2_CASES), tc_s=k.TC, initial="rest, all states zero",
        dt_s=k.DT, duration_s=k.DT*k.LAST, row_count=k.LAST+1,
        opposing_load_pu=k.LOAD, load_event_s=k.DT*k.EVENT,
        epochs="Continuous OEAL RK4 with r(t) at each stage, constant load on each interval. "
               "Right-continuous sampled inputs and instantaneous outputs including endpoint.",
        speed_pu=k.REF, request="0.5*(1-exp(-t/tau)); conditional one-pole only",
        tau_s=cal["tau_hypothesis_s"], calibration_sha256=document_hash(cal),
        nominal_gains_order=["kp", "ki_per_s", "k1", "k4_s"],
        candidates_zeta_omega_per_s=list(COMPARATORS),
        modes_p_per_s_and_drawn=consistency.MODES, observer_a=k.A,
        drawn_input_scale_per_s=1., ideal_torque="no limit, no delay, lossless",
        eq25_columns=k.COLUMNS[5:9], eq25_direct="df_z07_w30", abs_oracle_limit_pu=1e-5,
        edge_axes_column_xzero_xscale_yzero_yscale=readback.AXES,
        signed_difference_crops=readback.DIFFERENCES,
    )


def manifest(root):
    files = sorted(root.rglob("*"))
    check(not root.is_symlink() and not any(p.is_symlink() for p in files), "linked input")
    return "".join(f"{sha(p)}  {p.relative_to(root).as_posix()}\n" for p in files
                   if p.is_file() and p != root/"SHA256SUMS")


def summarize(record, item, bounds):
    runs, pairs = record["runs"], record["checks"]["eq25"]
    entries = {}
    for label, _, _ in native.run_set(k.T2_CASES[0]):
        keys = [label+f"_{j}x" for j in range(1, 4)]
        observations = [o for key in keys for o in runs[key].get("checks", {}).values()]
        if not observations:
            continue
        hits = {}
        for phase, start in (("startup", True), ("loaded", False)):
            group = [obs for key in keys for m, obs in runs[key]["checks"].items()
                     if m.startswith("start") == start]
            hits[phase] = [sum(o["within_2px"] for o in group),
                           sum(o["within_3px"] for o in group), len(group)]
        if label.startswith("f7"):
            delta = np.abs([pairs[key]["delta_pu"] for key in keys])
            hits["max_eq25_abs_delta_pu"] = float(delta.max())
            hits["eq25_within_half_last_digit_of_12"] = int((delta <= .00005).sum())
            panels = [pair for key in keys for pair in pairs[key]["signed_panels"].values()]
            hits["signed_visible_pixels_within_3px"] = {
                sign: sum(row[sign]["within_3px"] for row in panels)
                for sign in ("direct_minus_f7", "f7_minus_direct")
            } | {"total": sum(row["direct_minus_f7"]["n"] for row in panels)}
        entries[label] = hits
    gaps = {}
    for n in (2, 3):
        case = bounds["cases"][f"{n}x_f5_f7"]
        gaps[f"{n}x_f5_f7"] = {i: case[i][0] for i in (
            "minimum_pu", "max_shared_pu", "max_any_pair_pu")}
    return dict(
        doi=k.DOI, source=k.URL, base=ev.BASE, scope=SCOPE,
        scientific_acceptance="not_evaluated", status="conditional_sensitivity",
        raw="study/kahsay/result.json", ledger=item["ledger_object_sha256"],
        native_runs=item["runs"], rows=item["stored_rows"],
        max_native_vs_oracle_pu=max(max(r["oracle_max_abs_pu"]) for r in runs.values()),
        fig9b_area_s=record["calibration"]["area_top_center_bottom_s"][1],
        conditional_tau_s=record["settings"]["tau_s"],
        nominal_df_ki_per_s=direct_gains(k.T2_CASES[0], *COMPARATORS[0])[1],
        eq25_direct="df_z07_w30", eq25_gap_bounds_motor_speed=gaps,
        edge_count_order=["within_2px", "within_3px", "tested"], held_out_edges=entries,
        lean=record["lean"]["scope"],
    )


def generate(old, root):
    prov, code = inputs()
    images = readback.read_images(old)
    cal = readback.calibration(images[9])
    settings = parameters(cal, code)
    algebra = lean()
    check(not root.exists(), "use a new output directory")
    bounds, arrays = consistency.assess()
    runs, checks = native.study(images, settings["tau_s"])
    check((prov, code) == inputs(), "implementation changed during study")
    root.mkdir(parents=True)
    study = root/"study"
    (study/"ledger").mkdir(parents=True)
    _write_json(root/"bounds.json", bounds)
    np.savez_compressed(root/"separated.npz", **arrays)
    _write_json(root/"calibration.json", cal)
    record = ev.BOUNDARY | dict(
        binding=BINDING, doi=k.DOI, url=k.URL, provenance=prov, scope=SCOPE, lean=algebra,
        runtime=dict(python=platform.python_version(), numpy=np.__version__,
                     scipy=version("scipy"), pillow=version("pillow"),
                     jsonschema=version("jsonschema")),
        raw_sha256=document_hash({key: run["trace"] for key, run in runs.items()}),
        auxiliary_sha256={name: sha(root/name) for name in (
            "bounds.json", "calibration.json", "separated.npz")},
        settings=settings, settings_sha256=document_hash(settings), checks=checks, calibration=cal,
        runs=runs, nodes=native.nodes(settings["tau_s"]), owners=k.OWNERS, targets=k.DIRECT,
    )
    record_ledger_object(study/"ledger", record)
    index = {k.DOI: ev.project(study, record)}
    _write_json(study/"results.json", index)
    _write_json(study/"manifest.json", dict(
        bindings=[BINDING], base=ev.BASE, index_sha256=sha(study/"results.json"),
    ))
    summary = summarize(record, index[k.DOI], bounds)
    _write_json(root/"result.json", summary)
    (root/"SHA256SUMS").write_text(manifest(root), encoding="utf-8")
    return summary


def verify(old, root, *, recheck_lean=False):
    prov, code = inputs()
    check(manifest(root) == (root/"SHA256SUMS").read_text(encoding="utf-8"), "manifest mismatch")
    item = ev.verify_bundle(root/"study")[k.DOI]
    record = read_json(root/"study"/BINDING/"result.json")
    cal = readback.calibration(readback.read_images(old)[9])
    check(read_json(root/"calibration.json") == cal == record["calibration"],
          "calibration mismatch")
    check(document_hash(parameters(cal, code)) == record["settings_sha256"], "settings mismatch")
    check(prov == record["provenance"], "provenance mismatch")
    for name in ("calibration.json", "bounds.json", "separated.npz"):
        check(record["auxiliary_sha256"][name] == sha(root/name), "auxiliary mismatch")
    if recheck_lean:
        check(lean() == record["lean"], "algebra mismatch")
    bounds = read_json(root/"bounds.json")
    summary = summarize(record, item, bounds)
    check(summary == read_json(root/"result.json"), "summary mismatch")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--old", type=Path, required=True, help="previous bundle root")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify", action="store_true", help="verify existing projection and hashes")
    ap.add_argument("--recheck-lean", action="store_true", help="rerun Lean during verification")
    args = ap.parse_args()
    if args.verify:
        result = verify(args.old, args.output, recheck_lean=args.recheck_lean)
    else:
        result = generate(args.old, args.output)
    print(json.dumps(result, indent=2, allow_nan=False))
