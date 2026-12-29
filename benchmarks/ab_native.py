"""Run only the eight A/B follow-ups, with local OEAL content-addressed evidence."""
import argparse
import csv
import html
import json
import platform
from pathlib import Path

import numpy as np

from benchmarks import ab_fy, ab_hd, ab_hw, ab_lj
from benchmarks.paper_replay_evidence import PAPER, digest, replay
from oeal.agent_tools import record_ledger_object
from oeal.paper_pipeline import _write_json
from oeal.paper_source import ingest_source, read_json

ROOT = PAPER.parents[1]
BASE = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
IDENTITIES = (
    ("Fang", "10.3390/en17112649"),
    ("Yuan", "10.1109/TIE.2025.3567673"),
    ("Hu", "10.1109/TTE.2025.3619989"),
    ("Wang", "10.1631/FITEE.1601390"),
    ("Lan", "10.3390/en18164306"),
    ("Huo", "10.15938/j.emc.2024.09.014"),
    ("Jiang", "10.3390/machines13110995"),
    ("Dong", "10.3390/en17010147"),
)
SOURCES = dict(Fang="fang_mfcc", Yuan="yuan_pin_probe yuan_rotating", Hu="hu_dual",
               Wang="wang_rst_binding", Lan="lan_adc lan_sweep lan_lq_pulse",
               Huo="huo_paper_binding",
               Jiang="jiang_inverse_binding", Dong="")


def export(root, name, item, hashes):
    import scipy

    folder = root / name
    ledger = folder / "ledger"
    ledger.mkdir(parents=True)
    files = {}
    for key, rows in item.pop("traces").items():
        if not rows:
            if item["metrics"][key]["accepted_ticks"] != 0:
                raise ValueError("missing trace")
            continue
        path = folder / (key+".csv")
        with path.open("x", newline="", encoding="utf8") as f:
            if isinstance(rows[0], dict):
                cols = list(rows[0])
                writer = csv.DictWriter(f, fieldnames=cols)
                writer.writeheader()
                writer.writerows(rows)
                n = len(rows)
            else:
                cols = rows[0]
                csv.writer(f).writerows(rows)
                n = len(rows)-1
        files[path.name] = dict(sha256=digest(path), rows=n, columns=cols)
    if not files:
        raise ValueError("no native evidence")
    item.update(base=BASE, evidence_level="model_simulated", closed_loop_admission="blocked",
                scientific_acceptance="not_evaluated", files=files, sources=hashes,
                transcriptions=[x+".md" for x in SOURCES[name].split()],
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)
    sha = record_ledger_object(ledger, item)
    record_ledger_object(ledger, item, verify_existing=True)
    print(name, sha, len(files), flush=True)
    return dict(name=name, doi=item["doi"], ledger=sha, traces=len(files))


def report(root, index):
    def takeaway(name, m):
        if name == "Fang":
            return (f'PI 截止 {m["pi"]["cutoff_hz"]:.2f} Hz。'
                    f'MFCC 最小增益 {m["mfcc"]["min_gain"]:.4f}，'
                    '5 kHz 内无 −3 dB 交点，等带宽拟合阻塞。')
        if name == "Yuan":
            v = max(item.get("max_memory_gap_v", 0) for item in m.values())
            return f'限幅后存储差最大 {v:.3f} V。外部电流不足以辨别内部实现。'
        if name == "Hu":
            return ('48 V 合成反馈三组均增大 RMS。另按接受稿式 18–25 作 300 V 条件试验。'
                    f'归一化假设下窗口 IAE 为 {m["eq_normalized"]["window_iae_as"]:.6f} A·s。'
                    '增益与角度未获作者确认。')
        if name == "Wang":
            n = sum(v["status"]=="bounded" for v in m.values())
            return f'{n} 组完成。48 V 平衡不足，60 V 在 50 Hz 第 10 拍达到限制。'
        if name == "Lan":
            bw = [v["observed_bandwidth_hz"] for k,v in m["loops"].items() if "fixed" not in k]
            return (f'条件 PI 实测带宽为 {min(bw):.1f}–{max(bw):.1f} Hz。'
                    '脉冲超额定，禁止转作硬件设定。')
        if name == "Huo":
            return (f'抵消对中点差 {m["cancel"]["mid_delta_vs_pi_a"]:.9f} A，'
                    f'端点差 {m["cancel"]["end_delta_vs_pi_a"]:.2e} A。中点仅供仪器读取。')
        if name == "Jiang":
            err = max(x["replay_error_a"] for x in m["cases"].values())
            return f'16 个闭环。最大回放误差 {err:.3g} A，修正式未在全部工况改善跟踪。'
        return ('同模型 q 优先对照，630 与 279 次斜率调用的轨迹一致。'
                f'跳过等 q 时 RMS {m["q_lazy_skip"]["rms_a"]:.3f} A，'
                f'纳入时 {m["q_lazy_tie"]["rms_a"]:.3f} A。两支均保留失败。')

    body = ["""<!doctype html><html lang=zh><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>OEAL · A/B 原生电气实验</title><style>
body{max-width:1040px;margin:auto;padding:5%;background:#f4f5ee;color:#183735;
font:17px/1.65 system-ui}h1{font-size:clamp(32px,5vw,62px);line-height:1.1}
section{background:white;border-top:4px solid #147267;margin:28px 0;padding:4%}
a{color:#095c64;margin-right:12px;overflow-wrap:anywhere}small{overflow-wrap:anywhere}
pre{overflow:auto;max-height:450px;background:#e9f0ec;padding:16px;font-size:13px}
aside{color:#973715}summary{cursor:pointer;font-weight:bold;padding:6px}</style>
<header>OEAL　/　PAPER LAB　·　A + B</header><h1>八篇论文的原生电气实验</h1>
<p>限定模型与条件工况。八篇均未获科学验收或硬件准入。解压后可打开各轨迹及账本。
仅用公开转录和仓库代码，未收录论文原件。规定转速或锁轴，不推断机械闭环。</p>""",
            f"<small>OEAL {BASE}</small><p>"]
    body.extend(f'<a href="#{d["name"]}">{d["name"]}</a>' for d in index)
    for n, d in enumerate(index):
        name, sha = d["name"], d["ledger"]
        path = f"{name}/ledger/{sha}.json"
        data = read_json(root / path)
        record_ledger_object(root/name/"ledger", data, verify_existing=True)
        for filename, f in data["files"].items():
            if digest(root/name/filename) != f["sha256"]:
                raise ValueError("trace hash mismatch")
        body.append(f'<section id="{name}"><small>{"AB"[n//4]}{n%4+1}　·　'
                    f'<a href="https://doi.org/{d["doi"]}">{d["doi"]}</a></small>'
                    f'<h2>{name}</h2><p>已有　{html.escape(data["prior"])}</p>'
                    f'<strong>{takeaway(name, data["metrics"])}</strong>'
                    f'<p>本次　{html.escape(data["method"])}</p>'
                    f'<aside>待核　{html.escape(data["pending"])}</aside>'
                    f'<p><a href="{path}">账本</a><small>{sha}</small></p>'
                    '<details><summary>实测值与失败记录</summary><pre>'
                    +html.escape(json.dumps(data["metrics"], ensure_ascii=False, indent=2))
                    +'</pre></details><details><summary>原始 CSV · 行数</summary>')
        body.extend(f'<a href="{name}/{key}">{key} ({f["rows"]})</a> '
                    for key, f in data["files"].items())
        body.append("</details></section>")
    (root/"index.html").write_text("\n".join(body)+"</html>", encoding="utf8")


def source_hashes():
    files = [PAPER/"fang_mfcc.json", PAPER/"lan_lq_pulse.json"]
    files.extend(PAPER/(x+".md") for s in SOURCES.values() for x in s.split())
    files.extend(ROOT/"benchmarks"/(x+".py") for x in (
        "ab_fy", "ab_hw", "ab_hd", "ab_lj", "ab_native", "ab_verify", "lan_lq_pulse",
        "fang_binding", "fang_timing_limits", "yuan_pin_probe", "yuan_rotating",
        "reproduce_hu_fscd", "wang_rst_binding", "lan_adc", "lan_sweep", "huo_paper_binding",
        "jiang_inverse_binding", "round2_b", "paper_replay_evidence"))
    files.extend(ROOT/"src/oeal"/(x+".py") for x in (
        "cli", "model_view", "foc_io", "ir", "models/__init__", "metrics",
        "algorithm_model", "current_control", "foc", "models/pmsm", "multiphysics", "studies",
        "paper_confirmation", "paper_pipeline", "agent_tools", "transforms"))
    files.extend(ROOT/"src/oeal/schemas"/x for x in (
        "asset-lock.json", "ir-0.1.json", "ir-0.2.json"))
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(files)}


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    hashes = source_hashes()
    _write_json(root/"sources.json", hashes)
    index = []
    for pair in (ab_fy.run, ab_hw.run, ab_lj.run,
                 lambda: {"Huo": ab_hd.huo(), "Dong": ab_hd.dong()}):
        for name, item in pair().items():
            if name == "Fang":
                paper = PAPER/"fang_mfcc.md"
                src = ingest_source(paper, citation="Fang & Chen 2024; Eqs. 12–13",
                                    source_kind="transcription")
                rows = item["traces"]["mfcc_1"]
                samples = [dict(i_d=r["id_a"], i_q=r["iq_a"], r_d=0., r_q=r["ref_q_a"],
                                v_d=r["prior_d_v"], v_q=r["prior_q_v"]) for r in rows]
                receipt, cols, replayed = replay(root/"cli", paper, src,
                                                  read_json(PAPER/"fang_mfcc.json"), samples)
                for x, r in zip(replayed, rows, strict=True):
                    for axis in "dq":
                        if x[cols.index("output.u_"+axis)] != r["command_"+axis+"_v"]:
                            raise ValueError("CLI voltage mismatch")
                item["cli_receipt"] = receipt
            index.append(export(root, name, item, hashes))
    index.sort(key=lambda d: list(SOURCES).index(d["name"]))
    if tuple((d["name"], d["doi"]) for d in index) != IDENTITIES:
        raise ValueError("DOI coverage")
    _write_json(root/"manifest.json", index)
    report(root, index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
