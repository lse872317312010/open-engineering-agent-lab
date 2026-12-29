"""Verify existing OEAL evidence and render a read-only offline review of the SyRM cases."""

import argparse
import csv
import io
import math
from pathlib import Path

import numpy as np

from benchmarks import hinkkanen_stability as stability
from benchmarks import paper_replay_evidence as archive
from benchmarks import reproduce_hinkkanen as bench
from benchmarks import xiang_dft as xiang
from benchmarks.paper_inventory import inventory
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.ir import canonical, document_hash
from oeal.model_view import _node, _param, _signal
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_queue import candidate_citation
from oeal.paper_source import read_json, verify_source
from oeal.studies import stream


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _ledger(folder, doi=bench.DOI):
    evidence = read_json(folder / "evidence.json")
    identifier = evidence.pop("ledger_object_sha256")
    actual = record_ledger_object(folder / "ledger", evidence, verify_existing=True)
    _require(identifier == actual and evidence["doi"] == doi, "wrong evidence identity")
    _require(evidence["scientific_acceptance"] == "not_evaluated", "invalid scientific scope")
    return {"ledger_object_sha256": identifier, **evidence}


def _table(path, columns, rows):
    expected = io.StringIO(newline="")
    csv.writer(expected).writerows([columns, *rows])
    _require(path.read_bytes() == expected.getvalue().encode(), f"trace mismatch {path.name}")


def _controller(folder, citation, expected):
    """Repeat the independent coefficient and sequential checks before showing a model."""
    source = verify_source(read_json(folder / "source.json"), bench.PAPER_PATH)
    _require(source["citation"] == citation, "wrong queue binding")
    model = read_json(folder / "model.json")
    spec = read_json(folder / "spec.json")
    _require(model == generate_algorithm(spec, source), "different compiled controller")
    target = folder / "confirmation"
    report = read_json(target / "confirmation.json")
    _require(report == expected, "unbound confirmation")
    fresh, witnesses, columns, rows = confirm_generated(model, source, bench.PROFILE)
    _table(target / "independent-cases.csv", witnesses[0], (v.values() for v in witnesses))
    _table(target / "trace.csv", columns, rows)
    for name in ("independent-cases", "trace"):
        fresh[name + "_sha256"] = digest(target / (name + ".csv"))
    key = record_ledger_object(
        target / "ledger", {"algorithm_confirmation": fresh}, verify_existing=True
    )
    _require(report == {**fresh, "ledger_object_sha256": key}, "invalid confirmation")
    return source, model


def _trace(folder, source, model, expected):
    _require(read_json(folder / "source.json") == source, "source mismatch")
    _require(read_json(folder / "model.json") == model, "model mismatch")
    _require(read_json(folder / "spec.json") == model["specification"], "spec mismatch")
    inputs = read_json(folder / "sequence.json")
    fields, rows, receipt = run_generated(model, source, inputs)
    trace = folder / "run/trace.csv"
    _table(trace, fields, rows)
    receipt["trace_sha256"] = digest(trace)
    _require(receipt == expected == read_json(folder / "run/receipt.json"), "receipt mismatch")
    return fields, rows


def _replay(folder, source, model, expected, data):
    fields, rows = _trace(folder, source, model, expected)
    binding = (
        "time_s input.r_d input.r_q input.i_d input.i_q output.cmd_d output.cmd_q "
        "state_before.x_d state_before.x_q state_before.held_d state_before.held_q"
    )
    compared = np.array(rows)[:, [fields.index(name) for name in binding.split()]]
    _require(np.array_equal(compared[:, :9], data[:, :9]), "CLI and plant samples disagree")
    _require(np.max(abs(compared[:, 9:] - data[:, 11:13])) < 1e-9, "stale voltage epoch")


def _streams(folder, evidence, view, *, injection=False):
    """Check the model-view projection, including graph ports, clocks and raw hashes."""
    nodes, signals, data, csv_text = [], [], {}, {}
    for key, model in evidence["models"].items():
        params = [_param(k, v["value"], v["unit"]) for k, v in model["parameters"].items()]
        nodes.append(
            _node(key, None, key, model["source_sha256"], model["state_update"], params, [])
        )
        for eq in model["equations"]:
            label = eq["name"]
            nodes.append(_node(key + "." + label, key, label, eq["anchor"], eq["expr"], [], []))
    for case, info in evidence["streams"].items():
        path = folder / "streams" / (case + ".csv")
        _require(info["csv"] == "streams/" + case + ".csv", "outside stream binding")
        _require(digest(path) == info["csv_sha256"], "altered raw CSV")
        csv_text[case] = path.read_bytes().decode("utf-8")
        reader = csv.reader(io.StringIO(csv_text[case]))
        columns = next(reader)
        samples = np.array(list(reader), dtype=float)
        epoch = info["sample_semantics"]
        reconstructed = stream(columns, samples, epoch)
        if injection:
            length = xiang.CASES[case][0]
            clock = np.arange(length) / xiang.FS
        else:
            length = 45 if case in {"no_delay", "old_angle"} else 321
            clock = np.arange(length) * bench.TS
        _require(samples.shape == (length, len(columns)) and info["rows"] == length, "sample count")
        _require(np.array_equal(samples[:, 0], clock), "sample epoch")
        _require(document_hash(reconstructed) == info["raw_sha256"], "wrong signal contents")
        _require(
            columns == info["columns"] and reconstructed["units"] == info["units"], "signal units"
        )
        data[case] = samples
        keys = []
        nodes.append(_node(case, None, case, info["csv"], epoch, [], keys))
        for col, unit in zip(columns, info["units"], strict=True):
            key = case + "." + col
            keys.append(key)
            signals.append(_signal(key, case, col, unit, epoch) | {"column": col, "run": case})
    _require(len({node["id"] for node in nodes}) == len(nodes), "duplicate node")
    _require(
        view["nodes"] == nodes and view["signals"] == signals, "altered view topology or signal"
    )
    return data, csv_text


def _projection(folder, evidence):
    _require(
        evidence["closed_loop_admission"] == evidence["full_paper_admission"] == "blocked",
        "invalid admission",
    )
    expected_status = "component_checks_" + (
        "passed" if all(evidence["checks"].values()) else "failed"
    )
    _require(evidence["status"] == expected_status, "status inconsistent with checks")
    view = read_json(folder / "view.json")
    for key in ("ledger_object_sha256", "settings", "models"):
        _require(view[key] == evidence[key], "unbound view")
    experiment = (
        "streams",
        "runs",
        "checks",
        "blockers",
        "scientific_acceptance",
        "closed_loop_admission",
    )
    _require(view["experiment"] == {k: evidence[k] for k in experiment}, "unbound experiment")
    return view


def verify_injection(folder):
    """Validate all Xiang CLI batches, including their absolute sample offsets."""
    evidence = _ledger(folder, xiang.DOI)
    view = _projection(folder, evidence)
    settings = evidence["settings"]
    _require(set(evidence["streams"]) == set(xiang.CASES), "missing injection case")
    _require(evidence["binding_sha256"] == digest(xiang.__file__), "wrong injection code")
    _require(evidence["replay_binding_sha256"] == digest(archive.__file__), "wrong replay code")
    _require(settings["source_sha256"] == xiang.SHA, "wrong injection note")
    _require(canonical(settings["table2"]) == canonical(xiang.table_audit()), "wrong printed table")
    for module in (xiang.pmsm, xiang.multiphysics):
        _require(
            settings["native_modules_sha256"][module.__name__] == digest(module.__file__),
            "wrong native module",
        )
    data, csv_text = _streams(folder, evidence, view, injection=True)
    src = xiang.source()
    expected_runs = set()
    descriptions = {}
    for case, samples in data.items():
        n = len(samples)
        result = settings["results"][case]
        parts = [f"{case}_{k}" for k in range(0, n, xiang.MAX_TICKS)]
        parts.append(case + "_estimate")
        for key in parts:
            expected_runs.add(key)
            run = evidence["runs"][key]
            ratio = key == parts[-1]
            spec = xiang.specification(src, n, ratio)
            model = generate_algorithm(spec, src)
            descriptions[spec["id"]] = model["description"]
            fields, rows = _trace(folder / key, src, model, run["receipt"])
            if ratio:
                for field, column in (("r_est", "r_ohm"), ("l_est", "l_h")):
                    _require(
                        rows[0][fields.index("output." + field)] == result[column],
                        "wrong impedance",
                    )
            else:
                offset = run["window_start_tick"]
                observed = np.asarray(rows)[:, [fields.index("input.u"), fields.index("input.i")]]
                _require(
                    key == f"{case}_{offset}" and len(rows) == min(n - offset, xiang.MAX_TICKS),
                    "window discontinuity",
                )
                _require(
                    np.array_equal(observed, samples[offset : offset + len(rows), [1, 4]]),
                    "wrong injection epoch",
                )
    _require(
        set(evidence["runs"]) == expected_runs and descriptions == evidence["models"],
        "different injection models or runs",
    )
    return {**evidence, "csv_text": csv_text}


def verify_design(root, design):
    folder = root / f"d{design}"
    evidence = _ledger(folder)
    settings = evidence["settings"]
    queue = root / "queue.json"
    _require(evidence["binding_sha256"] == digest(bench.__file__), "wrong experiment code")
    _require(evidence["replay_binding_sha256"] == digest(archive.__file__), "wrong replay code")
    _require(
        settings["design"] == design and settings["queue_sha256"] == digest(queue),
        "wrong design or queue",
    )
    _require(settings["reference_sha256"] == digest(bench.independent.__file__), "wrong reference")
    _require(
        settings["native_binding_sha256"]
        == digest(Path(bench.__file__).with_name("reproduce_hu_fscd.py")),
        "wrong electrical projection",
    )
    for module in (bench.pmsm, bench.multiphysics, bench.transforms):
        _require(
            settings["native_modules_sha256"][module.__name__] == digest(module.__file__),
            "wrong native module",
        )
    cases = {"nominal", "printed"}
    extra = {"printed_exact"}
    if design == 4:
        cases |= {"half", "double"}
        extra |= {"target", "no_delay", "old_angle"}
    _require(
        set(evidence["runs"]) == cases and set(evidence["streams"]) == cases | extra,
        "missing case or negative",
    )
    view = _projection(folder, evidence)
    data, csv_text = _streams(folder, evidence, view)
    citation = candidate_citation(queue, bench.DOI)
    primary = _controller(folder, citation, settings["confirmation"])
    rounded = _controller(folder / "table", citation, settings["table_confirmation"])
    _require(primary[0] == rounded[0], "different table source")
    _require(
        evidence["models"]
        == {m["description"]["id"]: m["description"] for _, m in (primary, rounded)},
        "unbound model description",
    )
    for name, run in evidence["runs"].items():
        source, model = rounded if name == "printed" else primary
        _replay(folder / name, source, model, run["receipt"], data[name])
    return {**evidence, "csv_text": csv_text}


def _stability(folder):
    record = _ledger(folder)
    path = folder / "poles.csv"
    _require(record["csv_sha256"] == digest(path), "altered pole data")
    _require(
        record["source_sha256"] == digest(stability.__file__)
        and record["design_sha256"] == digest(bench.__file__),
        "wrong stability source",
    )
    cells, worst, errors = {}, 0.0, 0
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            chart, controller = row["figure"], row["design"]
            grid = cells.setdefault(chart, {}).setdefault(controller, [])
            a, b = float(row["radius_state"]), float(row["radius_cubic"])
            _require(
                math.isfinite(a) and math.isfinite(b) and row["stable"] == str(int(a < 1)),
                "invalid pole classification",
            )
            _require(
                float(row["ratio"]) == (len(grid) // 100 + 1) / 20
                and int(row["bandwidth_hz"]) == (len(grid) % 100 + 1) * 5,
                "wrong pole grid",
            )
            grid.append(row["stable"])
            worst = max(worst, abs(a - b))
            errors += int((a < 1) != (b < 1))
    _require(
        set(cells) == set(record["panels"]) == {"2a", "2b", "2c", "2d", "3"}, "incomplete panels"
    )
    for panel, values in cells.items():
        _require(set(values) == {"1", "2", "3", "4"}, "missing design")
        for design, grid in values.items():
            summary = record["panels"][panel][design]
            _require(
                len(grid) == summary["grid_points"] == 5000
                and grid.count("1") == summary["stable_points"],
                "grid count",
            )
            values[design] = "".join(grid)
    _require(
        errors == record["class_disagreements"] and worst == record["worst_radius_difference"],
        "mismatched stability statistics",
    )
    return {**record, "cells": cells}


def render(root, output):
    designs = {f"d{d}": verify_design(root, d) for d in (4, 2)}
    rows, index = inventory()
    data = dict(
        designs=designs,
        stability=_stability(root / "stability"),
        source=bench.PAPER_PATH.read_text(encoding="utf-8"),
    )
    if (root / "xiang").exists():
        data["injection"] = verify_injection(root / "xiang")
    if document_hash(read_json(root / "queue.json")) == index["queue_document_sha256"]:
        data["inventory"] = rows
        data["summary"] = index
    template = Path(__file__).with_name("hinkkanen_report.html").read_text(encoding="utf-8")
    _require(template.count("__REVIEW_JSON__") == 1, "missing data slot")
    payload = canonical(data).replace("<", r"\u003c")
    with output.open("x", encoding="utf-8") as handle:
        handle.write(template.replace("__REVIEW_JSON__", payload))
    print(digest(output), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    render(options.root, options.output)
