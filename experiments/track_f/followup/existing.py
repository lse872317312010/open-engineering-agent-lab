"""Replay the additional synthetic benchmark present at the second OEAL pin only."""

import json
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from experiments.track_f.audit import BASE, ROOT, check_checkout, numeric_csv, sha
from experiments.track_f.followup.audit import HERE, load_profile
from experiments.track_f.report import _chart
from experiments.track_f_checkout import SOURCES
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

CASES = {
    "mpc": ("closed_loop.csv", 250, ["wrobel"]),
    "magnetic": ("map.csv", 60, ["yan"]),
    "heat": ("heat.csv", 300, ["thermal", "sheng"]),
}
# Display only existing raw columns. Static curves are split by mechanical speed.
PLOTS = {
    "mpc": [
        ("旧状态与目标", "time_s", ["old_w1_pu", "old_w2_pu", "target_pu"]),
        ("执行量与第二步计划", "time_s", ["applied_pu", "second_pu"]),
        ("更新前负载与融合值", "time_s", ["load_pu", "fused_load_pu"]),
        ("下一拍轴扭矩", "next_time_s", ["pred1_shaft_pu", "post_shaft_pu"]),
        ("每拍可行候选数", "time_s", ["feasible_pairs"]),
        ("整段预测与旧态余量", "time_s", ["predicted_margin_pu", "old_margin_pu"]),
        ("实际到达余量", "next_time_s", ["attained_margin_pu"]),
        ("更新后负载估计", "next_time_s",
         ["same_post_load_pu", "stale_post_load_pu", "fused_post_load_pu"]),
    ],
    "magnetic": [
        ("稳态电压与上限", "radius_a", ["voltage_v", "limit_v"]),
        ("电压余量", "radius_a", ["margin_v"]),
        ("最优电流", "radius_a", ["id_a", "iq_a"]),
        ("静态转矩", "radius_a", ["torque_nm"]),
        ("机械转速与边界", "radius_a", ["omega_rad_s", "base_speed_rad_s"]),
        ("不同转速约定", "radius_a", ["voltage_v", "wrong_speed_voltage_v"]),
    ],
    "heat": [
        ("结温", "next_time_s", ["native_next_junction_c", "tnn_next_junction_c",
                               "oltem_next_junction_c"]),
        ("绕组温度", "next_time_s", ["native_next_winding_c", "tnn_next_winding_c",
                                  "oltem_next_winding_c"]),
        ("初值扰动", "next_time_s", ["perturbed_next_junction_c", "oltem_next_junction_c"]),
        ("热功率", "time_s", ["power_winding_w", "power_core_w", "power_junction_w"]),
        ("Euler 与原生保持差", "next_time_s", ["euler_zoh_gap_k"]),
        ("反例", "next_time_s", ["wrong_sign_error_k", "wrong_boundary_error_k"]),
    ],
}


def _hashes(directory):
    return {p.relative_to(directory).as_posix(): sha(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}


def _check(key, data, report):
    name, length, _ = CASES[key]
    columns, rows = numeric_csv(data/name)
    if (len(rows) != length or set(columns) != set(report["units"])
            or not report["time_semantics"] or not report["checks"]
            or not all(v is True for v in report["checks"].values())):
        raise ValueError("supplemental trace contract")
    for _, coord, names in PLOTS[key]:
        if coord not in columns or len({report["units"][c] for c in names}) != 1:
            raise ValueError("supplemental plot contract")
    if key == "magnetic":
        np.testing.assert_array_equal(rows[:, columns.index("radius_a")],
                                      np.repeat(np.arange(1, 21), 3))
        np.testing.assert_array_equal(rows[:, columns.index("omega_rad_s")],
                                      np.tile([50, 300, 900], 20))
    else:
        h = .005 if key == "mpc" else .5
        for col, delta in (("time_s", 0), ("next_time_s", 1)):
            np.testing.assert_allclose(rows[:, columns.index(col)], h*(np.arange(length)+delta),
                                       atol=1e-14, rtol=0)
    return {"origin": name, "columns": columns, "units": [report["units"][c] for c in columns],
            "samples": rows.tolist(), "sample_semantics": report["time_semantics"]}


def _render(out, index):
    payload = {}
    for key, entry in index["studies"].items():
        payload[key] = {**entry, "plots": PLOTS[key], "report": read_json(out/entry["report"]),
                        "csvPath": Path(entry["csv"]).name,
                        "csv": (out/entry["csv"]).read_bytes().decode()}
    page = (HERE/"existing.html").read_text(encoding="utf-8")
    text = json.dumps(payload, sort_keys=True, allow_nan=False, ensure_ascii=False,
                      separators=(",", ":")).replace("<", "\\u003c")
    page = (page.replace("<!-- STYLE -->", (HERE/"style.css").read_text())
            .replace("<!-- P6 -->", _chart()).replace("<!-- DATA -->", text))
    (out/"index.html").write_bytes(page.encode())


def _build(root):
    if {p: sha(ROOT/p) for p in SOURCES} != SOURCES:
        raise ValueError("requires the unmodified reviewed benchmark")
    benchmark = import_module("benchmarks.track_f_synthetic")
    if Path(benchmark.__file__).resolve() != ROOT/"benchmarks/track_f_synthetic.py":
        raise ValueError("untrusted benchmark module path")
    root.mkdir()
    ledger = root/"ledger"
    ledger.mkdir()
    ref = root/"reference"
    benchmark.run(ref)
    original = _hashes(ref)
    summary = read_json(ref/"summary.json")
    if (set(original) != {"summary.json", "mechanical.csv", "magnetic.csv"} or
            summary["scope"] != "synthetic-only" or summary["closed_loop_admission"] != "blocked"
            or summary["scientific_acceptance"] != "not_evaluated"):
        raise ValueError("unexpected benchmark scope")
    index = {"schema": "oeal.track-f-existing/1", "base_commit": BASE,
             "reference": original, "sources": SOURCES, "studies": {}, "by_doi": {}}
    for key, (name, count, bindings) in CASES.items():
        data = root/key
        data.mkdir()
        module = import_module(f"experiments.track_f.followup.legacy_{key}")
        report = module.audit(benchmark, ref, data)
        stream = _check(key, data, report)
        dois = [load_profile(k)[0]["doi"] for k in bindings]
        record = {
            "schema": "oeal.track-f-existing-record/1", "base_commit": BASE, "key": key,
            "doi_references": dois, "scope": "existing synthetic benchmark only",
            "evidence_level": "model_simulated", "scientific_acceptance": "not_evaluated",
            "closed_loop_admission": "blocked", "sources": SOURCES, "original": original,
            "audit_module_sha256": sha(Path(module.__file__)), "files": _hashes(data),
            "stream": stream, "raw_sha256": document_hash(stream), "audit": report,
        }
        digest = record_ledger_object(ledger, record)
        entry = {"ledger_object_sha256": digest, "ledger": f"ledger/{digest}.json",
                 "report": f"{key}/result.json", "samples": count,
                 "csv": f"{key}/{name}", "trace_sha256": sha(data/name)}
        _write_json(root/entry["report"], {k: v for k, v in record.items() if k != "stream"}
                    | {"ledger_object_sha256": digest})
        index["studies"][key] = entry
        for doi in dois:
            index["by_doi"][doi] = key
    if _hashes(ref) != original:
        raise ValueError("upstream files changed")
    _write_json(root/"index.json", index)
    _render(root, index)
    return index


def attach(root, verify):
    out = root/"existing"
    if not check_checkout()["synthetic_benchmark"]:
        if out.exists():
            raise ValueError("unexpected benchmark on the original pin")
        return None
    if verify:
        with TemporaryDirectory() as directory:
            scratch = Path(directory)/"existing"
            index = _build(scratch)
            if _hashes(scratch) != _hashes(out):
                raise ValueError("existing benchmark replay changed")
    else:
        index = _build(out)
    return {"index_sha256": sha(out/"index.json"), "by_doi": {
        doi: index["studies"][group] for doi, group in index["by_doi"].items()}}
