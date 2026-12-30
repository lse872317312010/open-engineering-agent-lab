"""Private source-derived Hebala period-bound panel; no FEM or raw image read."""
import argparse
import itertools
import json
import os
from html import escape
from pathlib import Path

from benchmarks import hebala_mechanical_period_guard as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "ee68b485e731fb291c31c9fec228856cbab4da4eb2f3387882662c9e4dcee8ff"
RECEIPT_SHA = "bd687b3a0fa3c97df4fc59387db771348de90728e10c788f5845821a0331b834"
ENTRY_SHA = "9783cf20bde0b60f2501323cae8f48927c40691e6b3d183a1c599c52e58fc07b"
ROOT = Path(__file__).resolve().parents[2]


def _json(root, name, size, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "Hebala summary identity mismatch")
    obj = json.loads(raw)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Hebala JSON")
    return obj


def load_hebala_mechanical_period_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Hebala receipt identity")
    root = Path(os.path.abspath(root))
    receipt = _json(root, "receipt.json", 181, RECEIPT_SHA)
    result = _json(root, "result.json", 8050, RESULT_SHA)
    entry = _file(ROOT, "benchmarks/hebala_mechanical_period_guard.py")
    require(Path(source.__file__).resolve() == entry
            and _digest(entry.read_bytes()) == result["entry_sha256"] == ENTRY_SHA
            and receipt == {"result_sha256": RESULT_SHA, "source_pdf_sha256": source.PDF_SHA},
            "Hebala entry/source receipt mismatch")
    require(result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
            and result["source_fig13_rgb_sha256"] == source.IMAGE_SHA
            and result["source_license"] == "CC BY 4.0"
            and result["source_data_concept_doi"] == "10.5281/zenodo.23839442"
            and result["source_dataset_version_required"] == 3
            and all(result[k] is False for k in ("source_data_bytes_available",
                    "native_dynamic_model_confirmation", "original_numerical_reproduction",
                    "hardware_acceptance"))
            and result["source_table17_m15_reported_max"] == [6.816, 2.364]
            and result["source_table18_group_rows"] == source.TABLE18
            and result["source_condition"]
            == "M15 2500rpm 200A peak mixed 0.3+0.3mm, four pole pairs",
            "Hebala source/scientific scope mismatch")
    bounds = result["source_display_necessary_bounds"]
    require(set(bounds) == {"voltage", "torque"}, "Hebala signal inventory mismatch")
    for name, item in bounds.items():
        rows = item["variants"]
        require(len(rows) == 6 and {(v["threshold"], v["y_guard_px"]) for v in rows}
                == set(itertools.product((30, 45, 60), (15, 30))),
                "Hebala display guard inventory mismatch")
        for v in rows:
            first = v["first_residual_abs_upper"]
            later = v["later_residual_lower"]
            a, b = v["same_phase_guard_mech_deg"]
            require(10 <= a <= b <= 70 and 0 <= first < later
                    and v["necessary_any_periodic_map_max_error_lower"] == (later-first)/2,
                    "Hebala same-phase necessary bound mismatch")
            ticks = source.CAL[name][1]
            require(ticks[0] < v["first_x_aperture"][0] < v["first_x_aperture"][1] < ticks[1]
                    and ticks[2] < v["peak_x_aperture"][0] <= v["peak_x_aperture"][1] < ticks[3],
                    "Hebala interior aperture mismatch")
        require(item["conservative_necessary_bound"] == min(
            v["necessary_any_periodic_map_max_error_lower"] for v in rows),
            "Hebala conservative bound mismatch")
    return {"bounds": bounds, "group_rows": result["source_table18_group_rows"],
            "reported": result["source_table17_m15_reported_max"]}


def _table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
    return ("<div style='overflow-x:auto'><table><thead><tr>"+cells("th", headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+cells("td", row)+"</tr>" for row in rows)
            +"</tbody></table></div>")


def render_local_hebala_mechanical_period(view):
    data = []
    summaries = []
    for key, label, unit, orig in zip(("voltage", "torque"), ("相电压", "电磁转矩"),
                                      ("V", "N·m"), view["reported"], strict=True):
        obj = view["bounds"][key]
        summaries.append([label, unit, f"{orig:.3f}",
                          f"{obj['conservative_necessary_bound']:.3f}"])
        for v in obj["variants"]:
            a, b = v["same_phase_guard_mech_deg"]
            data.append([label, v["threshold"], v["y_guard_px"], f"{a:.2f}–{b:.2f}",
                         f"{v['first_residual_abs_upper']:.3f}",
                         f"{v['later_residual_lower']:.3f}",
                         f"{v['necessary_any_periodic_map_max_error_lower']:.3f}"])
    summary = _table(["信号", "单位", "论文表17四周期重复误差最大值",
                      "任一固定电周期映射条件误差下限"], summaries)
    variants = _table(["信号", "颜色阈值", "纵向保护px", "同相位机械角(°)",
                       "首周期|残差|上界 A", "第三周期残差下界 B", "必要下限 (B−A)/2"], data)
    groups = _table(["总偏心量(mm)", "电压 nRMSE最小(%)", "最大(%)", "最大|ΔV|(V)",
                     "最大|ΔT|(N·m)", "最大平均转矩差(N·m)"], view["group_rows"])
    return f"""<section id="local-hebala-mechanical-period" class="local-paper-evidence">
<h2>Hebala：混合偏心的机械周期与电周期准入约束</h2>
<p>Ahmed Hebala，Data 2026，11(12)327，DOI {source.DOI}，CC BY 4.0。源图13 M15 为
四极对、2500rpm、200A峰值、静态与动态偏心量各0.3mm 的FEM结果。<strong>不是硬件实测、
原始FEM数据重放、OEAL原生动态模型确认或作者完整复现。</strong></p>
<p>四极对意味着一整机械周含四个电周期；对同一工况，固定电周期（机械90°）映射无法
区分同电相位但不同机械位置。若首周期相对重复基准的显示残差绝对值≤A，第三周期同相位
显示残差≥B，则任何相同相位的固定修正最坏误差至少 max(0,(B−A)/2)。
这是三角不等式给出的必要条件，不是最优模型拟合、控制器性能或滤波器指标。</p>
{summary}
<p>较宽保护仍保留约2.870V及1.033N·m的条件下限。原文表17为指定重复基准误差，
本推导适用于任何固定电周期修正到该基准，但不约束保留整机械周角度的映射。</p>
<h3>同相位显示区间与六组有限保护</h3>
<p>三种颜色阈值与15/30px纵向保护；横向全轴/分段标尺并集±20px；首周期内10–70°
匹配第三周期内部可见峰，避开接缝。表格仅为显示派生聚合值，不是原始采样点；
保护范围不是统计置信区间，图像注册、墨迹及基准解释仍是条件。</p>{variants}
<h3>作者表18各组报告值（上下文，未独立重放）</h3>{groups}
<p>原始数据概念 DOI 10.5281/zenodo.23839442，论文明确使用版本3；当前未取得确切原始文件。
完整FEM运行及控制模型验证仍待数据；本地面板不读取或嵌入原图、原始数据、原始轨迹。
不能因此认定所有偏心类型或硬件都存在此误差，也不推断作者错误。</p>
<p><small>PDF SHA-256：{source.PDF_SHA}<br>图像RGB SHA-256：{source.IMAGE_SHA}<br>
结果 SHA-256：{RESULT_SHA}<br>收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    view = load_hebala_mechanical_period_projection(args.root)
    html = render_local_hebala_mechanical_period(view)
    with args.out.open("x", encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>Hebala 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__ == "__main__":
    main()
