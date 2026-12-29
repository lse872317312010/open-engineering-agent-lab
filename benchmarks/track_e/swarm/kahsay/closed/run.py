"""Standalone sampled Kahsay synthetic closed-loop study on pinned OEAL main."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
from kahsay_checks import audit, graph, mae, peak, require
from kahsay_loop import (
    CASES,
    CONFIG,
    DURATION,
    INNER,
    LOAD_AT,
    OMEGA,
    OUTER,
    PAIRS,
    SPEED_DT,
    TORQUE,
    execute,
    parameters,
)

from benchmarks.track_e import evidence as ev
from benchmarks.track_e import kahsay as k
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import signal_unit, stream

MAIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
HERE = Path(__file__).resolve().parent
FILES = ("run.py", "kahsay_checks.py", "kahsay_loop.py")
PINS = {
    "kahsay.py": "2ebcf83958c05c7e4c15fe1fcc2b22801066edc6e67b96d341856ac0891211a5",
    "kahsay_common_mode.py": "8c419a0d913a08449c625b3495780ff8cbed2a8081f46868f80dcb5cb0e1b1a6",
    "joint.py": "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "evidence.py": "85a32c1973488819a4b27a263e76f55975d0e87e4537d826078e19fed86e835b",
}
SCOPE = ("Synthetic sampled speed PI + feedback, native FOC and PMSM joint. "
         "The PMSM, limits, scheduling, anti-windup and test stimuli are research choices. "
         "No physical test, BiOA rerun or author performance validation.")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity():
    inherited = ev.provenance("kahsay")
    bound = {p: sha(ev.ROOT/"benchmarks/track_e"/p) for p in PINS}
    require(bound == PINS, "unreviewed main source")
    return dict(
        main=MAIN, doi=k.DOI, source=k.URL, source_sections=["Eq. 1", "Eqs. 6-8", "Table 5",
                                                           "Figs. 3-4", "Section 4", "Table 6"],
        inherited_track_e_base=inherited["base"], provenance_sha256=document_hash(inherited),
        upstream_files=bound, native_sha256=inherited["native_sha256"],
        host_sha256={p: sha(HERE/p) for p in FILES},
        evidence_level="model_simulated", scientific_acceptance="not_evaluated",
        algorithm_loop="closed_with_sampled_feedback", status="synthetic_closed_loop",
        scope=SCOPE,
        parameters=dict(
            speed_base_rad_s=OMEGA, torque_base_nm=TORQUE, t1_s=k.T1, tc_s=k.TC,
            t2_s=list(k.T2_CASES), reference_target_pu=k.REF, opposing_load_pu=k.LOAD,
            load_start_s=LOAD_AT, duration_s=DURATION, speed_period_s=SPEED_DT,
            current_period_s=CONFIG.control_period_s, integration_step_s=CONFIG.integration_step_s,
            stationary_delay_ticks=CONFIG.delay_samples, outer_gains=list(k.F7),
            gain_order=["kp", "ki_per_s", "k1", "k4_s"], observer_corrections=list(k.corrections()),
            observer_a=k.A, observer_p_per_s=k.P, literal_input_scale_per_s=1.,
            observer_source="https://doi.org/10.15199/48.2025.06.19",
            initial="Zero electrical, mechanical, PI, observer and delayed commands. "
                    "All three temperatures at 25 degC.",
            epochs="Outer state, PI memory and ZOH observer sampled before update. "
                   "Inner PI and radial reference limit at each current tick. "
                   "Stationary command applied one tick later. No new terminal command.",
            reference="0.5*(1-exp(-t/tau)) p.u., or a bare 0.5 step when tau=0.",
            thresholds="Last 200 ms MAE of load speed <1 rad/s and shaft estimate <0.02 Nm "
                       "for the nominal/recovered branches. Failure checks detailed in audit().",
        ),
    )


def held_pairs(outputs):
    result = {}
    for name, direct in PAIRS.items():
        a, b = (dict(zip(OUTER, outputs[n].T, strict=True)) for n in (name, direct))
        for key in ("time_s", "reference_rad_s", "load_nm"):
            np.testing.assert_array_equal(a[key], b[key])
        result[name] = dict(
            comparator=direct,
            difference_mae={col: mae(a[col]-b[col]) for col in (
                "motor_speed_rad_s", "load_speed_rad_s", "shaft_nm", "motor_torque_nm")},
            maximum_load_speed_difference_rad_s=peak(a["load_speed_rad_s"]-b["load_speed_rad_s"]),
        )
    return result


def manifest(folder):
    entries = sorted(folder.rglob("*"))
    require(not folder.is_symlink() and not any(p.is_symlink() for p in entries), "linked data")
    return "".join(f"{sha(p)}  {p.relative_to(folder).as_posix()}\n"
                   for p in entries if p.is_file() and p != folder/"SHA256SUMS")


def export_case(root, label, source, verify):
    case = CASES[label]
    npz, csv = root/(label+".npz"), root/(label+".csv")
    if verify:
        with np.load(npz, allow_pickle=False) as reader:
            require(reader.files == ["samples"], "invalid raw inner trace")
            inner = reader["samples"]
        outer = np.loadtxt(csv, delimiter=",", skiprows=1)
    else:
        outer, inner = execute(case)
        np.savez_compressed(npz, samples=inner)
    metrics = audit(case, outer, inner)
    trace = stream(OUTER, outer, "control_ticks_and_endpoint")
    payload = ev._csv(trace)
    if verify:
        require(payload == csv.read_bytes(), f"{label} CSV changed")
    else:
        with csv.open("xb") as f:
            f.write(payload)
    info = dict(npz=npz.name, array="samples", sha256=sha(npz), columns=INNER,
                units=[signal_unit(c) for c in INNER], rows=len(inner),
                sample_semantics="control_ticks_and_endpoint")
    run = dict(id=label, parameters=parameters(case), metrics=metrics,
               inner=info, view=graph(label, case, trace))
    record = dict(source=source, trace=trace, trace_sha256=document_hash(trace), **run)
    digest = record_ledger_object(root/"ledger", record, verify_existing=verify)
    trace.pop("samples")
    trace.update(csv=csv.name, csv_sha256=sha(csv), rows=len(outer),
                 trace_sha256=record["trace_sha256"])
    return run | dict(trace=trace, ledger_object_sha256=digest), outer


def main(root, verify=False):
    source = identity()
    if verify:
        require(manifest(root) == (root/"SHA256SUMS").read_text(encoding="utf-8"),
                "manifest mismatch")
        stored = read_json(root/"result.json")
    else:
        root.mkdir(parents=True, exist_ok=False)
        (root/"ledger").mkdir()
    runs, arrays = {}, {}
    for label in CASES:
        runs[label], arrays[label] = export_case(root, label, source, verify)
    require(source == identity(), "source changed")
    runtime = stored["runtime"] if verify else dict(python=platform.python_version(),
                                                    numpy=np.__version__)
    result = source | dict(runs=runs, pairs=held_pairs(arrays), runtime=runtime)
    if verify:
        require(stored == result, "summary differs from reconstructed data")
    else:
        _write_json(root/"result.json", result)
        (root/"SHA256SUMS").write_text(manifest(root), encoding="utf-8")
    return dict(main=MAIN, doi=k.DOI, runs=len(runs), result_sha256=sha(root/"result.json"),
                manifest_sha256=sha(root/"SHA256SUMS"), scope=SCOPE,
                boundaries={name: row["metrics"]["boundary"] for name, row in runs.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    print(json.dumps(main(args.output, args.verify), indent=2, allow_nan=False))
