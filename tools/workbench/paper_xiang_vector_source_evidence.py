"""Private Xiang exact source-vector aggregate panel; no source or replay access."""
import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import xiang_vector_source_measurement as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "7cd86a1241291aa388ce125319fe6e49cf9a8d22960c165ec966021fdfe758c3"
RECEIPT_SHA = "e7ed13ee837c997a3937a89c50a9570411aa99bbfa811e28d3ed855c1e360f84"
ENTRY_SHA = "1c91f77571329fcc4e002cc1e4c52a911bd396ec2a8713ca26707c045bf006e4"
ROOT = Path(__file__).resolve().parents[2]


def _json(root,name,size,digest):
    raw=_file(root,name).read_bytes()
    require(len(raw)==size and _digest(raw)==digest,"Xiang summary identity mismatch")
    obj=json.loads(raw)
    require(type(obj) is dict and source.encode(obj)==raw,"noncanonical Xiang JSON")
    return obj


def _close(a,b):
    return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)


def load_xiang_vector_source_projection(root,receipt_sha=RECEIPT_SHA):
    require(receipt_sha==RECEIPT_SHA,"untrusted Xiang receipt identity")
    root=Path(os.path.abspath(root))
    result=_json(root,"result.json",12257,RESULT_SHA)
    receipt=_json(root,"receipt.json",181,RECEIPT_SHA)
    entry=_file(ROOT,"benchmarks/xiang_vector_source_measurement.py")
    require(Path(source.__file__).resolve()==entry
            and _digest(entry.read_bytes())==result["entry_sha256"]==ENTRY_SHA
            and receipt=={"result_sha256":RESULT_SHA,"source_pdf_sha256":source.PDF_SHA},
            "Xiang canonical entry/source receipt mismatch")
    audit=result["source_audit"]
    require(result["doi"]==source.DOI and result["source_license"]=="CC BY 4.0"
            and audit["pdf_sha256"]==source.PDF_SHA
            and audit["raw_extract_sha256"]==source.EXTRACT_SHA
            and audit["raw_extract_bytes"]==55995
            and len(audit["controls"])==16 and {x[0] for x in audit["controls"]}=={4,7}
            and audit["typed_transcription_sha256"]==_digest(source.NOTE.encode())
            and result["decoder_version"]=="1.26.6"
            and all(result[k] is False for k in ("source_ffnn_weights_available",
                    "source_hardware_raw_available","source_original_numerical_reproduction",
                    "hardware_acceptance")),"Xiang source/scope mismatch")
    spec=result["display_spectrum"]
    require([r["condition"] for r in spec]==["before","after"],"Xiang spectrum inventory mismatch")
    harmonics,bars,guards=[],[],[]
    for i,row in enumerate(spec):
        h=row["harmonics"]
        b=row["bars"]
        require(row["vertex_count"]==10000 and .09998<row["display_time_end_s"]<.1
                and [r["order"] for r in h]==[1,4,5,7]
                and [r["label_order"] for r in b]==[1,5,7]
                and row["source_text_5th_pct"]==[.36,.03][i]
                and row["source_text_7th_pct"]==[5.23,1.5][i],
                "Xiang harmonic source scope mismatch")
        for r in h:
            require(_close(r["index_ratio_pct"],100*r["index_dft_a"]/h[0]["index_dft_a"])
                    and _close(r["piecewise_ratio_pct"],100*r["piecewise_time_integral_a"]
                               /h[0]["piecewise_time_integral_a"])
                    and r["compiler_fft_complex_difference_a"]<1e-11,
                    "Xiang harmonic parity mismatch")
            harmonics.append([row["condition"],r["order"],f"{r['index_dft_a']:.6f}",
                              f"{r['index_ratio_pct']:.4f}",f"{r['piecewise_ratio_pct']:.4f}"])
        for r in b:
            require(_close(r["ratio_pct"],100*r["bar_a"]/b[0]["bar_a"])
                    and abs(r["outline_a"]-r["bar_a"])<5e-5,"Xiang vector bar mismatch")
            reported={5:row["source_text_5th_pct"],7:row["source_text_7th_pct"]}.get(r["label_order"],100.)
            bars.append([row["condition"],r["label_order"],f"{r['bar_a']:.6f}",
                         f"{r['ratio_pct']:.4f}",reported])
        require(abs(b[1]["bar_a"]-h[1]["index_dft_a"])<4e-6
                and row["bar5_minus_fourth_a"]==b[1]["bar_a"]-h[1]["index_dft_a"]
                and row["bar5_minus_fifth_a"]==b[1]["bar_a"]-h[2]["index_dft_a"],
                "Xiang reported bar order ambiguity mismatch")
        variants=row["coordinate_guard_variants"]
        require([r["coordinate_guard_pt"] for r in variants]==[.003,.03],
                "Xiang coordinate guard inventory mismatch")
        for r in variants:
            lower=min(h[2]["index_dft_a"],h[2]["piecewise_time_integral_a"])-r["path_amplitude_guard_a"]
            separate=lower > b[1]["bar_a"]+r["bar_amplitude_guard_a"]
            require(separate==r["fifth_lower_exceeds_bar5_upper"],
                    "Xiang guarded comparison mismatch")
            guards.append([row["condition"],r["coordinate_guard_pt"],
                           f"{r['path_amplitude_guard_a']:.6f}",
                           f"{r['bar_amplitude_guard_a']:.6f}","分离" if separate else "未决"])
    require([r[-1] for r in guards]==["分离","分离","分离","未决"],
            "Xiang broad source uncertainty lost")
    change=result["display_spectrum_change"]
    for k,order in ((2,5),(3,7)):
        a,b=spec[0]["harmonics"][k],spec[1]["harmonics"][k]
        require(_close(change[f"order{order}_absolute_reduction_pct"],
                       100*(1-b["index_dft_a"]/a["index_dft_a"]))
                and _close(change[f"order{order}_relative_reduction_pct"],
                           100*(1-b["index_ratio_pct"]/a["index_ratio_pct"])),
                "Xiang harmonic change arithmetic mismatch")
    require(_close(change["fundamental_increase_pct"],100*(spec[1]["harmonics"][0]["index_dft_a"]
                                                          /spec[0]["harmonics"][0]["index_dft_a"]-1)),
            "Xiang fundamental amplitude change mismatch")
    ids=result["identification_display"]
    require([r["name"] for r in ids]==[v[1] for v in source.ID_PLOTS]
            and all(r["reported_in_terminal_guard"] is True for r in ids),
            "Xiang identification inventory/terminal scope mismatch")
    pos=result["position_display"]
    require([r["condition"] for r in pos]==["nominal","online_identified"]
            and all(r["top_clipped_group_count"]==4 and r["top_axis_rad"]==.2
                    and len(r["group_time_apertures_s"])==4
                    and [v["x_exclusion_pt"] for v in r["nonclipped_display_only"]]==[.25,.5,1.,2.]
                    for r in pos),"Xiang clipped display evidence mismatch")
    return {"harmonics":harmonics,"bars":bars,"guards":guards,"change":change,"ids":ids,"pos":pos}


def _table(headers,rows):
    def cells(tag,values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
    return ("<div style='overflow-x:auto'><table><thead><tr>"+cells("th",headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+cells("td",row)+"</tr>" for row in rows)
            +"</tbody></table></div>")


def render_local_xiang_vector_source(view):
    h=_table(["条件","实际显示路径谐波阶","DFT系数 A","归一化%","坐标积分%"],view["harmonics"])
    b=_table(["条件","原柱标签","柱系数 A","柱比例%","论文描述%"],view["bars"])
    guards=_table(["条件","坐标保护pt","路径幅值保护A","柱幅值保护A","5阶路径与标5柱分离"],view["guards"])
    c=view["change"]
    change=_table(["谐波","绝对幅值变化%","归一化比例变化%"],
                  [["基波",f"+{c['fundamental_increase_pct']:.2f}","不适用"],
                   *[[n,f"−{c[f'order{n}_absolute_reduction_pct']:.2f}",
                      f"−{c[f'order{n}_relative_reduction_pct']:.2f}"] for n in (5,7)]])
    ids=_table(["条件/信号","半额定可见阈值 s","时间保护 s","1.75–2s 显示包络","报告终值"],
               [[r["name"],f"{r['first_visible_half_nominal_s']:.4f}",
                 f"±{r['display_x_guard_s']:.4f}",
                 " / ".join(f"{v:.4f}" for v in r["terminal_1p75_2s_visible_range"]),
                 r["reported_terminal"]] for r in view["ids"]])
    pos=_table(["条件","上边界 rad","触边组数","有限横向排除后的显示最大值 rad","论文报告 rad"],
               [[r["condition"],r["top_axis_rad"],r["top_clipped_group_count"],
                 " / ".join(f"{v['remaining_path_max_abs_rad']:.5f}" for v in
                            r["nonclipped_display_only"]),r["reported_max_rad"]]
                for r in view["pos"]])
    return f"""<section id="local-xiang-vector-source" class="local-paper-evidence">
<h2>Xiang：原论文矢量波形与频谱、辨识启动、位置误差的独立核验</h2>
<p>Xiang/Zhou/Wang，DOI {source.DOI}，CC BY4.0。不同于此前图13/14静态校准和合成DFT实验。
原PDF精确绑定；严格提取因4/7页16个控制字形拒绝，独立视觉转录DFT公式并编译，
不清洗或替换原文。<strong>仅为源图显示几何核验，不是作者原始采样、控制器/FFNN复现或硬件验收。</strong></p>
<h3>Fig15/16：矢量显示的独立频谱</h3>
<p>20Hz、0.1s两周期的每条源图红色矢量线含10000个绘图顶点；顶点不是硬件原始采样点，
不能推断原采样率。OEAL限制编译器对显示索引DFT项求和，独立FFT和实际矢量时间坐标分段积分交叉核查。
不补齐末尾未知路径，也不导出重画波形。系数为双边DFT归一化幅值，非峰峰值。</p>{h}{b}
<p>标为5阶的两组柱幅值与显示路径4阶系数差仅约3.4/3.1µA，不与中心5阶系数吻合；
补偿后柱比例约0.3005%，原文0.03%。可能有选频、绘图、窗口或小数位语义差异，不推断作者错误。</p>{guards}
<p>坐标中心保护含有界末段；不是统计置信区间。较宽0.03pt保护下补偿后的5阶分离未决，
不能把精细几何匹配冒充原始测量证实。</p>{change}
<p>基波增加约35.5%，归一化比例改善不等同于绝对谐波减小。</p>
<h3>Fig17–19：显示启动与终值窗口</h3>
<p>R单位Ω，L单位mH。源文10kHz、200Hz注入、20000点。下表首个半额定显示阈值不是编码器
触发、实际控制启用或延迟测量。六项论文终值均在显示末端保护范围内，不代表完整原始辨识复现。</p>{ids}
<h3>Fig20：位置误差显示上边界与有限排除</h3>
<p>每张图四组红色路径触及+0.2rad显示边界，未知是否源绘图相位绕回、截幅或指标窗口。
为另一个显示指标，围绕触边组分别排除0.25/0.5/1/2pt，保留其余路径最大值，非硬件尖峰。</p>{pos}
<p>作者报告.052/.041rad不能由可见路径全局最大值直接证实。源采样原件、计量窗口、
FFNN权重、控制/观察器实际模型仍缺；不推断作者错误，不宣称硬件或完整结果通过。</p>
<p><small>PDF SHA-256：{source.PDF_SHA}<br>原提取 SHA-256：{source.EXTRACT_SHA}<br>
结果 SHA-256：{RESULT_SHA}<br>收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    html=render_local_xiang_vector_source(load_xiang_vector_source_projection(args.root))
    with args.out.open("x",encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>Xiang 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__=="__main__":
    main()
