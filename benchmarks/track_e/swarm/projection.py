"""Read-only, run-scoped projection from the four native evidence layouts."""
import base64
import copy
import gzip
import hashlib
import json
import re

import numpy as np
from catalog import MAIN, METRICS, PAPERS, STATUS, case_label, pair_key


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def pack(data):
    return base64.b64encode(gzip.compress(data, compresslevel=3, mtime=0)).decode("ascii")


def safe(directory, name):
    require(isinstance(name, str) and name not in (".", "..") and
            re.fullmatch(r"[a-zA-Z0-9_.-]+", name), f"invalid path {name!r}")
    path = directory/name
    require(path.is_file() and not path.is_symlink(), "missing or linked "+name)
    return path


def ledger(folder, digest):
    require(re.fullmatch("[0-9a-f]{64}", digest), "invalid ledger digest")
    path = safe(folder/"ledger", digest+".json")
    # OEAL writes canonical(record) + LF, and names the file after the former.
    with path.open("rb") as f:
        remaining = path.stat().st_size-1
        h = hashlib.sha256()
        while remaining > 0:
            chunk = f.read(min(remaining, 1 << 20))
            require(chunk, "truncated record")
            remaining -= len(chunk)
            h.update(chunk)
        require(f.read() == b"\n" and h.hexdigest() == digest, "ledger content mismatch")
    return digest


def raw_trace(path, trace, include):
    require(sha(path) == trace["csv_sha256"], "CSV hash mismatch")
    with path.open("rb") as f:
        header = f.readline().decode("utf-8").rstrip().split(",")
        rows = np.loadtxt(f, delimiter=",", ndmin=2)
    require(header == trace["columns"] and len(set(header)) == len(header)
            and header[0] == "time_s" and len(trace["units"]) == len(header)
            and rows.shape == (trace["rows"], len(header)) and np.isfinite(rows).all()
            and np.all(np.diff(rows[:, 0]) > 0), f"invalid stream {path.name}")
    details = trace | dict(first_s=float(rows[0, 0]), last_s=float(rows[-1, 0]),
                           bytes=path.stat().st_size)
    if include:
        details["data"] = pack(path.read_bytes())
    return details, rows


def graph_for(view, traces, times):
    """Keep only actual edges and recorded columns of the selected run."""
    signals = {}
    inactive = []
    seen_signals = set()
    for sig in view["signals"]:
        stream = sig["run"]
        if stream not in traces:
            continue
        require(sig["id"] == stream+"."+sig["label"] and sig["id"] not in seen_signals,
                "duplicate or unmatched signal")
        seen_signals.add(sig["id"])
        if sig["status"] != "recorded":
            require(sig["column"] is None and sig["epoch"] == "not_recorded"
                    and sig["node_id"] == "observer" and stream.endswith("_cta"),
                    "unknown recording status")
            inactive.append(sig)
            continue
        name = sig["column"]
        require(sig["label"] == name and sig["epoch"] != "not_recorded"
                and not (stream.endswith("_cta") and sig["node_id"] == "observer"),
                "wrong recording status or column")
        raw = traces[stream]
        col = raw["columns"].index(name)
        require(sig["id"] not in signals and raw["units"][col] == sig["unit"],
                "unmatched signal id or unit")
        signals[sig["id"]] = sig | dict(index=col, epoch=times.get(name, sig["epoch"]))
    keys = {v["node_id"] for v in signals.values()}
    for key, trace in traces.items():
        mapped = {s["label"] for s in [*signals.values(), *inactive] if s["run"] == key}
        require(set(trace["columns"]) == mapped, "unmapped signals "+key)
    edges = []
    seen_edges = set()
    for edge in view["edges"]:
        if edge["signal"].split(".", 1)[0] in traces:
            require(edge["signal"] in signals, "edge points to missing signal")
        if edge["signal"] in signals:
            sig = signals[edge["signal"]]
            ref = (edge["signal"], edge["target"])
            require(sig["node_id"] == edge["source"] and edge["unit"] == sig["unit"]
                    and ref not in seen_edges,
                    "edge and source differ")
            seen_edges.add(ref)
            edges.append(edge)
            keys.add(edge["target"])
    nodes = {n["id"]: n for n in view["nodes"]}
    require(len(nodes) == len(view["nodes"]), "duplicate node")
    for key in list(keys):
        p, seen = key, set()
        while p is not None:
            require(p in nodes and p not in seen, "invalid parent")
            keys.add(p)
            seen.add(p)
            p = nodes[p]["parent"]
    selected = []
    for n in nodes.values():
        if n["id"] in keys:
            owned = [k for k in n["signals"] if k in signals]
            require(len(owned) == len(set(owned))
                    and set(owned) == {s for s, v in signals.items() if v["node_id"] == n["id"]},
                    "owner and signal list differ")
            selected.append(n | dict(signals=owned))
    return dict(nodes=selected, signals=signals, edges=edges, inactive=inactive)


def outcome(name, run):
    m = run["metrics"]
    if name == "liu":
        if not m["tail_within_band"]:
            return "tracking_failure"
        if m["voltage_limited_ticks"] or m["current_limited_ticks"]:
            return "recovered_after_clipping"
        return "nominal"
    if name == "wang":
        return run["status"]
    return m["status" if name == "zhang" else "boundary"]


def config(name, key, run, doc):
    if name == "zhang":
        return doc["settings"]["cases"][key]
    if name == "kahsay":
        return dict(protocol=doc["parameters"], instance=run["parameters"])
    s = doc["settings"].copy()
    if name == "liu":
        s["case"] = s.pop("cases")[run["case"]]
        s["controller"] = run["controller"]
    else:
        s["law"] = s.pop("laws")[run["law"]]
        s["command_rpm"] = run["rpm"]
    return s


def fixture(name, inputs):
    """Only the control law or its parameters may change in a selected pair."""
    shared = copy.deepcopy(inputs)
    if name == "zhang":
        del shared["law"], shared["speed_gains"]
    elif name == "liu":
        del shared["controller"]
    elif name == "wang":
        del shared["law"]
    else:
        del shared["instance"]["case"]["mode"]
    return shared


def check_clock(name, stream, times):
    inner = stream.endswith("_inner")
    first = .00005 if name == "wang" and not inner else 0.
    step = .001 if first else .0005 if name == "kahsay" else .00005
    require(np.max(np.abs(times - (first + np.arange(len(times))*step))) < 2e-15,
            "sample clock or epoch differs")
    return step


def wang_scores(run, key, data, counts):
    """Evaluate the selected peer on the identical outer and inner prefix, including guard cases."""
    def column(name, inner=False):
        k = key+"_inner" if inner else key
        idx = run["traces"][k]["columns"].index(name)
        return data[k][:counts[int(inner)]["rows"], idx]

    def rms(x):
        return float(np.sqrt(np.mean(x*x)))

    speed = column("motor_actual_rad_s")
    true_angle = (column("motor_angle_rad", True)
                  - run["inputs"]["joint"]["ratio"]*column("load_angle_rad", True))
    return dict(
        rms_ref_speed_error_rad_s=rms(column("ref_rad_s")-speed),
        rms_true_e_rad=rms(true_angle),
        peak_abs_feedback_error_rad_s=float(np.max(abs(column("speed_feedback_rad_s")-speed))),
        current_limited_ticks=int(np.sum(column("current_limited", True))),
        voltage_limited_ticks=int(np.sum(column("voltage_limited", True))))


def paired_metrics(name, cases, data):
    for key, run in cases.items():
        peer = run["pair"]
        checks = run["matched"]
        full = all(c["full_horizon"] for c in checks)
        if name == "wang":
            mine, theirs = (wang_scores(cases[k], k, data, checks) for k in (key, peer))
            for k, fields in ((key, mine), (peer, theirs)):
                if full or key == k:
                    for field, value in fields.items():
                        require(np.isclose(cases[k]["metrics"][field], value, atol=1e-12,
                                           rtol=1e-12), "Wang projection metric drift")
            native = run["native_pi_comparison"]
            if peer == native["reference"]:
                require(np.isclose(native["reference_rms_rad_s"],
                                   theirs["rms_ref_speed_error_rad_s"], atol=1e-12, rtol=1e-12)
                        and native["common_outer_ticks"] == checks[0]["rows"],
                        "PI prefix mismatch")
        else:
            fields = PAPERS[name]["metric_order"]+["current_limited_ticks", "voltage_limited_ticks"]
            mine, theirs = ({f: cases[k]["metrics"][f] for f in fields} for k in (key, peer))
        run["comparison"] = dict(reference=peer, full_horizon=full, selected=mine,
                                 comparator=theirs)


def matched(name, cases, data):
    required = {"zhang": ["reference_rad_s", "load_nm"],
                "liu": ["ref_rad", "ref_rad_s", "ref_rad_s2", "load_nm"],
                "wang": ["command_rad_s", "ref_rad_s"],
                "kahsay": ["reference_rad_s", "load_nm"]}[name]
    for key, run in cases.items():
        peer = run["pair"]
        require(peer != key and peer in cases, "invalid comparator")
        shared = fixture(name, run["inputs"])
        require(shared == fixture(name, cases[peer]["inputs"]), "mismatched fixture")
        encoded = json.dumps(shared, sort_keys=True, separators=(",", ":"), allow_nan=False)
        run["common_inputs_sha256"] = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        checks = []
        for inner in (False, True) if name == "wang" else (False,):
            suffix = "_inner" if inner else ""
            signals = ["load_nm"] if inner else required
            first, second = data[key+suffix], data[peer+suffix]
            count = min(len(first), len(second))
            if len(first) != len(second):
                require(name == "wang" and "observer_guard" in (
                    run["outcome"], cases[peer]["outcome"]), "unmatched experiment windows")
            for col in ["time_s", *signals]:
                x = run["traces"][key+suffix]["columns"].index(col)
                y = cases[peer]["traces"][peer+suffix]["columns"].index(col)
                require(np.array_equal(first[:count, x], second[:count, y]),
                        f"{key} and {peer} disagree on {col}")
            checks.append(dict(columns=["time_s", *signals], rows=count,
                               full_horizon=len(first) == len(second)))
        run["matched"] = checks


def joined(doc):
    parts = doc["partitions"]
    require(set(parts) == {"normal", "stress"} and doc["base"] == MAIN
            and doc["doi"] == PAPERS["zhang"]["doi"]
            and doc["scientific_acceptance"] == "not_evaluated"
            and doc["evidence_level"] == "model_simulated", "wrong Zhang partitions")
    base = parts["normal"]
    all_runs, settings = {}, {}
    for part, d in parts.items():
        require(d["partition"] == part and len(d["runs"]) == 6
                and all(d[k] == base[k] for k in (
                    "doi", "timing", "epochs", "source_pin", "scope", "scientific_acceptance",
                    "evidence_level")) and not set(d["runs"]) & set(all_runs)
                and set(d["runs"]) == set(d["settings"]["cases"]), "invalid partition")
        all_runs.update({key: run | dict(partition=part, view=d["view"],
                                        ledger_object_sha256=d["ledger_object_sha256"])
                         for key, run in d["runs"].items()})
        settings.update(d["settings"]["cases"])
    return base | dict(runs=all_runs, settings=base["settings"] | dict(cases=settings),
                       raw_sha256={k: d["raw_sha256"] for k, d in parts.items()})


def project(name, root, *, include=True):
    """root contains zhang/, liu/, wang/, kahsay/. Never follows supplied file paths."""
    paper = PAPERS[name]
    folder = root/name
    result = folder/paper["path"]
    require(result.is_file() and not result.is_symlink(), f"missing {result.name}")
    doc = json.loads(result.read_bytes())
    if name == "zhang":
        doc = joined(doc)
    base = {"zhang": "source_pin", "liu": "source_pin", "wang": "synthetic_pin"}
    pin = doc[base[name]]["base"] if name in base else doc["main"]
    require(doc["doi"] == paper["doi"] and pin == MAIN
            and doc["evidence_level"] == "model_simulated"
            and doc["scientific_acceptance"] == "not_evaluated", "source or scope mismatch")
    cases = doc["scenarios"] if name == "wang" else doc["runs"]
    display, arrays = {}, {}
    common = (ledger(folder, doc["ledger_object_sha256"])
              if name not in ("kahsay", "zhang") else None)
    partitions = {}
    times = {key: doc["timing"][k] for key, k in doc.get("epochs", {}).items()}
    if name == "kahsay":
        times.update(dict.fromkeys(
            ["vd_v", "vq_v", "current_limited", "voltage_limited"],
            "50 µs current command at t, displayed every 500 µs. Last command at endpoint."))
        times.update(dict.fromkeys(
            ["alpha_v", "beta_v"],
            "Stationary hold issued at t−50 µs, retained at endpoint. Display stride 10."))
    for key, run in cases.items():
        collection = ""
        directory = result.parent
        digest = common
        if name == "zhang":
            part = run["partition"]
            collection = part+"/"
            directory = folder/part/"zhang"
            if part not in partitions:
                partitions[part] = ledger(folder/part, run["ledger_object_sha256"])
            digest = partitions[part]
        keys = run["streams"] if name == "wang" else [key]
        traces = {}
        for stream in keys:
            item = doc["runs"][stream]["trace"]
            require(stream not in arrays and item["csv"] == stream+".csv", "unsafe stream ID")
            file = safe(directory, item["csv"])
            traces[stream], arrays[stream] = raw_trace(file, item, include)
            traces[stream]["period_s"] = check_clock(name, stream, arrays[stream][:, 0])
        view = doc["view"] if name == "liu" else run["view"]
        graph = graph_for(view, traces, times)
        status = outcome(name, run)
        require(status in STATUS and all(x in run["metrics"] for x in paper["metric_order"]),
                "unknown metric or outcome")
        case = dict(label=case_label(name, key, run), outcome=status, badge=STATUS[status],
                    inputs=config(name, key, run, doc), pair=pair_key(name, key, run),
                    metrics=run["metrics"], traces=traces, graph=graph,
                    collection=collection,
                    ledger=digest or ledger(folder, run["ledger_object_sha256"]))
        if name == "kahsay":
            inner = run["inner"]
            inner_path = safe(result.parent, inner["npz"])
            require(inner["npz"] == key+".npz" and sha(inner_path) == inner["sha256"],
                    "inner archive changed")
            with np.load(inner_path, allow_pickle=False) as archive:
                signals = archive["samples"]
            require(signals.shape == (inner["rows"], len(inner["columns"]))
                    and np.isfinite(signals).all()
                    and np.array_equal(signals[::10], arrays[key][:, :signals.shape[1]]),
                    "nested clocks disagree")
            case.update(inner=inner)
        if name == "wang":
            case["native_pi_comparison"] = run["comparison"]
        for extra in ("endpoint", "terminal", "checks"):
            if extra in run:
                case[extra] = run[extra]
        display[key] = case
    require(set(arrays) == set(doc["runs"]) and paper["first"] in display, "selection mismatch")
    matched(name, display, arrays)
    paired_metrics(name, display, arrays)
    return dict(name=name, pin=MAIN, paper=paper, cases=display, metrics=METRICS,
                result_sha256=sha(result), result_gzip=pack(result.read_bytes()) if include else "",
                rows=sum(len(x) for x in arrays.values()), scope=doc["scope"],
                extra_current_rows=sum(r.get("inner", {}).get("rows", 0) for r in display.values()),
                raw_sha256=doc.get("raw_sha256"), template_version=1)
