"""Fresh A/B additions only. The native evidence directory is write-once."""

import argparse
import csv
import math
import platform
from pathlib import Path

import numpy as np

from benchmarks import (
    ab3_native,
    ab4_dong,
    ab4_fang,
    ab4_hu,
    ab4_jiang,
    ab4_report,
    ab4_verify,
    ab4_wang,
    ab_native,
    ab_verify,
)
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

BASE = "a452ca6c10ff8b83d24365778fbc82b0a61644bc"
NOTES = "docs/ab4-replay.md"
RUNNERS = dict(Fang=ab4_fang, Hu=ab4_hu, Wang=ab4_wang, Jiang=ab4_jiang, Dong=ab4_dong)
METHOD = {
    "Fang": "表 2 的 P1 与 P3，图 13 电感失配。固定转速及发令角保持。",
    "Yuan": "接受稿式 19、图 3 与图 7 的回算状态辨识限制。",
    "Hu": "图 12(a) 估计有效磁链。其余电压、图 13 首拍、图 14 误差及图 15 频率留作检验。",
    "Wang": "图 8 和式 21 的限压回写。保留去掉回写的反例与式 13 同带宽对照。",
    "Lan": "式 3 在同形脉冲与非负单位增益滤波下的必要条件。",
    "Huo": "式 5 的延时反推与图 8、12 的适用范围。",
    "Jiang": "图 16 四组估计量失配。原生 IPMSM 定速，式 12 两种读法与固定 PI。",
    "Dong": "锁轴六矢量。方向筛选、旋转裕量与两种电流约束分开。",
}
BLOCKERS = {
    "Fang": "图 13 未交代确切转速、母线和开关时序。500 rad/s 下未见 P3 发散。",
    "Yuan": "缺内部存储电压及回算支路系数。外部电流无法分离两个等效实现。",
    "Hu": "文献 [25] 只确认题录和摘要。无其原控制器及带宽整定，表 II 仍不符合。",
    "Wang": "母线及限幅几何为假设。未测台架扰动，不能判定表 2 的纹波排名。",
    "Lan": "图 6 无法分辨 ADC 时钟、滤波系数和实际电压。脉冲宽度两处不一致。",
    "Huo": "缺 R、L、选定增量因子和精确 PI。图 8 读数不足以恢复这些量。",
    "Jiang": "原图速度环与死区补偿未知。读图电流指令下 d 轴仍有系统偏差。",
    "Dong": "限制针对锁轴、已知电角及理想电压。不能外推至转动负载或 DSP 耗时。",
}


def review(name):
    """No synthetic traces for sources without a new identifiable closed loop."""
    if name == "Lan":
        result = {}
        for motor, r, lq, reported in ((1, 0.063, 130.0, 129.0), (2, 0.232, 310.0, 324.0)):
            for duration in (100, 200):
                bound = r * duration / -math.expm1(-r * duration / lq)
                result[f"m{motor}_{duration}us"] = dict(
                    bound_uh=bound,
                    reported_uh=reported,
                    excluded=bound > reported + 0.5,
                    minimum_contrast_factor=bound / (reported + 0.5),
                )
        return result
    if name == "Huo":
        scale = (math.sqrt(3) - 1) * 1e6 / (4 * math.pi)
        return {
            name: dict(delay_us=t, eq5_hz=scale / t, fig8_hz=f, equivalent_us=scale / f)
            for name, t, f in [("ASM", 100, 653), ("SSM", 75, 821), ("CRM_assumed", 50, 1370)]
        }
    if name == "Yuan":
        return dict(
            period_us=100,
            deadtime_us=2.5,
            ref_a=[1, 3],
            beta=[0.64, 0.67],
            sigma=[0.95, 0.5, 0.1],
            fig10_lhat_over_l=[0.67, 1.5],
            fig10_beta=0.37,
            fig11_rpm=400,
            clip_feedback_observable="sigma*m+d",
            missing="internal stored U1 at clipping",
        )
    raise ValueError("unexpected review")


def sources():
    base = ab_native.source_hashes()
    ab_verify.check_sources(base)
    extras = (
        *ab3_native.EXTRA,
        NOTES,
        "tests/test_ab4_native.py",
        "benchmarks/ab4_hu_facts.json",
        *(
            f"benchmarks/ab4_{name}.py"
            for name in ("native", "verify", "report", "dong", "hu", "wang", "fang", "jiang")
        ),
    )
    return base | {path: digest(ab_native.ROOT / path) for path in extras}


def header(name, doi, hashes):
    return dict(
        name=name,
        doi=doi,
        base=BASE,
        round="AB4",
        sources=hashes,
        protocol=NOTES,
        method=METHOD[name],
        pending=BLOCKERS[name],
        closed_loop_admission="blocked",
        scientific_acceptance="not_evaluated",
        **(
            dict(kind="native", evidence_level="model_simulated")
            if name in RUNNERS
            else dict(kind="source_review")
        ),
    )


def run(root):
    import scipy

    hashes = sources()
    root.mkdir(parents=True, exist_ok=False)
    _write_json(root / "sources.json", hashes)
    index = []
    for name, doi in ab_native.IDENTITIES:
        ledger = root / name / "ledger"
        ledger.mkdir(parents=True)
        metrics, traces = RUNNERS[name].run() if name in RUNNERS else (review(name), {})
        files = {}
        for key, rows in traces.items():
            path = ledger.parent / (key + ".csv")
            columns = list(rows[0])
            with path.open("x", newline="", encoding="utf8") as stream:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
            files[path.name] = dict(sha256=digest(path), columns=columns, rows=len(rows))
        obj = header(name, doi, hashes) | dict(
            files=files,
            metrics=metrics,
            versions=dict(
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__
            ),
        )
        key = record_ledger_object(ledger, obj)
        index.append(dict(name=name, doi=doi, ledger=key, traces=len(files)))
        print(name, key, len(files), flush=True)
    _write_json(root / "manifest.json", index)
    records = verify(root, rendered=False)
    _write_json(root / "views.json", ab4_report.projection(index, records))
    with (root / "index.html").open("x", encoding="utf8") as page:
        page.write(ab4_report.render(root, index, records))
    verify(root)


def verify(root, *, rendered=True):
    ab3_native.no_links(root)
    hashes = read_json(root / "sources.json")
    if hashes != sources():
        raise ValueError("wrong source digest")
    index = read_json(root / "manifest.json")
    ab_verify.check_index(index)
    inventory = {"manifest.json", "sources.json"} | set(METHOD)
    if rendered:
        inventory |= {"views.json", "index.html"}
    if {p.name for p in root.iterdir()} != inventory:
        raise ValueError("wrong evidence inventory")
    records, layout = {}, {}
    for item in index:
        name = item["name"]
        folder = root / name
        ledger = folder / "ledger"
        path = ledger / (item["ledger"] + ".json")
        if set(ledger.iterdir()) != {path}:
            raise ValueError("wrong ledger inventory")
        record = records[name] = read_json(path)
        if record_ledger_object(ledger, record, verify_existing=True) != item["ledger"]:
            raise ValueError("ledger mismatch")
        expected = header(name, item["doi"], hashes)
        if any(record.get(k) != v for k, v in expected.items()):
            raise ValueError("changed source, method or scope")
        if name not in RUNNERS and (
            record["metrics"] != review(name) or "evidence_level" in record
        ):
            raise ValueError("source review changed")
        layout[name] = ab4_verify.check(folder, item, record)
    ab4_verify.check_layout(layout)
    if rendered:
        if read_json(root / "views.json") != ab4_report.projection(index, records) or (
            root / "index.html"
        ).read_text(encoding="utf8") != ab4_report.render(root, index, records):
            raise ValueError("changed view")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    (run if args.action == "run" else verify)(args.root)
    print("AB4 verification passed")


if __name__ == "__main__":
    main()
