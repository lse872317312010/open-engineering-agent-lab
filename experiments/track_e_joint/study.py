"""EvidenceLib receipts, fixed input selection and replay for the common joint."""
import csv
import hashlib
import os
import platform
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from importlib.metadata import version
from pathlib import Path

import numpy as np

from benchmarks.track_e import evidence
from benchmarks.track_e.swarm import checkout
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import signal_unit, stream

from . import drive as d
from . import eq29_check, metrics, reference
from .drive import require

HERE = Path(__file__).absolute().parent
ROOT = checkout.ROOT
HISTORY = HERE.parent/"track_e_crosschecks/archive.json"
PIN = eq29_check.BASE
ARCHIVE_SHA = "75a311b51ca665a139514fef040f85e1b14c0efa849b6898bb835124bfed09b3"
SCOPE = evidence.BOUNDARY | dict(author_reproduction=False, hardware_experiment=False)
GAPS = dict(
    zhang="实验阻尼、扰动幅值和传感器未知。表 3 与式 30 的增益冲突仍在。",
    liu="原文为刚性转子位置环。表 3 不满足式 10，实测时序及原轨迹未确定。",
    wang="式 29 下标、式 19 量纲转换、观测器增益、跟踪微分器和原编码器记录仍缺依据。",
    kahsay="缺少目标论文的观测器参数、命令整形及图 4 实际接线。相关论文数值仅作假设。",
)
PRINCIPAL = dict(zhang="ipf", liu="modified", wang="w29", kahsay="dob")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity(papers, producer=None):
    live = checkout.review()
    owner = live["actual_head"] if producer is None else producer
    historical = checkout.review(ROOT, owner)
    require(checkout.ancestor(ROOT, PIN, owner) and sha(HISTORY) == ARCHIVE_SHA,
            "unreviewed reference or historical index")
    require(historical["source_entries_sha256"] == live["source_entries_sha256"],
            "different native snapshot")
    allowed = {"__main__.py", "study.py", "drive.py", "view.py", "reference.py", "metrics.py",
               "LiuSampled.lean", "WangEq29.lean", "eq29_check.py", "README.md"}
    require(HERE.resolve() == HERE, "linked experiment folder")
    sources = {}
    for file in sorted(checkout.files(HERE)):
        require(file.is_file() and file.parent == HERE and file.name in allowed,
                "unexpected study file")
        sources[file.name] = sha(file)
    require(set(sources) == allowed, "incomplete study sources")
    catalog = read_json(HISTORY)
    notes = {}
    for p in papers:
        meta = evidence.provenance(p)
        doi = evidence.PAPERS[p].DOI
        notes[doi] = dict(note=meta["path"], note_sha256=evidence.NOTES[p],
                          sections=meta["section_anchors"], gap=GAPS[p],
                          history=catalog["by_doi"][doi])
    return dict(base=PIN, checkout=historical, adapter_sha256=sources,
                historical_catalog_sha256=ARCHIVE_SHA, external_archives=catalog["archives"],
                papers=papers, bindings=notes, fixture=d.settings(),
                plan=d.plan(papers), **SCOPE)


def stream_meta(columns, rows, path, period):
    require(len(set(columns)) == len(columns) and len(rows) and np.isfinite(rows).all()
            and rows.shape == (len(rows), len(columns)), "invalid raw values")
    # OEAL's schema fixes units and sample semantics. Check all body cells as a matrix.
    desc = stream(columns, rows[:1], "solver_samples")
    evidence.STREAM.validate(desc)
    desc.pop("samples")
    require(desc["units"] == [signal_unit(s) for s in columns], "units")
    return desc | dict(rows=len(rows), csv=path.name, csv_sha256=sha(path), period_s=period,
                       start_s=float(rows[0, 0]), last_s=float(rows[-1, 0]))


def write_csv(path, columns, rows):
    with path.open("x", encoding="ascii", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows.tolist())


def read_csv(path, columns):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 32*1024**2,
            "invalid CSV path or size")
    with path.open("rb") as f:
        require(f.readline() == (",".join(columns)+"\n").encode(), "header mismatch")
        return np.loadtxt(f, delimiter=",", comments=None, ndmin=2)


def job(args):
    root, case, law, verify = args
    key = case+"_"+law
    folder = root/"traces"/key
    names = ("inner.csv", "outer.csv", "terminal.json")
    cols = d.columns(law)
    if not verify:
        folder.mkdir()
        inside, outside, last, stop = d.run(case, law)
        write_csv(folder/names[0], d.INNER, inside)
        write_csv(folder/names[1], cols, outside)
        _write_json(folder/names[2], dict(stop=stop, state=last.tolist(), time_s=len(inside)*d.TS))
    evidence._contents(folder, set(names))
    inner = read_csv(folder/names[0], d.INNER)
    outer = read_csv(folder/names[1], cols)
    end = read_json(folder/names[2])
    require(set(end) == {"state", "time_s", "stop"} and end["time_s"] == len(inner)*d.TS,
            "terminal clock")
    terminal = np.array(end["state"])
    if not verify:
        require(np.array_equal(inside, inner) and np.array_equal(outside, outer)
                and np.array_equal(terminal, last), "CSV round trip")
    checks = reference.audit(case, law, inner, outer, terminal, end["stop"])
    return key, dict(case=case, law=law, terminal=end, checks=checks,
                     inner=stream_meta(d.INNER, inner, folder/names[0], d.TS),
                     outer=stream_meta(cols, outer, folder/names[1], d.H),
                     **metrics.summarize(case, law, inner, outer, end["stop"]))


def relative(root, key):
    return read_csv(root/"traces"/key/"inner.csv", d.INNER)


def receipts(root, results, ins, verify):
    digest = sha(root/"inputs.json")
    for key, item in results.items():
        case, law = item["case"], item["law"]
        common = dict(inputs_sha256=digest, condition=case, settings=ins["fixture"]["cases"][case])
        item.update(common_inputs_sha256=document_hash(common), **SCOPE)
        if case in ("nominal", "limited") and law in sum(d.PAPERS.values(), ()):
            peer = ("unloaded_" if case == "nominal" else "windup_")+law
            item["intervention"] = metrics.pairs(case, law, relative(root, key),
                                                 relative(root, peer))
            item["intervention"]["peer_inner_sha256"] = results[peer]["inner"]["csv_sha256"]
        record = dict(id=key, **common, run=item)
        item["ledger"] = record_ledger_object(root/"ledger", record, verify_existing=verify)
    evidence._contents(root/"ledger", {x["ledger"]+".json" for x in results.values()})


def comparison(root, runs, key, peer):
    a, b = runs[key], runs[peer]
    require(a["common_inputs_sha256"] == b["common_inputs_sha256"] and key != peer,
            "unequal input pairing")
    counts = [min(a[n]["rows"], b[n]["rows"]) for n in ("outer", "inner")]
    full = min(counts) == d.FRAMES and counts[1] == d.FRAMES*d.STRIDE
    matched = [dict(rows=n, full_horizon=full) for n in counts]

    def common(name):
        if full:
            return {k: runs[name]["metrics"][k] for k in metrics.LABELS}
        return metrics.scores(relative(root, name)[:counts[1]])

    return dict(pair=peer, matched=matched, comparison=dict(
        reference=peer, full_horizon=full, selected=common(key), comparator=common(peer)))


def component(p):
    """Separate witnesses. None are substituted into the common drive."""
    if p == "zhang":
        gain = d.zhang.design(.75, .95, 1., 1., True)["kp_nms_per_rad"]
        printed = d.zhang.TABLE3[.95][-1]
        require(abs(gain**4-343/64) < 1e-12 and abs(printed-gain) > 1, "Table 3")
        ceiling = (2*.95*1.95/2.9)**2
        require(d.JL/d.JM < ceiling < 2*d.JL/d.JM, "IPF domain")
        return dict(normalized_kp_over_jm=gain, table3=printed, max_ratio_at_zeta095=ceiling,
                    double_load_inertia_design="outside_Eqs35_36")
    if p == "liu":
        # Eq. 10 at H2=1. An isolated Euler observer at zero input, changed a4 only.
        threshold = (2+F(30009**2, 12000000-120000-8))*900
        require(50 < threshold < 127700, "gain inequality")
        h, r = -F(1, 441), -F(130, 441)
        trace = [[str(h), str(r)]]
        for sign in (1, -1):
            root = F(sign, 21)
            require(root**2 == -sign*h and h*sign < 0, "signed root")
            h, r = (h+(r+100*root-30*h)/1000, r+(300*sign-127700*h)/1000)
            trace.append([str(h), str(r)])
        require(trace[0] == trace[2] != trace[1], "Euler period two")
        return dict(observer_only=True, euler_s=.001, H2=1, a4_threshold=str(threshold),
                    synthetic_a4=127700, zero_input_h_r=trace, simulated_table3_a4=50)
    if p == "wang":
        return dict(input="continuous balanced sinusoid D=1, nu=cutoff=10, f=0, b0*u=-d",
                    scope="Eq29 unified indices, disturbance target, bandwidth family only",
                    harmonics=[eq29_check.sample(w) for w in (60, 120, 240, 480, 960)])
    require(p == "kahsay", "unknown component")
    correct = d.kahsay.observer(.1, .15, (.1, .15, 0.))
    drawn = d.kahsay.observer(.1, .15, (.1, 0., -.15), printed=True)
    require(correct == drawn == (0., 0., 0.), "observer equilibrium")
    for law, initial in (("dob", [.142785, .1, .15, 0.]), ("drawn", [.15015, .1, 0., -.15])):
        packet = d.ZERO._replace(speed=10., torque=.15)
        row, _ = d.control(law, np.array(initial), (0., 10., 0.), packet, d.CASES["nominal"])
        require(abs(row[2]-.15) < 1e-12, "equilibrium PI memory")
    return dict(ideal_equilibrium_nm=.15, interpreted_hat_nm=.15, drawn_hat_nm=0.,
                interpreted_integral_nm=.142785, drawn_integral_nm=.15015,
                companion="10.15199/48.2025.06.19")


def project(root, p, runs):
    cases = {}
    for case, law in d.plan([p]):
        key = case+"_"+law
        other = PRINCIPAL[p] if law == d.BASELINES[p] else d.BASELINES[p]
        cases[key] = comparison(root, runs, key, case+"_"+other)
    return dict(name=p, url=evidence.PAPERS[p].URL, cases=cases, witness=component(p),
                layers=dict(component="conditional_equations_checked",
                            native="synthetic_closed_loop_with_failures",
                            paper="blocked", hardware="unverified"), gap=GAPS[p], **SCOPE)


def dump(path, obj, verify):
    if verify:
        require(document_hash(obj) == document_hash(read_json(path)), f"changed {path.name}")
    else:
        _write_json(path, obj)


def study(root, papers, jobs, verify=False):
    require(root.absolute() == root.resolve(), "linked study path")
    if verify:
        evidence._contents(root, {"inputs.json", "results.json", "ledger", "traces",
                                  "reports", "index.html", "manifest.json"})
    saved = read_json(root/"inputs.json") if verify else None
    source = identity(papers, saved["checkout"]["actual_head"] if saved else None)
    env = dict(python=platform.python_version(), **{k: version(k)
                                                   for k in ("numpy", "scipy", "jsonschema")})
    ins = source | dict(runtime=saved["runtime"] if saved else env)
    if not verify:
        root.mkdir(parents=True)
        for name in ("ledger", "traces", "reports"):
            (root/name).mkdir()
    dump(root/"inputs.json", ins, verify)
    plan = d.plan(papers)
    native = d.native_check()
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        runs = dict(pool.map(job, [(root, case, law, verify) for case, law in plan]))
    evidence._contents(root/"traces", set(runs))
    receipts(root, runs, ins, verify)
    by_doi = {evidence.PAPERS[p].DOI: project(root, p, runs) for p in papers}
    results = dict(inputs_sha256=sha(root/"inputs.json"), by_doi=by_doi, runs=runs,
                   native_check=native, **SCOPE)
    dump(root/"results.json", results, verify)
    # Reuse the reviewed stand-alone E projector with its own import root.
    settings = dict(os.environ, PYTHONPATH=os.pathsep.join(
        map(str, (ROOT/"src", ROOT, ROOT/checkout.SWARM))))
    subprocess.run([sys.executable, "-m", "experiments.track_e_joint.view", str(root),
                    *(["--verify"] if verify else [])], cwd=ROOT, env=settings, check=True)
    require(document_hash(identity(papers, ins["checkout"]["actual_head"])) ==
            document_hash(source), "source changed during study")
    manifest = {path.relative_to(root).as_posix(): sha(path) for path in sorted(root.rglob("*"))
                if path.is_file() and path != root/"manifest.json"}
    dump(root/"manifest.json", manifest, verify)
    return dict(base=PIN, cases=len(runs), runtime=env, verified=verify,
                inner_rows=sum(r["inner"]["rows"] for r in runs.values()),
                outer_rows=sum(r["outer"]["rows"] for r in runs.values()),
                manifest_sha256=sha(root/"manifest.json"), **SCOPE)
