"""Independently reconstruct sensors, controller, event physics and paired outcomes."""

import argparse
import json
import math
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
from design import (
    CFG,
    CONTRACT,
    HERE,
    REGISTRATION,
    RELEASE,
    SPEC,
    TICKS,
    TS,
    Cell,
    cells,
    check,
    extract,
    points,
    read,
    request,
    sha,
    verify,
)

# isort: split
from audit import MapCheck, Reference, audit_physics, close, pulse_metrics, words, worst
from common import same_report, write
from inspect_speed import measurements
from run import calibrate, upstream

RULE = SPEC["criteria"]
HISTORY = {
    r["trace"]: r for r in read(HERE.parent / "hu_speed/evidence/index.json")["report"]["cases"]
}
TICK_FIELDS = """t_s ref_q_a id_a iq_a theta_rad speed_rad_s bus_v memory_d_v memory_q_v
u1d_v u1q_v u2d_v u2q_v reason horizon u1a u1b u1c u2a u2b u2c bias_d_v bias_q_v
sample_s seen_id_a seen_iq_a seen_theta_rad seen_speed_rad_s seen_bus_v adc_a adc_b
adc_bus encoder""".split()
HALF_FIELDS = """half_t_s word_tick word_slot compare_a compare_b compare_c
applied_alpha_v applied_beta_v""".split()
EDGE_FIELDS = [
    "edge_" + k
    for k in """end_s half cmd blank rails ia_a ib_a ic_a valpha_v vbeta_v vdc_v
bridge_a source_a sink_a tw_c tc_c r_ohm copper_w theta_rad speed_rad_s id_a iq_a
flux_alpha_wb flux_beta_wb torque_nm br_t bt_t""".split()
]
INTS = set(
    """reason horizon u1a u1b u1c u2a u2b u2c adc_a adc_b adc_bus encoder word_tick
word_slot compare_a compare_b compare_c edge_half edge_cmd edge_blank edge_rails""".split()
)
SCORES = (
    "joint_pass",
    "pulse_pass",
    "recovery_pass",
    "edge_pass",
    "phase_review_pass",
    "full_pass",
)
COSTS = ("peak_phase_a", "copper_energy_j", "peak_torque_nm", "final_winding_c", "min_bus_v")


@lru_cache(maxsize=8)
def calibration(sources, hz):
    # Only the historical nominal gain is shared. Decisions and dynamics are rebuilt below.
    return calibrate(upstream(sources / "hu-source", CFG), CFG, hz)[1:]


@lru_cache(maxsize=1)
def field(sources):
    return MapCheck(sources / "plant.json.gz", CFG)


def load_trace(path):
    with np.load(path, allow_pickle=False) as raw:
        expected = TICK_FIELDS + HALF_FIELDS + EDGE_FIELDS
        check(
            len(raw.files) == len(expected) and set(raw.files) == set(expected), "signal manifest"
        )
        z = dict(raw)
    check(0 < len(z["edge_end_s"]) <= 2 * TICKS * 32, "invalid edge count")
    for keys, n in (
        (TICK_FIELDS, TICKS),
        (HALF_FIELDS, 2 * TICKS),
        (EDGE_FIELDS, len(z["edge_end_s"])),
    ):
        for k in keys:
            check(
                z[k].shape == (n,) and z[k].dtype == np.dtype("<i4" if k in INTS else "<f8"),
                "axis or dtype " + k,
            )
    return z


def phase_envelope(z):
    return np.maximum.reduce([abs(z["edge_i" + p + "_a"]) for p in "abc"])


def first(mask):
    indices = np.flatnonzero(mask)
    return None if not len(indices) else int(indices[0])


def inspect(z, cell, sources):
    table = field(sources)
    case, setup = cell.case, cell.point.setup
    close(z["t_s"], np.arange(TICKS) * TS, 1e-14, "control times")
    physical = audit_physics(z, case, table, setup)
    tune, bandwidth = calibration(sources, cell.hz)
    ref = Reference(CFG, cell.hz, 1, "hu_return_edge", tune if cell.tracking else 0.0)
    observed = measurements(z, setup, cell.profile, table.zero, ref)
    for k, expected in observed.items():
        close(z["seen_" + k], expected, 3e-10, "measured " + k)
    words({**z, **observed}, ref, case, table.zero, setup=setup)
    scores = pulse_metrics(z, case)
    err = (observed["id_a"] - z["id_a"]) + 1j * (observed["iq_a"] - z["iq_a"])
    data = dict(
        **physical,
        **scores,
        max_feedback_error_a=worst(err),
        max_estimator_error_rad_s=worst(observed["speed_rad_s"] - z["speed_rad_s"]),
    )
    if cell.point.fixture in SPEC["known"] and not cell.tracking:
        tag = f"{cell.point.fixture}-pulse-{cell.profile}-n{cell.n}.npz"
        prior = HISTORY[tag]
        exclude = {"trace", "sha256", "fixture", "refinement", "profile", "task", "status"}
        check(prior["status"] == "complete", "prior record incomplete")
        same_report(data, {k: v for k, v in prior.items() if k not in exclude}, tag)
        data.update(historical_trace=tag, historical_sha256=prior["sha256"])
    edge_ok = (
        scores["edge_recovery_s"] is not None and scores["edge_recovery_s"] <= RULE["deadline_s"]
    )
    limit = z["seen_bus_v"] / math.sqrt(3)
    radius = np.maximum.reduce(
        [np.hypot(z["u" + i + "d_v"], z["u" + i + "q_v"]) for i in ("1", "2")]
    )
    limited = (radius > limit + 1e-10) & (z["reason"] == 0)
    peak = int(np.argmax(phase_envelope(z)))
    late = np.flatnonzero(z["edge_end_s"] >= RELEASE * TS + RULE["deadline_s"])
    q = np.hypot(z["edge_id_a"], z["edge_iq_a"])
    hi = int(late[np.argmax(q[late])])
    close([q[hi]], [scores["ripple_late_a"]], 1e-13, "endpoint maximum")
    return dict(
        **data,
        edge_pass=edge_ok,
        full_pass=bool(scores["joint_pass"] and edge_ok and physical["phase_review_pass"]),
        phase_index=peak,
        late_index=hi,
        phase_time_s=float(z["edge_end_s"][peak]),
        late_time_s=float(z["edge_end_s"][hi]),
        tune_rad_s=float(tune),
        bandwidth_hz=float(bandwidth),
        beta=float(ref.back_calculation),
        first_saturation_tick=first(limited),
        first_return_tick=first(z["reason"] > 0),
        return_reason=int(z["reason"][-1]),
        limited_pulse_ticks=int(sum(limited & (z["ref_q_a"] != 0))),
        max_memory_v=worst(z["memory_d_v"] + 1j * z["memory_q_v"]),
        peak_bias_v=worst(z["bias_d_v"] + 1j * z["bias_q_v"]),
        final_winding_c=float(z["edge_tw_c"][-1]),
        final_case_c=float(z["edge_tc_c"][-1]),
    )


def audit_one(cell, *, folder, sources, files):
    regular, halt = cell.key + ".npz", cell.key + ".json"
    check((regular in files) != (halt in files), "missing or duplicate " + cell.key)
    name = regular if regular in files else halt
    path = folder / name
    verify(path, files[name])
    tag = dict(
        key=cell.key, input=cell.point.key, arm=cell.arm, n=cell.n, trace=name, sha256=files[name]
    )
    if name == halt:
        from generate import simulate
        from protocol import bind_sources

        bind_sources(sources)
        with tempfile.TemporaryDirectory() as tmp:
            actual = simulate(cell, sources=sources, folder=Path(tmp))
            check(actual == (name, files[name]), "unreproducible domain stop")
        check(cell.point.fixture not in SPEC["known"] or cell.tracking, "old control stopped")
        return dict(**tag, status="domain_stop", detail=read(path), **dict.fromkeys(SCORES, False))
    data = inspect(load_trace(path), cell, sources)
    if "historical_trace" in data:
        data["historical_bytes_equal"] = data["historical_sha256"] == tag["sha256"]
    return dict(**tag, status="complete", **data)


def compare_arms(rows, inputs, gate, level=None):
    candidate = SPEC["candidate"]
    arms = {a: dict(passed=[], wins=[], losses=[], both_failed=[]) for a in SPEC["arms"]}
    for p in inputs:

        def accepted(arm, p=p):
            return all(
                rows[Cell(p, arm, n).key][gate] for n in ([level] if level else SPEC["refinements"])
            )

        result = accepted(candidate)
        for arm, record in arms.items():
            other = accepted(arm)
            if other:
                record["passed"].append(p.key)
            if result != other:
                record["wins" if result else "losses"].append(p.key)
            if not result and not other:
                record["both_failed"].append(p.key)
    return arms


def paired_cost(base, trial):
    row = dict(input=trial["input"], n=trial["n"], complete=False, cost_pass=False)
    if base["status"] == trial["status"] == "complete":
        delta = {k: trial[k] - base[k] for k in COSTS}
        peak = delta["peak_phase_a"] > RULE["delta_phase_a"]
        copper = delta["copper_energy_j"] > RULE["delta_copper_j"]
        row.update(
            complete=True,
            delta=delta,
            higher_phase=peak,
            higher_copper=copper,
            cost_pass=not (peak or copper),
        )
    return row


def paired_prefix(on, off, loaded):
    row = dict(input=off["input"], profile=SPEC["arms"][off["arm"]][0], n=off["n"], complete=False)
    if on["status"] == off["status"] == "complete":
        a, b = loaded[on["key"]], loaded[off["key"]]
        k = off["first_saturation_tick"]
        check(k == on["first_saturation_tick"], "first memory action changed the past")
        end = TICKS if k is None else k + 1
        for field_name in TICK_FIELDS:
            close(
                a[field_name][:end],
                b[field_name][:end],
                0 if field_name in INTS else 3e-8,
                "pre-activation " + field_name,
            )
        for field_name in HALF_FIELDS:
            close(
                a[field_name][: 2 * end],
                b[field_name][: 2 * end],
                0 if field_name in INTS else 3e-8,
                "pre-activation " + field_name,
            )
        for field_name in EDGE_FIELDS:
            close(
                a[field_name][a["edge_half"] < 2 * end],
                b[field_name][b["edge_half"] < 2 * end],
                0 if field_name in INTS else 3e-8,
                "pre-activation " + field_name,
            )
        dm = np.hypot(a["memory_d_v"] - b["memory_d_v"], a["memory_q_v"] - b["memory_q_v"])
        du = np.maximum.reduce(
            [
                np.hypot(a[u + "d_v"] - b[u + "d_v"], a[u + "q_v"] - b[u + "q_v"])
                for u in ("u1", "u2")
            ]
        )
        different = np.logical_or.reduce([a[k] != b[k] for k in INTS if k.startswith("u")])
        row.update(
            complete=True,
            first_saturation_tick=k,
            common_prefix_ticks=end,
            first_memory_tick=first(dm > 3e-8),
            first_word_tick=first(du > CFG["checks"]["command_v"]),
            first_compare_tick=first(different),
            identical=on["sha256"] == off["sha256"],
        )
    return row


def aggregate(records, inputs, folder):
    rows = {r["key"]: r for r in records}
    check(
        list(rows) == [c.key for c in cells(inputs)] and len(rows) == len(records),
        "trial membership or order",
    )
    groups = {}
    for label, subset in (
        ("known", [p for p in inputs if p.fixture in SPEC["known"]]),
        ("fresh", [p for p in inputs if p.fresh]),
        ("local", [p for p in inputs if p.fixture == "local"]),
    ):
        if subset:
            groups[label] = {
                name: {gate: compare_arms(rows, subset, gate, n) for gate in SCORES}
                for name, n in (("both", None), ("n1", 1), ("n2", 2))
            }
    costs, prefixes, refinements = [], [], []
    for p in inputs:
        loaded = {}
        for cell in cells([p]):
            r = rows[cell.key]
            if r["status"] == "complete":
                loaded[cell.key] = load_trace(folder / r["trace"])
        for n in SPEC["refinements"]:
            base, trial = [
                rows[Cell(p, arm, n).key] for arm in (SPEC["baseline"], SPEC["candidate"])
            ]
            costs.append(paired_cost(base, trial))
            for kind in ("raw", "pred"):
                on, off = [rows[Cell(p, kind + "_" + flag, n).key] for flag in ("on", "off")]
                prefixes.append(paired_prefix(on, off, loaded))
        for arm in SPEC["arms"]:
            coarse, fine = [rows[Cell(p, arm, n).key] for n in SPEC["refinements"]]
            ref = dict(
                input=p.key,
                arm=arm,
                disagree=[k for k in SCORES if coarse[k] != fine[k]],
                complete=coarse["status"] == fine["status"] == "complete",
            )
            if ref["complete"]:
                a, b = loaded[coarse["key"]], loaded[fine["key"]]
                ref.update(
                    peak_tick_delta_a=worst((a["id_a"] - b["id_a"]) + 1j * (a["iq_a"] - b["iq_a"])),
                    peak_speed_delta_rad_s=worst(a["speed_rad_s"] - b["speed_rad_s"]),
                    peak_bus_delta_v=worst(a["bus_v"] - b["bus_v"]),
                )
            refinements.append(ref)
    summary = None
    if "local" not in groups:
        trial, base = SPEC["candidate"], SPEC["baseline"]
        fresh = groups["fresh"]
        ninputs = SPEC["new_inputs"]
        check(len(inputs) == SPEC["all_inputs"] and len(rows) == SPEC["traces"], "matrix size")
        old_ok = len(groups["known"]["both"]["joint_pass"][trial]["passed"]) == len(SPEC["known"])
        all_new = len(fresh["both"]["joint_pass"][trial]["passed"]) == ninputs
        losses = [
            {"group": label, "level": n, "input": key}
            for label, g in groups.items()
            for n in ("n1", "n2")
            for key in g[n]["joint_pass"][base]["losses"]
        ]
        subset = [p.key for p in inputs if p.fresh]
        newcosts = [c for c in costs if c["input"] in subset]
        check(len(newcosts) == ninputs * 2, "new cost pairs")
        history = [r for r in records if "historical_trace" in r]
        check(len(history) == 12, "historical membership")
        summary = dict(
            transfer=old_ok and all_new and not losses,
            all_known=old_ok,
            all_new=all_new,
            losses=losses,
            switching=len(fresh["both"]["full_pass"][trial]["passed"]) == ninputs,
            cost=all(c["cost_pass"] for c in newcosts),
            historical_metrics=len(history),
            historical_bytes=sum(int(r["historical_bytes_equal"]) for r in history),
            new_higher_phase=[c for c in newcosts if c.get("higher_phase")],
            new_higher_copper=[c for c in newcosts if c.get("higher_copper")],
            stops=[r["key"] for r in records if r["status"] != "complete"],
        )
    return dict(
        summary=summary,
        groups=groups,
        costs=costs,
        tracking_pairs=prefixes,
        refinements=refinements,
    )


def audit(folder, jobs, local=None):
    manifest = read(folder / "manifest.json")
    check(
        manifest["schema"] == "oeal.hu.loaded-raw.v1"
        and manifest["registration"] == REGISTRATION
        and manifest["contract"] == CONTRACT
        and manifest["local"] == local,
        "unregistered manifest",
    )
    for filename in ("design.py", "generate.py"):
        verify(HERE / filename, manifest["producer"][filename])
    inputs = points() if local is None else [request(local)]
    files = manifest["files"]
    trials = list(cells(inputs))
    check(
        len(files) == len(trials)
        and set(files)
        == {p.name for p in folder.iterdir() if p.name not in ("manifest.json", "report.json")},
        "unexpected files or trial count",
    )
    with tempfile.TemporaryDirectory() as tmp:
        sources = Path(tmp) / "sources"
        extract(sources)
        fn = partial(audit_one, folder=folder, sources=sources, files=files)
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            records = list(pool.map(fn, trials))
    return dict(
        schema=SPEC["schema"],
        contract=CONTRACT,
        manifest=sha(folder / "manifest.json"),
        inputs=[
            dict(key=p.key, fixture=p.fixture, setup=p.setup, target_a=p.target) for p in inputs
        ],
        records=records,
        **aggregate(records, inputs, folder),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--input", type=Path, help="must match the local generation request")
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--check", action="store_true", help="rebuild and compare an existing report")
    args = cli.parse_args()
    local = read(args.input) if args.input else None
    if args.input:
        request(local)
    report = audit(args.folder, args.jobs, local)
    out = args.folder / "report.json"
    if args.check:
        check(
            json.dumps(report, sort_keys=True, allow_nan=False)
            == json.dumps(read(out), sort_keys=True, allow_nan=False),
            "report differs",
        )
    else:
        check(not out.exists(), "report exists, use --check")
        write(out, report)
    print(len(report["records"]), "audited")
    for k, g in report["groups"].items():
        print(
            k,
            {
                gate: {a: len(r["passed"]) for a, r in arms.items()}
                for gate, arms in g["both"].items()
            },
        )
    if report["summary"]:
        print({k: v if not isinstance(v, list) else len(v) for k, v in report["summary"].items()})
