"""Verify saved Jiang AB7 records and recompute metrics without replaying any model."""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import tempfile
import zipfile
from pathlib import Path

BASE = "4189811326f10cad50785f13413a60c90e13894a"
DOI = "10.3390/machines13110995"
SIZE = 6182947
ARCHIVE = "2663d50a29b5e8c598e0fbc3f109a9dbe0ac5e1a2ad1f2934a299b1c42b58458"
LEDGER = "3cfb18ccd81fff1a4790c23d444b3a8158b9e23ea13039c62681befcacaf4f9c"
PREFIX = "OEAL-AB7/"
PINS = {
    "SHA256SUMS": "01a7ca9019216fe31179f35a06ce2121552cd3e47ceca452d307bdf10804a472",
    "replay/manifest.json": "e3bc872c70644a601fa09a88e9149e9141fde5735658ab059e6a8614f36d5561",
    "replay/sources.json": "b772c0fe9b7868c89c9130bb5285c8efb51f5c1ff15ead5b7f9d274085a67b73",
    "audit/readings.json": "abe811d37d2df1cfd57e96cf51abd6632edd1939249314fadde3e6853202e99d",
    "source/benchmarks/ab7_jiang.py":
        "479f31e8a2cf7ba235577bb2defa0c501a8b3be69c8e50ef4a7099eea8de19f4",
    "source/benchmarks/jiang_inverse_binding.py":
        "21e4c7b0ad2d5f6018e559fb73b3c87c308d97c5690aed18df20a6e4c6da2c16",
    "source/examples/paper/jiang_inverse_binding.md":
        "cc9872ddfb29a4c0d767c95eafb8711f0e28512755f320706b4d17760ccce06e",
    "source/docs/ab7-source-holdouts.md":
        "f56645a049798200fc61713ac050f843cdcb80a981fbfd3af3fd33411685eea6",
}
LEDGER_PATH = f"replay/Jiang/ledger/{LEDGER}.json"
LEDGER_RAW = "5f2f61f0e96b4ea9988122d0845f4c2f18ffdd9ea0e65641d217fef3a781c6ab"
FS = (1000, 2000, 10000)
MODES = ("standard", "printed", "corrected", "flux")
Q = {1000: 13.3, 2000: 12.5, 10000: 12.0}
CASES = {f"f{fs}_{mode}" for fs in FS for mode in MODES} | {
    "f2000_standard_1284", "f2000_standard_1285",
}
W = 370 / 60 * 22 * math.tau


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(doc):
    return sha(json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def open_archive(path):
    p = Path(path).absolute()
    require(p == p.resolve() and p.is_file() and p.stat().st_size == SIZE, "exact unlinked ZIP")
    with p.open("rb") as f:
        raw = f.read(SIZE + 1)
    require(len(raw) == SIZE and sha(raw) == ARCHIVE, "archive bytes differ")
    z = zipfile.ZipFile(io.BytesIO(raw))
    require(len(z.namelist()) == len(set(z.namelist())), "duplicate members")
    return z


def member(z, path, digest):
    info = z.getinfo(PREFIX + path)
    require(info.file_size <= 6_000_000, "bounded member required")
    raw = z.read(info)
    require(sha(raw) == digest, "member digest differs")
    return raw


def close(a, b):
    return math.isclose(a, b, rel_tol=2e-10, abs_tol=2e-11)


def scored(rows, fs, ref, mode):
    """Check the full stored epoch sequence, including a staged but unapplied command."""
    warm = fs // 50
    err, tracking, comm, linked, frozen = [], [], [], [], []
    samples, peaks, bus = [], [], []
    clips = 0
    split_max = 0.0
    for k, r in enumerate(rows):
        require(all(math.isfinite(v) for v in r.values()), "nonfinite trace")
        require(
            r["k"] == k and close(r["time_s"], k / fs) and close(r["theta_rad"], W * k / fs)
            and r["loaded_from"] == k-1 and r["score"] == int(k >= warm)
            and r["valid_err"] == int(k > 0) and r["ref_q_a"] == ref
            and r["monitor_a"] == 17.0, "sample/issued epoch differs",
        )
        i = complex(r["d_a"], r["q_a"])
        pred = complex(r["pred_d_a"], r["pred_q_a"])
        end = complex(r["next_d_a"], r["next_q_a"])
        issued = complex(r["raw_d_v"], r["raw_q_v"])
        stage = complex(r["stage_alpha_v"], r["stage_beta_v"])
        residual = complex(r["flux_residual_d_a"], r["flux_residual_q_a"])
        cross = complex(r["comm_d_a"], r["comm_q_a"])
        is_clip = abs(issued) > 400 / math.sqrt(3)
        require(r["clip"] == int(is_clip), "command clipping differs")
        require(close(abs(end), r["endpoint_a"]), "endpoint norm differs")
        require(abs(end - complex(r["exact_d_a"], r["exact_q_a"])) <= r["gap_a"] + 2e-14,
                "stored independent-endpoint gap differs")
        require(r["gap_a"] < 1e-7 and r["gap_v"] < 1e-5, "stored parity exceeded")
        if mode != "standard":
            delta = pred - end - residual - (0j if mode == "flux" else cross)
            split_max = max(split_max, abs(delta))
            require(abs(delta) < 1e-10, "stored split differs")
        expected_stage = issued * complex(math.cos(W*(k+1)/fs), math.sin(W*(k+1)/fs))
        expected_stage /= max(1.0, math.sqrt(3) * abs(issued) / 400)
        require(abs(stage - expected_stage) < 1e-8, "stored stage projection differs")
        e = complex(r["err_d_a"], r["err_q_a"])
        if k:
            old = rows[k-1]
            require(
                i == complex(old["next_d_a"], old["next_q_a"])
                and complex(r["held_alpha_v"], r["held_beta_v"])
                == complex(old["stage_alpha_v"], old["stage_beta_v"])
                and r["applied_clip"] == old["clip"]
                and e == complex(old["pred_d_a"], old["pred_q_a"]) - i,
                "previous-word/forecast linkage differs",
            )
        else:
            require(i == complex(0, ref) and e == 0 and r["applied_clip"] == 0,
                    "initial state differs")
        peaks.append(abs(end))
        bus.append(abs(issued)*math.sqrt(3))
        clips += int(is_clip)
        if k >= warm:
            err.append(e)
            tracking.append(i - complex(0, ref))
            samples.append(i)
            old = rows[k-1]
            c = complex(old["comm_d_a"], old["comm_q_a"])
            flux_res = complex(old["flux_residual_d_a"], old["flux_residual_q_a"])
            comm.append(c)
            linked.append(flux_res)
            frozen.append(c+flux_res)
    require(rows and max(peaks[:-1], default=0.0) <= 17, "continued after monitor stop")
    stopped = peaks[-1] > 17
    require(stopped or len(rows) == warm+fs, "missing complete window")
    result = dict(
        status="monitor_stop" if stopped else "complete",
        ticks=len(rows), warm=warm, peak_a=max(peaks), clips=clips,
        applied_clips=sum(r["applied_clip"] for r in rows), raw_bus_v=max(bus),
        gap_a=max(r["gap_a"] for r in rows), gap_v=max(r["gap_v"] for r in rows),
        split_max_a=split_max, window=None,
    )
    if not stopped:
        require(len(err) == fs, "not a full second")
        def rms(x):
            return math.sqrt(math.fsum(v.real*v.real + v.imag*v.imag for v in x)/fs)
        im = complex(math.fsum(v.real for v in samples), math.fsum(v.imag for v in samples))/fs
        result["window"] = dict(
            signed_d_a=math.fsum(v.real for v in err)/fs,
            signed_q_a=math.fsum(v.imag for v in err)/fs,
            forecast_rms_a=rms(err), tracking_rms_a=rms(tracking), commutator_rms_a=rms(comm),
            linked_rms_a=rms(linked), frozen_rms_a=rms(frozen), current_d_a=im.real,
            current_q_a=im.imag, max_drift_a=max(abs(v-im) for v in samples),
        )
    return result


def audit(path):
    with open_archive(path) as z:
        assets = {k: member(z, k, v) for k, v in PINS.items()}
        sums = {p: h for h, p in (line.split("  ", 1) for line in
                                assets["SHA256SUMS"].decode().splitlines())}
        require(all(sums[k] == v for k, v in PINS.items() if k != "SHA256SUMS"),
                "manifest pins differ")
        require(sums[LEDGER_PATH] == LEDGER_RAW, "ledger byte pin differs")
        record = json.loads(member(z, LEDGER_PATH, LEDGER_RAW))
        manifest = json.loads(assets["replay/manifest.json"])
        require(manifest[1] == dict(name="Jiang", doi=DOI, ledger=LEDGER, traces=14),
                "paper identity differs")
        require(canonical(record) == LEDGER and record["base"] == BASE and record["doi"] == DOI
                and record["name"] == "Jiang" and record["scope"] == "conditional_fixed_speed"
                and record["paper"] == "unresolved" and record["hardware"] == "not_run"
                and record["closed_loop_admission"] == "blocked", "ledger identity/scope")
        inventory = json.loads(assets["replay/sources.json"])
        require(record["sources"] == inventory, "original source inventory differs")
        for k, v in PINS.items():
            if k.startswith("source/"):
                require(inventory[k.removeprefix("source/")] == v, "producer source mismatch")
        metrics, files = record["metrics"], record["files"]
        require(set(metrics["cases"]) == CASES and set(files) == {x+".csv" for x in CASES},
                "case inventory differs")
        read = json.loads(assets["audit/readings.json"])
        q_values = {}
        for fs in FS:
            q = read[f"q_{fs}"]
            computed = (q["origin"]-q["y"])*q["a_per_pixel"]
            require(close(computed, q["reading_a"]) and abs(computed-Q[fs]) < 0.02,
                    "archived source readout differs")
            q_values[str(fs)] = {"archive_display_reference_a": computed,
                                 "archive_hypothesis_band_a": [Q[fs]-.5, Q[fs]+.5]}
        cases = {}
        for key in sorted(CASES):
            previous = metrics["cases"][key]
            fs, mode, ref = previous["fs_hz"], previous["mode"], previous["ref_q_a"]
            meta = files[key+".csv"]
            rel = f"replay/Jiang/{key}.csv"
            require(sums[rel] == meta["sha256"], "trace digest differs")
            csv_bytes = member(z, rel, meta["sha256"])
            reader = csv.reader(io.StringIO(csv_bytes.decode()))
            columns = next(reader)
            require(columns == meta["columns"] and len(set(columns)) == len(columns), "columns")
            rows = [dict(zip(columns, map(float, row), strict=True)) for row in reader]
            require(len(rows) == meta["rows"], "row count")
            result = scored(rows, fs, ref, mode)
            for field, value in result.items():
                if field == "split_max_a":
                    continue
                if field == "window":
                    require((value is None) == (previous[field] is None), "window censoring")
                    if value is not None:
                        require(all(close(x, previous[field][k]) for k, x in value.items()),
                                "archived full-window metrics differ")
                else:
                    require(close(value, previous[field]) if isinstance(value, float)
                            else value == previous[field], "archived summary differs")
            result.update(fs_hz=fs, mode=mode, reference_q_a=ref, trace_sha256=meta["sha256"],
                          archived_spec_sha256=previous["spec"], archived_radius=previous["radius"])
            if result["window"]:
                lo, hi = q_values[str(fs)]["archive_hypothesis_band_a"]
                result["mean_q_within_reference_hypothesis"] = (
                    lo <= result["window"]["current_q_a"] <= hi
                )
            else:
                result["mean_q_within_reference_hypothesis"] = None
            cases[key] = result
        require(sum(v["ticks"] for v in cases.values()) == 54070, "total rows")
        return dict(
            schema="oeal.jiang-ab7-archived-diagnostic/1", doi=DOI, producer_base=BASE,
            archive_sha256=ARCHIVE, ledger_sha256=LEDGER, ledger_raw_sha256=LEDGER_RAW,
            runner_sha256=sha(Path(__file__).read_bytes()), source_pins=PINS,
            source_scope=("archived prior Fig11(b) reference transcription; "
                          "no fresh PDF verification"),
            source_reference=q_values, native_scope="archived conditional fixed-speed records only",
            scope_limits=["not raw author current", "reference band is not measured current band",
                          "no author execution, native rerun, publication or hardware acceptance",
                          "400 V bus and 17 A peak monitor conditional; source convention unknown",
                          "Fig12 lower caption CR7.4 vs surrounding prose 10/2kHz unresolved"],
            original_bands=metrics["bands"], original_boundary=metrics["standard_2k"],
            cases=cases, total_rows=54070,
        )


def write_exclusive(path, result):
    p = Path(path).absolute()
    require(p == p.resolve() and p.parent.is_dir() and not p.exists(), "fresh output required")
    target = json.dumps(result, indent=2, sort_keys=True, allow_nan=False).encode()+b"\n"
    with tempfile.NamedTemporaryFile(dir=p.parent, prefix=".jiang-", delete=False) as f:
        temporary = Path(f.name)
        f.write(target)
    try:
        os.link(temporary, p)
    finally:
        temporary.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_exclusive(args.output, audit(args.archive))
