"""Replay or verify Liu's conditional angle-feedback study on the pinned OEAL checkout."""
import argparse
import ast
import json
import lzma
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from benchmarks.track_e import evidence, liu
from oeal.agent_tools import record_ledger_object
from oeal.ir import canonical, document_hash
from oeal.model_view import _node, _param
from oeal.paper_pipeline import _write_json

import diagnostics
import probe
import speed_panel
from probe import HERE, require, sha

KEYS = tuple(f"t{case}_{law}" for case in range(1, 5) for law in diagnostics.LAWS)
SOURCES = ("feedback.patch", "restart.patch", "probe.py", "diagnostics.py", "speed_panel.py",
           "replay.py", "test_liu.py", "Speed.lean", "proof.py", "lean.json")
ARCHIVE = "ledger.json.xz"
SCOPE = ("Conditional secant feedback from rest, all twelve primary cases. Ideal two-level "
         "PWM and measured iq in Eq. 8. No author samples, code or timing recovery.")
LIMITS = [
    "The speed calculation in Fig. 1 is unspecified. Use noiseless, unwrapped angles, "
    "one 5 us backward difference and zero initial memory. This does not identify the "
    "author's differentiator, any filter or any encoder.",
    "With Eq. 8 use actual iq, while Fig. 2 draws a command. Step tests use 5 s between "
    "edges as drawn in Figs. 5 and 6. These choices match the direct-speed comparator.",
    "Use a nominal PI with decoupling, old-state explicit controller updates, circular "
    "voltage clipping and no current limit. Latch centered ideal PWM at 10 kHz. No dead "
    "time, losses or bus dynamics. Roundoff can leave very short gate intervals.",
    "Measurements cover controller ticks. The load-only horizon in tests 3 and 4 ends "
    "before the 15 s command edge. Both this and the full horizon are reported.",
    "Table 3 fails the sufficient inequality in Eq. 10. The sign issue in Eq. 13 and "
    "the discontinuous load remain. No proof of stability, waveform equivalence, author "
    "implementation or experimental performance follows.",
    "The panel-d readouts are raster diagnostics. Peak strokes overlap, JPEG chroma "
    "and clipping affect the visible extent. The three-pixel margin is a reading choice.",
]


def read(path):
    return json.loads(path.read_bytes())


def settings(old):
    reported = old["settings"]
    require(reported["control_period_s"] == reported["integration_step_s"] == 5e-6
            and reported["nominal_motor"]["pole_pairs"] == 2
            and reported["paper_switching_hz"] == 10000 and reported["vdc_v"] == 300
            and reported["bandwidth_hz"] == 500, "wrong electrical settings")
    return reported | dict(
        implementation={name: sha(HERE/name) for name in SOURCES},
        comparator_ledger_sha256=old["ledger_object_sha256"],
        comparator_projection_sha256=probe.PINS["liu-switch/liu/result.json"],
        speed_readout="(angle[k]-angle[k-1])/5us, angle[-1]=0 rad. No wrapping or filtering.",
        sensing="Fig. 1 and Eq. 8. Feed the secant to CTA, observer if active and PI "
                "decoupling. The physical angular speed remains in the PMSM and rho.",
        trace=reported["trace"]+" Also peak speed discrepancy and peak before next edge.",
        figures="Panel d. Restart the modified case at the load boundary with all memories. "
                "Record 8020 ticks, retain each 40th tick, the peak and neighbors and final "
                "tick. Hash full rows in named little-endian double order. Convert to rpm.",
    )


def wiring():
    import liu_sensed as driver
    owner = {c: liu.OWNERS.get(c, "hold") for c in driver.COLS}
    owner.update(previous_angle_rad="readout", measured_speed_rad_s="readout")
    gate = {c: "schedule" if c == "time_s" else "inverter" for c in driver.GATES}
    return owner, gate


def records(jobs):
    """Attach graph metadata, keeping all primary numerical fields unchanged."""
    import liu_sensed as driver
    owners, gate_owners = wiring()
    runs = {}
    for key in KEYS:
        job = jobs[key]
        require(job["sources"] == driver.sources() and job["key"] == key, "worker pin")
        run = dict(job["simulation"])
        gates = run.pop("gates")
        targets = liu._targets(run["controller"], False)
        del targets["alpha_v"], targets["beta_v"]
        targets["measured_speed_rad_s"] = targets.pop("speed_rad_s")
        targets["angle_rad"].append("readout")
        targets.update({f"duty_{c}": ["inverter"] for c in "abc"})
        runs[key] = dict(run, owners=owners, targets=targets)
        runs[key+"_gates"] = dict(trace=gates, primary=key, owners=gate_owners,
                                  targets={"edge_alpha_v": ["motor"], "edge_beta_v": ["motor"]})
    return runs


def jobs_from_record(doc):
    """Recover the jobs for checking canonical content and redoing all audits."""
    source = doc["checks"]["preflight"]["source"]
    jobs = {}
    for key in KEYS:
        run = dict(doc["runs"][key])
        del run["owners"], run["targets"]
        run["gates"] = doc["runs"][key+"_gates"]["trace"]
        jobs[key] = dict(key=key, sources=source, simulation=run)
    return jobs


def compare(run, base):
    require(base["peak_time_s"] < base["next_edge_or_stop_s"], "comparator horizon")
    for key in ("settling_s", "settling_before_next_edge_s"):
        require(run[key] is not None and base[key] is not None, "no settled comparator")
    peak = run["pre_edge_peak_deg"]
    settle = run["settling_before_next_edge_s"]
    return dict(
        table=run["published_table"],
        published_peak_deg=run["published_peak_deg"],
        published_settling_s=run["published_settling_s"],
        direct_peak_deg=base["post_event_peak_deg"],
        direct_load_settling_s=base["settling_before_next_edge_s"],
        direct_full_settling_s=base["settling_s"],
        secant_peak_deg=peak, secant_load_settling_s=settle,
        secant_full_peak_deg=run["post_event_peak_deg"], secant_full_settling_s=run["settling_s"],
        load_delta_vs_direct_deg=peak-base["post_event_peak_deg"],
        load_delta_vs_direct_s=settle-base["settling_before_next_edge_s"],
        load_delta_vs_table_deg=peak-run["published_peak_deg"],
        load_delta_vs_table_s=settle-run["published_settling_s"],
    )


def build(bundle, old, jobs, preflight):
    """Assemble and independently audit native runs before projection."""
    import liu_sensed as driver

    doc = evidence.execute("liu")
    require(set(jobs) == set(KEYS), "missing case")
    checks = {}
    comparisons = {}
    runs = records(jobs)
    for key in KEYS:
        run = runs[key]
        config = driver.inputs(key, old["runs"][key])
        require(driver.inputs(key, doc["runs"][key]) == config, "input mismatch")
        checks[key] = diagnostics.inspect(run, runs[key+"_gates"]["trace"], config)
        comparisons[key] = compare(run, old["runs"][key])
    require(sum(runs[k]["ticks"] for k in KEYS) == 34_800_000, "incomplete trajectories")
    panel = speed_panel.compare(bundle, old, runs)
    lean = read(HERE/"lean.json")
    require(lean["source_sha256"] == sha(HERE/"Speed.lean")
            and lean["checked"]["exit_code"] == 0
            and set(lean["negative"]) == {"residual", "halfImpulse"}, "Lean receipt")
    nodes = doc["nodes"]
    nodes[-1] = _node("hold", None, "Centered duty latch", "oeal.foc.average_svpwm",
                      "100 us duty latch", [_param("Vdc", 300., "V")], [])
    nodes.append(_node("inverter", None, "Two-level gates", "oeal.transforms.clarke",
                       "ideal duration-tagged gate intervals", [], []))
    nodes.append(_node("readout", None, "Mechanical speed from angle", "§2.1 and Fig. 1",
                       "one-step backward difference", [_param("Ts", 5e-6, "s")], []))
    a, b = wiring()
    doc.update(runs=runs, owners=a | b, targets={}, scope=SCOPE, limitations=LIMITS,
               settings=settings(old), comparisons=comparisons, panel_d=panel,
               lean=dict(status="previously_checked", version=lean["version"],
                         scope=lean["scope"], receipt_sha256=sha(HERE/"lean.json")),
               checks=dict(preflight=preflight, retained=checks,
                           job_hashes={k: document_hash(jobs[k]) for k in KEYS}))
    doc["settings_sha256"] = document_hash(doc["settings"])
    doc["raw_sha256"] = document_hash({k: r["trace"] for k, r in runs.items()})
    return doc


def materialize(output, doc):
    """Reconstitute a full OEAL ledger and CSV projection from the compressed record."""
    output.mkdir(parents=True, exist_ok=False)
    (output/"ledger").mkdir()
    digest = record_ledger_object(output/"ledger", doc)
    raw = output/"ledger"/(digest+".json")
    # Canonical key ordering keeps the external projection stable on re-export.
    index = {liu.DOI: evidence.project(output, read(raw))}
    _write_json(output/"results.json", index)
    _write_json(output/"manifest.json", dict(
        bindings=["liu"], base=evidence.BASE, index_sha256=sha(output/"results.json")))
    require(evidence.verify_bundle(output) == index, "projection round trip")
    return raw, output/"liu/result.json"


def summary(doc, archive, projection):
    rows = doc["comparisons"]
    runs = doc["runs"]
    checks = doc["checks"]["retained"]
    panel = {}
    for fig, r in doc["panel_d"].items():
        panel[fig] = dict(red_extent_rpm=r["chroma_thresholds"]["30"]["extent_rpm"],
                          reading_rpm=r["reading_rpm"], direct_rpm=r["direct"]["peak_rpm"],
                          secant_rpm=r["secant"]["peak_rpm"],
                          secant_minus_red_px=r["secant"]["peak_minus_red_px"],
                          overlaps_plot_boundary=r["overlaps_plot_boundary"])
    return dict(
        doi=doc["doi"], url=doc["url"], base=doc["provenance"]["base"], scope=doc["scope"],
        **evidence.BOUNDARY, raw_ledger=ARCHIVE, archive_sha256=sha(archive),
        ledger_object_sha256=document_hash(doc), result_sha256=sha(projection),
        retained_streams_sha256=doc["raw_sha256"], settings_sha256=doc["settings_sha256"],
        compared_to_ledger=doc["settings"]["comparator_ledger_sha256"],
        trajectories=len(KEYS), ticks=sum(runs[k]["ticks"] for k in KEYS),
        gate_intervals=sum(runs[k]["gate_intervals"] for k in KEYS),
        native_substeps=sum(runs[k]["native_substeps"] for k in KEYS),
        direct_probe_ticks=480*len(KEYS), secant_probe_ticks=240*len(KEYS),
        exact_windows=sum(c["exact_window_replays"] for c in checks.values()),
        exact_ticks=sum(c["exact_ticks"] for c in checks.values()),
        panel_replay_ticks=8*speed_panel.COUNT,
        max_sensor_error_rad_s=max(runs[k]["max_sensor_error_rad_s"] for k in KEYS),
        max_flux_error_v=max(runs[k]["max_normalized_flux_defect_v"] for k in KEYS),
        max_momentum_error_nm=max(runs[k]["max_normalized_momentum_defect_nm"] for k in KEYS),
        max_identity_error_nm=max(abs(c["jump"]["identity_defect_nm"]) for c in checks.values()),
        normalized_shock_ratios={k: c["jump"]["scaled_increment_difference"]
                                 for k, c in checks.items()},
        max_abs_load_deltas={k: max(abs(r[k]) for r in rows.values()) for k in (
            "load_delta_vs_direct_deg", "load_delta_vs_direct_s",
            "load_delta_vs_table_deg", "load_delta_vs_table_s")},
        load_windows_s={"1,2": "[8,10)", "3,4": "[13,15)"},
        full_windows_s={"1,2": "[8,10)", "3,4": "[13,19)"},
        panel_d=panel, comparisons=rows, lean=doc["lean"],
    )


def collect(work, receipt):
    require(read(work/"probe.json") == receipt, "unmatched early probe")
    names = {k+".json" for k in KEYS}
    require({p.name for p in (work/"raw").iterdir()} == names, "worker inventory")
    jobs = {k: read(work/"raw"/(k+".json")) for k in KEYS}
    receipts = ast.literal_eval((work/"run.log").read_text().splitlines()[-1])
    require(receipts == {k: document_hash(j) for k, j in jobs.items()}, "worker receipt drift")
    return jobs


def run_workers(work, receipt, workers):
    require(not (work/"run.log").exists() and not (work/"raw").exists(), "choose fresh work")
    _write_json(work/"probe.json", receipt)
    print("Primary startup, shock and secant probes passed. Running full trajectories.",
          flush=True)
    cmd = [sys.executable, "-u", str(work/"stage/liu_sensed.py"), str(work/"raw"),
           "--workers", str(workers)]
    with (work/"run.log").open("x") as log:
        subprocess.run(cmd, stdout=log, check=True)
    return collect(work, receipt)


def load_archive(output):
    receipt = read(output/"summary.json")
    require(sha(output/ARCHIVE) == receipt["archive_sha256"]
            and sha(output/"result.json") == receipt["result_sha256"], "output integrity")
    data = lzma.decompress((output/ARCHIVE).read_bytes())
    doc = json.loads(data)
    require(data == (canonical(doc)+"\n").encode()
            and document_hash(doc) == receipt["ledger_object_sha256"], "ledger content")
    return doc


def execute(args, scratch):
    old = probe.activate(args.old, scratch/"stage")
    checked = probe.check(args.old, scratch/"stage")
    speed_panel.observe(args.old)
    if args.proof:
        import proof
        require(proof.receipt() == read(HERE/"lean.json"), "Lean audit differs")
    if args.probe:
        print(json.dumps(checked, indent=2))
        return
    if args.verify:
        previous = load_archive(args.output)
        jobs = jobs_from_record(previous)
    else:
        require(not args.output.exists(), "supply a new --output")
        jobs = (collect(args.collect, checked) if args.collect
                else run_workers(scratch, checked, args.workers))
    doc = build(args.old, old, jobs, checked)
    if args.verify:
        require(document_hash(previous) == document_hash(doc), "reconstruction mismatch")
    raw, projection = materialize(args.materialize or scratch/"native", doc)
    archive = args.output/ARCHIVE
    if args.verify:
        require((args.output/"result.json").read_bytes() == projection.read_bytes(),
                "projection bytes differ")
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        archive.write_bytes(lzma.compress(raw.read_bytes(), preset=6))
        shutil.copyfile(projection, args.output/"result.json")
    result = summary(doc, archive, projection)
    if args.verify:
        require(read(args.output/"summary.json") == result, "summary mismatch")
    else:
        _write_json(args.output/"summary.json", result)
        require(document_hash(load_archive(args.output)) == document_hash(doc), "compression")
    print(result["doi"], result["ticks"], "ticks,", result["exact_windows"],
          "replayed windows,", result["ledger_object_sha256"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--old", required=True, type=Path, help="previous OEAL Track E bundle")
    ap.add_argument("--output", type=Path, help="new output, or existing when verifying")
    ap.add_argument("--materialize", type=Path, help="new native projection directory")
    ap.add_argument("--proof", action="store_true", help="also rerun Lean 4.29.0 checks")
    ap.add_argument("--workers", type=int, choices=(1, 2), default=2)
    ap.add_argument("--work", type=Path, help="retain intermediate jobs in this new directory")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="audit an existing output")
    mode.add_argument("--probe", action="store_true", help="only run the preflight")
    mode.add_argument("--collect", type=Path, help="package previous --work outputs")
    args = ap.parse_args()
    if not args.output and not args.probe:
        ap.error("supply --output")
    if os.environ.get("OPENBLAS_NUM_THREADS") != "1":
        ap.error("set OPENBLAS_NUM_THREADS=1")
    if args.work:
        args.work.mkdir(parents=True, exist_ok=False)
        execute(args, args.work)
    else:
        with tempfile.TemporaryDirectory(prefix="liu-") as tmp:
            execute(args, Path(tmp))


if __name__ == "__main__":
    main()
