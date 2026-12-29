"""Fixed paper-specific interventions. No admission to the OEAL profile registry."""

import platform
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

import numpy as np

from benchmarks.track_e import evidence
from benchmarks.track_e.swarm import checkout
from experiments.track_e_crosschecks import archive
from experiments.track_e_joint import study as parent
from experiments.track_e_joint.drive import require
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json

from . import kahsay, liu, view, wang, zhang

BASE = "4189811326f10cad50785f13413a60c90e13894a"
HERE = Path(__file__).absolute().parent
PAPERS = dict(zhang=zhang, liu=liu, wang=wang, kahsay=kahsay)
FILES = (
    "__main__.py study.py view.py view.html README.md zhang.py plates.py poles.json "
    "recovery.py liu.py wang.py kahsay.py"
).split()
GAPS = dict(
    zhang="图 10 单点约束了归一化扰动。缺实验负载、阻尼、调参、采集链及表 7 的通道与取整规则。",
    liu="仅从 OEAL 历史状态分叉。缺作者采样链、限幅与完整波形，恢复时间右删失。",
    wang="表 2–3 的图窗不同步。缺机构参数、式 19 换算、式 29 下标依据、TD 与真实指令。",
    kahsay="图 12 的命令、反转前史、限幅和图 4 接线未知。观测器参数来自另一篇论文。",
)
COMPONENT = dict(
    zhang="pole_markers_and_recovery_implication",
    liu="sampled_port_and_impulse",
    wang="encoder_secant_and_shaft_balance",
    kahsay="reverse_effort_and_hidden_state",
)
NATIVE = dict(
    zhang="ideal_torque_with_held_out_misses",
    liu="rigid_motor_short_forks",
    wang="synthetic_flexible_joint_exceedances",
    kahsay="conditional_reset_windows",
)


def dependencies(head):
    """Bind imported experiment sources as well as the 73-file OEAL guard."""
    root = checkout.ROOT
    paths = ("experiments/track_e_joint", "experiments/track_e_crosschecks")

    def tree(commit):
        return checkout.git(root, "ls-tree", "-rz", commit, "--", *paths)

    expected = tree(BASE)
    require(expected and tree(head) == expected, "unreviewed experiment dependency")
    entries = {p: m for m, p in (v.split("\t", 1) for v in expected.split("\0") if v)}
    require(
        all((root / p).is_file() and (root / p).resolve() == root / p for p in entries),
        "linked dependency",
    )
    hashes = checkout.git(root, "hash-object", "--no-filters", "--", *entries).splitlines()
    require(["100644 blob " + h for h in hashes] == list(entries.values()), "changed dependency")
    require(
        archive.locked()["archives"][archive.CROSS]["sha256"] == liu.ARCHIVE,
        "wrong Liu source archive",
    )
    return checkout.seal(entries)


def identity(papers, owner=None):
    require(papers in [list(PAPERS), *[[p] for p in PAPERS]], "paper selection")
    live = checkout.review()
    reviewed = parent.identity(papers, owner)
    head = reviewed["checkout"]["actual_head"]
    require(checkout.ancestor(checkout.ROOT, BASE, head), "need reviewed ancestor")
    require(
        HERE.resolve() == HERE and set(checkout.files(HERE)) == {HERE / f for f in FILES},
        "unexpected source or link",
    )
    extra = dependencies(live["actual_head"])
    if head != live["actual_head"]:
        require(extra == dependencies(head), "producer dependency mismatch")
    return dict(
        base=BASE,
        checkout=reviewed["checkout"],
        extra_dependencies_sha256=extra,
        adapter_sha256={f: parent.sha(HERE / f) for f in FILES},
        selection=papers,
        source_notes=reviewed["bindings"],
        historical_catalog_sha256=archive.LOCK,
        papers={p: PAPERS[p].spec() for p in papers},
        **parent.SCOPE,
    )


def layout(p):
    if p == "zhang":
        return {k: (zhang.COLUMNS, c["period_s"]) for k, c in zhang.spec()["cases"].items()}
    if p == "liu":
        return dict.fromkeys(liu.CASES, (liu.COLS, liu.H))
    if p == "kahsay":
        return {
            k: (kahsay.PHYSICAL if mode in kahsay.OPEN else kahsay.COLUMNS, kahsay.k.DT)
            for k, (mode, _) in kahsay.CASES.items()
        }
    require(p == "wang", "unknown paper")
    schema = {}
    for key in (*wang.DIRECT, *wang.FEEDBACK):
        schema[key] = wang.STATE, wang.DT
        schema[key + "_drive"] = wang.COMMAND, wang.DT
        if key in wang.FEEDBACK:
            schema[key + "_outer"] = wang.d.columns(wang.FEEDBACK[key]), wang.H
    return schema


def job(args):
    root, p, verify = args
    module = PAPERS[p]
    folder = root / "traces" / p
    schema = layout(p)
    if not verify:
        folder.mkdir()
        initial, raw = module.run()
        require(raw.keys() == schema.keys(), "unexpected stream")
        for key, (cols, rows) in raw.items():
            require(cols == schema[key][0], "column order")
            parent.write_csv(folder / (key + ".csv"), cols, rows)
    evidence._contents(folder, {k + ".csv" for k in schema})
    streams, meta = {}, {}
    for key, (cols, period) in schema.items():
        file = folder / (key + ".csv")
        rows = parent.read_csv(file, cols)
        if not verify:
            require(np.array_equal(rows, raw[key][1]), "CSV round trip")
        streams[key] = cols, rows
        meta[key] = parent.stream_meta(cols, rows, file, period)
    findings = module.verify(streams) if verify else initial
    return module.DOI, dict(
        name=p,
        url=evidence.PAPERS[p].URL,
        streams=meta,
        findings=findings,
        gap=GAPS[p],
        layers=dict(
            component=COMPONENT[p], native=NATIVE[p], paper="blocked", hardware="unverified"
        ),
        **parent.SCOPE,
    )


def study(root, papers, jobs, verify=False):
    require(root.absolute() == root.resolve(), "linked study path")
    expected = {"inputs.json", "results.json", "traces", "ledger", "index.html", "manifest.json"}
    if verify:
        evidence._contents(root, expected)
        evidence._contents(root / "traces", set(papers))
    saved = read_json(root / "inputs.json") if verify else None
    source = identity(papers, saved["checkout"]["actual_head"] if verify else None)
    owner = source["checkout"]["actual_head"]
    env = dict(
        python=platform.python_version(),
        **{k: version(k) for k in ("numpy", "scipy", "jsonschema")},
    )
    ins = source | dict(runtime=saved["runtime"] if verify else env)
    if not verify:
        root.mkdir(parents=True)
        (root / "traces").mkdir()
        (root / "ledger").mkdir()
    parent.dump(root / "inputs.json", ins, verify)
    args = [(root, p, verify) for p in papers]
    if jobs == 1:
        results = dict(map(job, args))
    else:
        with ProcessPoolExecutor(max_workers=min(len(papers), jobs)) as pool:
            results = dict(pool.map(job, args))
    digest = parent.sha(root / "inputs.json")
    for doi, item in results.items():
        record = dict(doi=doi, inputs_sha256=digest, run=item)
        item["ledger"] = record_ledger_object(root / "ledger", record, verify_existing=verify)
    evidence._contents(root / "ledger", {v["ledger"] + ".json" for v in results.values()})
    report = dict(inputs_sha256=digest, by_doi=results, **parent.SCOPE)
    parent.dump(root / "results.json", report, verify)
    view.render(root, ins, report, verify)
    require(document_hash(identity(papers, owner)) == document_hash(source), "source changed")
    manifest = {
        f.relative_to(root).as_posix(): parent.sha(f)
        for f in sorted(root.rglob("*"))
        if f.is_file() and f != root / "manifest.json"
    }
    parent.dump(root / "manifest.json", manifest, verify)
    evidence._contents(root, expected)
    streams = [m for v in results.values() for m in v["streams"].values()]
    return dict(
        base=BASE,
        producer=owner,
        actual_head=checkout.review()["actual_head"],
        runtime=env,
        verified=verify,
        papers=papers,
        streams=len(streams),
        rows=sum(m["rows"] for m in streams),
        manifest_sha256=parent.sha(root / "manifest.json"),
        **parent.SCOPE,
    )
