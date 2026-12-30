"""Private source-verified numerical-only Kang SVS dynamic projection."""

# ruff: noqa: E501
import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/en19153621"
PDF = "a1653c3dc0725ae407c5a734a7e9ea802f82c50f4faabfbec283cea3005f8b19"
ZIP = "e8f4c690580e56852853f30058b84d44bfa46f52d1e737478cb307c56917192d"
RESULT = "d56aac53e5da686aba01af585e2f4bcf5c86a6340fc37b8f0613ad3c98507ce7"
RECEIPT = "523cfd220cf419a29c376032edde90bf2a5afa45ffb82b50ef796cc1bc052afa"
ENTRY = "benchmarks/kang_svs_dynamic.py"
PREV = "benchmarks/frontier_kang_svs.py"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: "cd77870429d7182e50032574b54dba9b7c60376a1ded65a4f034307ac111d0ec",
    PREV: "e602f78ebfd986d29d0c739be498b7ebb76b493d6e5e16e68c028cabb8874b59",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
PREC = {
    "speed": [1, 2, 1, 2, 2],
    "load": [2, 1, 1, 2],
    "fixed_torque": [2, 1, 1, 3, 2],
    "sag": [3, 3, 1, 2],
}


def load_kang_svs_dynamic_projection(
    result_path, receipt_path, source_root, result_sha, catalog_row
):
    require(result_sha == RESULT, "reviewed Kang result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30",
        "canonical Kang identity differs",
    )
    e = catalog_row.get("entrypoint", {})
    require(
        e.get("path") == PREV and e.get("sha256") == PINS[PREV],
        "canonical Kang static entry differs",
    )
    for path, digest in PINS.items():
        require(_digest(_file(ROOT, path).read_bytes()) == digest, "reviewed Kang code differs")

    def read(path, digest, size):
        path = Path(path).absolute()
        p = _file(path.parent, path.name)
        require(p.stat().st_size == size, "Kang artifact size differs")
        raw = p.read_bytes()
        require(_digest(raw) == digest, "Kang artifact digest differs")
        return raw

    r = json.loads(read(result_path, RESULT, 100686))
    rec = json.loads(read(receipt_path, RECEIPT, 447))
    read(Path(source_root) / "source.pdf", PDF, 1684569)
    read(Path(source_root) / "supplement.zip", ZIP, 15095)
    require(
        rec
        == dict(
            doi=DOI,
            entry_sha256=PINS[ENTRY],
            prior_sha256=PINS[PREV],
            result_sha256=RESULT,
            source_pdf=PDF,
            source_zip=ZIP,
        ),
        "Kang receipt differs",
    )
    require(
        r["doi"] == DOI
        and r["pdf"] == PDF
        and r["archive"] == ZIP
        and r["source_pages"] == 29
        and r["full_acceptance"] is False
        and r["clock_s"] == 0.0001
        and r["strict_source_intake"]["status"] == "rejected"
        and len(r["strict_source_intake"]["control_glyphs"]) == 19,
        "Kang source/scope differs",
    )
    rows = r["branches"]
    require(
        len(rows) == 26 and sum(x["source_labelled_updates"] for x in rows) == 51226,
        "Kang branch scope differs",
    )
    bad = {"rounded": [], "native": []}
    count = {"rounded": 0, "native": 0}
    for row in rows:
        if row["source_metrics"] is not None:
            for label, a, b, d in zip(
                row["metric_names"],
                row["metrics"],
                row["source_metrics"],
                PREC[row["scenario"]],
                strict=True,
            ):
                count[row["plant"]] += 1
                if not (a < float(b[1:]) if isinstance(b, str) else abs(a - b) <= 0.5 * 10 ** (-d)):
                    bad[row["plant"]].append((row["scenario"], row["method"], label, a, b))
    require(
        count == {"rounded": 54, "native": 54}
        and len(bad["rounded"]) == 1
        and len(bad["native"]) == 10
        and rows[-1]["lq_estimate_scale"] == 0.9
        and rows[-1]["metrics"][1] > 0.5,
        "Kang comparison/negative differs",
    )
    return {
        "rows": [{k: v for k, v in row.items() if k != "sparse_derived"} for row in rows],
        "bad": bad,
    }


def render_local_kang_svs_dynamic(p):
    rows = p["rows"]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="kang-svs-dynamic">',
        "<h4>Kang/Choi SVS · 原论文理想动态：表9/10</h4>",
        "<p>29页正式出版PDF+官方脚本ZIP精确核对；PDF严格输入拒绝19个控制字符（第6、7、9、10、11页），未修补或绕过。独立数字转写及既有静态生成模型保留；未执行作者MATLAB脚本。</p>",
        f"<p>源PDF <code>{PDF}</code><br>源ZIP <code>{ZIP}</code><br>审核代码 <code>{PINS[ENTRY]}</code><br>结果 <code>{RESULT}</code><br>回执 <code>{RECEIPT}</code></p>",
        "<p>2极对（源4极）、6A、196.7V、100µs/RK4，源状态更新后却标在更新前时刻，含末点多一次；51,226个源标记更新。表9三工况电角速度300→500 rad/s、1.5→4Nm负载、固定500rad/s转矩阶跃；表10理想375rad/s/4.5Nm、12%压降50–170ms。</p>",
        "<h5>12个原工况×两种物理方程：四舍五入源系数53/54、原生精确物理44/54相容</h5>",
    ]
    names = {
        "speed": "转速阶跃",
        "load": "负载阶跃",
        "fixed_torque": "固定转速转矩阶跃",
        "sag": "理想12%压降",
    }

    def fmt(x):
        return str(x).replace("<", "&lt;") if isinstance(x, str) else f"{x:.6g}"

    for scenario in names:
        out.append(
            f"<h5>{names[scenario]}</h5><table><thead><tr><th>控制</th><th>指标</th><th>原文</th><th>源舍入方程</th><th>原生物理</th></tr></thead><tbody>"
        )
        group = [r for r in rows[:24] if r["scenario"] == scenario]
        for a, b in zip(group[::2], group[1::2], strict=True):
            for k, v, y, z in zip(
                a["metric_names"], a["source_metrics"], a["metrics"], b["metrics"], strict=True
            ):
                out.append(
                    f"<tr><td>{a['method']}</td><td>{k}</td><td>{fmt(v)}</td><td>{fmt(y)}</td><td>{fmt(z)}</td></tr>"
                )
        out.append("</tbody></table>")
    out += [
        "<h5>条件负例及局部数学核对</h5>",
        "<p>理想工况下估计电压+5%、Lq低估10%，物理参数/PI增益不变；不是源非理想表11数据。</p>",
    ]
    for row in rows[-2:]:
        out.append(
            f"<p>VM比{row['voltage_estimate_scale']:.2f}、Lq比{row['lq_estimate_scale']:.2f}：压降RMS电角速度误差{row['metrics'][1]:.6f} rad/s，饱和{row['metrics'][2]:.3f} ms。</p>"
        )
    mx = [max(x["local_rounded_native_max_abs"][i] for x in rows) for i in range(3)]
    out += [
        f"<p>同一旧状态/施加电压的一步独立源舍入方程与原生物理最大差：电角速度{mx[0]:.3e} rad/s、q/d电流{mx[1]:.3e}/{mx[2]:.3e} A。并非两条全轨相等。</p>",
        "<p>源舍入方程SVS压降最大偏差0.0024525 rad/s vs源0.003；原生传统负载饱和160.5ms vs159.5、压降RMS4.767 vs4.796，保留不匹配。固定PCG64噪声CSV和原始波形均缺，未构造作者噪声序列、未验证非理想硬件。仅数值聚合，未展示源图、源代码、原始波形或私有路径。</p></section>",
    ]
    return "".join(out)
