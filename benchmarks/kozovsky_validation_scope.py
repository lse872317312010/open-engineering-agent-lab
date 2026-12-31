"""Exact source Table4 transfer and Algorithm2/3 validation scope; no classifier."""
import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.4230/OASIcs.DX.2024.18"
PDF_SHA = "7778c631178219937dc28b7239405f73ce90966a4224712985c6ef216ba2a99f"
PDF_BYTES = 17698095
PINS = {
    "benchmarks/frontier_kozovsky_dual_three_phase.py":
        "315a85b43972189cc78df502af29aea1cedf7bcda6adb2b4188a53ec9b416ce5",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
# Table 4 order: exact turn including normal / excluding normal,
# fault phase including normal / excluding normal, each Z-score and min-max.
COLS = (
    ("exact_turn_including_normal", "zscore"), ("exact_turn_including_normal", "minmax"),
    ("exact_turn_excluding_normal", "zscore"), ("exact_turn_excluding_normal", "minmax"),
    ("phase_including_normal", "zscore"), ("phase_including_normal", "minmax"),
    ("phase_excluding_normal", "zscore"), ("phase_excluding_normal", "minmax"),
)
TABLE = {
    "sim_sim": {
        "RF": (.874,.876,.905,.905,.949,.948,.985,.984),
        "kNN": (.872,.854,.936,.924,.908,.903,.979,.976),
        "DT": (.834,.839,.859,.860,.923,.924,.968,.967),
        "MLP": (.975,.944,.995,.999,.983,.970,.999,.998),
    },
    "meas_meas": {
        "RF": (.919,.919,.910,.910,.998,.998,.999,.999),
        "kNN": (.920,.910,.912,.900,.998,.996,.999,.999),
        "DT": (.881,.881,.871,.872,.991,.991,.996,.996),
        "MLP": (.984,.973,.973,.969,.996,.998,.998,.998),
    },
    "sim_meas": {
        "RF": (.429,.427,.478,.488,.834,.832,.982,.982),
        "kNN": (.451,.446,.505,.502,.809,.800,.952,.945),
        "DT": (.365,.367,.422,.416,.823,.826,.932,.933),
        "MLP": (.435,.333,.455,.448,.850,.854,.963,.976),
    },
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked source paper required")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("exact paper digest differs")
    for f,h in PINS.items():
        q = ROOT/f
        if q.resolve() != q or sha(q.read_bytes()) != h:
            raise ValueError("reviewed dependency differs")


def scope_table():
    if tuple(TABLE) != ("sim_sim", "meas_meas", "sim_meas") or any(
        tuple(q) != ("RF", "kNN", "DT", "MLP") or any(
            len(v) != 8 or any(not math.isfinite(x) or not 0 <= x <= 1 for x in v)
            for v in q.values()) for q in TABLE.values()
    ):
        raise ValueError("Table4 fixed inventory differs")
    rows = []
    for model in TABLE["sim_meas"]:
        for i,(target,norm) in enumerate(COLS):
            ss, mm, sm = (TABLE[setting][model][i] for setting in TABLE)
            rows.append(dict(model=model, target=target, normalization=norm,
                             sim_sim=ss, meas_meas=mm, sim_meas=sm,
                             sim_sim_minus_sim_meas_pp=100*(ss-sm),
                             meas_meas_minus_sim_meas_pp=100*(mm-sm)))
    ranges = {}
    for target,_ in COLS[::2]:
        selected = [q for q in rows if q["target"] == target]
        ranges[target] = {k:[min(q[k] for q in selected),max(q[k] for q in selected)]
                          for k in ("sim_meas","sim_sim_minus_sim_meas_pp",
                                    "meas_meas_minus_sim_meas_pp")}
    return rows,ranges


def serial_schedule(count, service_ms, trigger_ms=10):
    """Finite deterministic hypothetical single non-overlapping server; no real queue claim."""
    if type(count) is not int or count <= 0 or count > 10000 or service_ms not in (18,22):
        raise ValueError("unreviewed service witness")
    if trigger_ms != 10:
        raise ValueError("source trigger interval is ten ms")
    finish = 0
    maximum_wait = 0
    for k in range(count):
        arrival = k*trigger_ms
        start = max(arrival,finish)
        maximum_wait = max(maximum_wait,start-arrival)
        finish = start+service_ms
    if finish != count*service_ms or maximum_wait != (count-1)*(service_ms-trigger_ms):
        raise ValueError("serial schedule differs from closed form")
    return dict(trigger_count=count, trigger_ms=trigger_ms, service_ms=service_ms,
                trigger_Hz=1000/trigger_ms, service_capacity_Hz=1000/service_ms,
                utilization=service_ms/trigger_ms, hypothetical_final_finish_ms=finish,
                hypothetical_last_wait_ms=maximum_wait,
                hypothetical_last_completion_latency_ms=maximum_wait+service_ms)


def replay(pdf):
    verify_source(pdf)
    rows,ranges = scope_table()
    return dict(doi=DOI, paper_sha256=PDF_SHA, source_pdf_binary_available=True,
                source_data_available=False, source_dataset_api_rate_limited=True,
                previous_two_healthy_record_replay_not_repeated=True,
                runtime_pins=PINS, runner_sha256=sha(Path(__file__).read_bytes()),
                table4_cells=96, rows=rows, ranges=ranges,
                test_fraction_reported=.30, cv_reported=5,
                table4_partition_manifest_available=False, class_support_counts_available=False,
                algorithm2_threshold_uses_measured_normal=True,
                algorithm2_ae_validation_uses_measured_normal=True,
                algorithm3_uses_simulation_scaler=True,
                actual_normal_threshold_test_overlap_verified=False,
                actual_leakage_occurrence_verified=False,
                figure7_normal_accuracy_reported=1.0, figure7_independent_test_verified=False,
                classifier_trained=False, native_replayed=False, independent_hardware=False,
                original_numerical_acceptance=False, source_trigger_samples=100,
                source_sampling_Hz=10000, source_ae_prediction_ms=18,
                source_rf_prediction_ms=4, actual_queue_or_parallelism_verified=False,
                serial_hypotheses=[serial_schedule(100,s) for s in (18,22)])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(replay(a.pdf), sort_keys=True, indent=2, allow_nan=False)
               + "\n").encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size != len(raw)
                        or stream.read(len(raw)+1) != raw):
                    raise ValueError("exact existing result differs")
            return
        name = ".kozovsky-scope-stage-" + secrets.token_hex(16)
        stage = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                        0o600, dir_fd=fd)
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
