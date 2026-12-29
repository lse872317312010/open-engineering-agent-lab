"""Build self-contained read-only Model View pages, after checking OEAL ledger projections."""
import argparse
import gc
import hashlib
import html
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from catalog import HERE, MAIN, PAPERS, PROJECT, REPO
from projection import project, require, sha
from source_view import attach_sources

from benchmarks.track_e import evidence
from oeal.ir import document_hash
from oeal.paper_source import read_json

FROZEN = {
    "zhang": ("adapter_sha256", ["run.py", "drive.py", "zhang_view.py", "assess.py"]),
    "wang": ("extension_sha256", ["run.py", "wang_loop.py", "wang_checks.py",
                                   "test_closed_wang.py"]),
    "liu": ("scripts_sha256", ["liu_loop.py", "run.py"]),
    "kahsay": ("host_sha256", ["run.py", "kahsay_loop.py", "kahsay_checks.py"]),
}
COUNTS = {"zhang": (12, 144012, 0), "liu": (9, 63000, 0), "wang": (9, 51327, 0),
          "kahsay": (15, 90015, 900015)}


def check_sources(name, doc):
    key, paths = FROZEN[name]
    expected = {p: sha(HERE/name/"closed"/p) for p in paths}
    actual = doc if name == "kahsay" else doc.get("synthetic_pin", doc.get("source_pin"))
    require(actual[key] == expected, "different adapter implementation "+name)
    if name == "liu":
        require(sha(PROJECT/"src/oeal/trajectories.py") == actual["trajectory_sha256"],
                "different reference trajectory implementation")
    elif name == "wang":
        for p in ["round2_diagnostics.py", "evidence.py", "wang.py"]:
            require(sha(PROJECT/"benchmarks/track_e"/p) == actual["hashes"][p],
                    "different Wang source")


def verify(root, name):
    """Reconstruct native projections, never set evidence-level or admission flags via the UI."""
    folder = root/name
    require(not folder.is_symlink(), "linked experiment")
    result = read_json(folder/PAPERS[name]["path"])
    if name == "zhang":
        evidence._contents(folder, {"result.json", "normal", "stress"})
        for part in ("normal", "stress"):
            data = result["partitions"][part]
            check_sources(name, data)
            evidence.verify_bundle(folder/part)
            trusted = read_json(folder/part/"zhang"/"result.json")
            require(document_hash(trusted) == document_hash(data), "combined projection changed")
    elif name == "wang":
        check_sources(name, result)
        evidence._contents(folder, {"summary.json", "ledger", "wang"})
        summary = read_json(folder/"summary.json")
        digest = summary["ledger_object_sha256"]
        require(isinstance(digest, str) and len(digest) == 64
                and all(ch in "0123456789abcdef" for ch in digest), "invalid digest")
        evidence._contents(folder/"ledger", {digest+".json"})
        record = read_json(folder/"ledger"/(digest+".json"))
        native = evidence.project(folder, record, verify=True)
        require(all(summary[k] == v for k, v in native.items())
                and summary["raw_sha256"] == record["raw_sha256"]
                and summary["doi"] == PAPERS[name]["doi"] and summary["base"] == MAIN,
                "wrong Wang identity")
        for key, scenario in result["scenarios"].items():
            require(all(scenario[k] == v for k, v in summary["scenarios"][key].items()),
                    "Wang summary changed")
    elif name == "liu":
        check_sources(name, result)
        evidence.verify_bundle(folder)
        require(read_json(folder/"manifest.json")["source_pin"] == result["source_pin"],
                "different Liu implementation")
    else:
        check_sources(name, result)
        subprocess.run([sys.executable, str(HERE/name/"closed"/"run.py"), "--output",
                        str(folder.resolve()), "--verify"], check=True, stdout=subprocess.PIPE)


def encode(data):
    return json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":"))


def single(data):
    template = (HERE/"template.html").read_text(encoding="utf-8")
    logic = (HERE/"viewer.js").read_text(encoding="utf-8")
    require("</script" not in logic.lower(), "unexpected script terminator")
    title = html.escape(data["paper"]["title"])
    safe = encode(data).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    view = template.replace("__TITLE__", title).replace("__LOGIC__", logic)
    return view.replace("__DATA__", safe)


def shorten(data, payload):
    name = data["name"]
    p = data["paper"]
    cases = {}
    for key, case in data["cases"].items():
        folder = "evidence/"+name+"/"+case["collection"]
        raw = folder if name == "kahsay" else folder+name+"/"
        files = []
        for trace in case["traces"].values():
            files.append(dict(path=raw+trace["csv"], sha256=trace["csv_sha256"],
                              rows=trace["rows"], period_s=trace["period_s"],
                              first_s=trace["first_s"], last_s=trace["last_s"]))
        if "inner" in case:
            f = case["inner"]
            files.append(dict(path=raw+f["npz"], sha256=f["sha256"], rows=f["rows"],
                              period_s=50e-6, array="samples"))
        digest = case["ledger"]
        cases[key] = dict(
            label=case["label"], comparator=case["pair"], matched=case["matched"],
            common_inputs_sha256=case["common_inputs_sha256"],
            limit_outcome=case["outcome"], metrics=case["metrics"], raw=files,
            ledger_object_sha256=digest, ledger=folder+"ledger/"+digest+".json")
        if "comparison" in case:
            cases[key]["comparison"] = case["comparison"]
    require((len(cases), data["rows"], data["extra_current_rows"]) == COUNTS[name],
            "incomplete experiment matrix")
    src = HERE/name/"closed"/"run.py"
    return dict(
        name=name, doi=p["doi"], source=p["url"], sources_and_assumptions=p["source"],
        evidence_level="model_simulated", scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked_experimental_binding_only",
        execution="synthetic_sampled_closed_loop", native_plant=True,
        author_reproduction=False, hardware_experiment=False, paper_figure_claims=[],
        conditions=p["assumptions"], limits=p["caveat"], scope=data["scope"],
        timebase=p["clock"], criterion=p["criterion"],
        inputs_and_evidence="evidence/"+name+"/"+p["path"], result_sha256=data["result_sha256"],
        frozen_inputs="reports/"+name+"-inputs.json", inputs_sha256=data["inputs_sha256"],
        raw_sha256=data["raw_sha256"], case_count=len(cases), csv_rows=data["rows"],
        additional_inner_rows=data["extra_current_rows"],
        counts=dict(Counter(r["limit_outcome"] for r in cases.values())),
        cli=src.relative_to(PROJECT).as_posix(),
        report="reports/"+name+".html", report_sha256=hashlib.sha256(payload).hexdigest(),
        runs=cases)


def landing(index):
    n, total, inner = index["case_count"], index["csv_rows"], index["additional_inner_rows"]
    cards = []
    for row in index["papers"].values():
        p = PAPERS[row["name"]]
        cases = row["case_count"]
        traces = row["csv_rows"]
        cards.append(f"""
<article><div>{p['doi']} · {cases} 组</div><h2><a href="{row['name']}.html">{p['title']} ↗</a></h2>
<p>{p['question']}</p><small>{traces:,} 行 CSV · {p['clock']}</small>
<p>{p['caveat']}</p></article>""")
    return f"""<!doctype html><html lang="zh-Hans"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>OEAL · E 组复算</title>
<style>body{{margin:0;background:#f3f4ef;color:#153638;font:16px/1.65 system-ui,sans-serif}}
main{{max-width:1050px;margin:auto;padding:28px 17px}}a{{color:#006a68}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:15px}}
article{{background:white;padding:22px;border:1px solid #cad8d2;border-radius:12px}}
small,article div{{color:#496269;font-size:14px}}h1,h2{{margin:8px 0 12px;line-height:1.3}}
code{{overflow-wrap:anywhere}}header{{background:#123538;color:white;border-radius:10px;
padding:22px 24px;margin-bottom:16px}}p{{margin:10px 0}}</style>
<main><header>OEAL　/　TRACK E　/　NATIVE<h1>闭环控制实验</h1>
{n} 组预计算工况 · {total:,} 行 CSV · {inner:,} 行补充内环记录
<p>选择论文后可从任一波形定位控制器、参数、时间戳和代码。合成条件只支持对应工况的判断，尚无科学验收或真机验证。</p>
</header><section>{''.join(cards)}</section><p><a href="results.json">按 DOI 下载结果索引</a>　
<a href="{REPO}/tree/{MAIN}" rel="noreferrer">OEAL 源码</a>　<code>{MAIN}</code></p></main></html>
"""


def render(root, out, names, check=False):
    require(root.is_dir() and not out.is_symlink(), "wrong directory")
    if not check:
        out.mkdir(parents=True, exist_ok=False)
    outputs = {n+ext for n in names for ext in (".html", "-inputs.json")}
    expected = {"index.html", "results.json", *outputs}
    full_archive = False
    if check:
        if len(names) == 1 and (out/"results.json").is_file():
            manifest = read_json(out/"results.json")
            full_archive = len(manifest["papers"]) > 1
        if full_archive:
            require(not any((out/f).is_symlink() for f in outputs), "linked report")
        else:
            evidence._contents(out, expected)

    def emit(filename, raw):
        path = out/filename
        if check:
            require(sha(path) == hashlib.sha256(raw).hexdigest(), "changed projection "+filename)
        else:
            with path.open("xb") as f:
                f.write(raw)

    papers = {}
    for name in names:
        print("Inspecting", name, file=sys.stderr, flush=True)
        verify(root, name)
        gc.collect()
        data = attach_sources(project(name, root))
        snapshot = dict(
            doi=data["paper"]["doi"], base=MAIN, source=data["paper"]["url"],
            original=data["result_sha256"], synthetic=True, scope=data["scope"],
            assumptions=data["paper"]["assumptions"], clock=data["paper"]["clock"],
            cases={k: x["inputs"] for k, x in data["cases"].items()})
        frozen = (json.dumps(snapshot, indent=2, ensure_ascii=False,
                             allow_nan=False)+"\n").encode("utf-8")
        data["inputs_sha256"] = hashlib.sha256(frozen).hexdigest()
        emit(name+"-inputs.json", frozen)
        payload = single(data).encode("utf-8")
        row = shorten(data, payload)
        papers[row["doi"]] = row
        emit(name+".html", payload)
        del payload, data
        gc.collect()
    result = dict(schema="oeal.track_e.sampled.v1", main=MAIN, repository=REPO, papers=papers)
    for key in ("case_count", "csv_rows", "additional_inner_rows"):
        result[key] = sum(r[key] for r in papers.values())
    if full_archive:
        require(manifest["main"] == MAIN and manifest["papers"][row["doi"]] == row,
                "selected DOI differs from full report")
        print(row["report_sha256"], row["report"])
        return
    emit("index.html", landing(result).encode("utf-8"))
    emit("results.json", (json.dumps(result, indent=2, ensure_ascii=False,
                                     allow_nan=False)+"\n").encode("utf-8"))
    print(sha(out/"results.json"), "results.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--paper", choices=tuple(PAPERS))
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    render(args.evidence, args.output, [args.paper] if args.paper else list(PAPERS), args.verify)
