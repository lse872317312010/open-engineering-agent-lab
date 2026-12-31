"""Private Chen DC-link display bounds, never author waveform or runtime replay."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI="10.3390/app16105087"
ROW_SHA="b2ee3c491d7383a52150e765def1f05d6297db8aae27b060b2479ef9d0d0e9b4"
MANIFEST_SHA="6435ecc398fe6b4de3661007c65a19b99896d7c23ec6dae870be913d93bfd797"
RESULT_SHA="04bf6c425e141099f7c00113419a8897a952b4313449c971b6afcb514e6b754f"
CODE_SHA="f7b6cbdce8b29cf3ec06b2460692210506a6ad5d40f3844214c325d5d682550f"
PDF_SHA="dc7fdb2eeed5f9d58f969b9d6a0a9ce015e873542d2a68313226a48623f45ffe"
ROOT=Path(__file__).resolve().parents[2]
ENTRY="benchmarks/chen_dclink_display.py"
PINS={
    "benchmarks/chen_dclink_deadtime.py":
        "c308fd5a844e7dc8f7355e86a492e354953f4e27fe192e8db12d126881b42a78",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
PAGES={
    "16":"689a6680b2bffba1c8883a6d669fe10ac093e33b697133f2a006183baae82fd5",
    "17":"b0c29d6dacb7efdff604311798a470d843a81fc695128c3979b477a43c90254e",
}


def validate(r):
    require(r["doi"]==DOI and r["source_sha256"]==PDF_SHA
            and r["source_license"]=="CC BY 4.0" and r["page_render_sha256"]==PAGES
            and r["runner_sha256"]==CODE_SHA and r["core_pins"]==PINS
            and r["cross_chart_alignment_nominal_anchor_not_exact_torque"] is True
            and r["source_black_marker_series_not_independently_resolved"] is True
            and all(r[k] is False for k in ("source_synchronous_samples_available",
                    "source_relative_denominator_confirmed","source_original_hardware_reproduced",
                    "source_scientific_acceptance","independent_hardware")),
            "Chen display source/scope differs")
    cases=r["cases"]
    require([x["figure"] for x in cases]==[16,17,18,19]
            and all(c["actual_reference_readable"]==0 for c in cases),
            "Chen display marker inventory differs")
    for c,blue,red,black in zip(cases[:3],(1.89,2.04,1.99),(7.51,10.33,16.21),
                               (1.74,2.33,1.72),strict=True):
        require(c["source_claims_percent"]==dict(blue=blue,red=red,black_label=black)
                and len(c["conditional_derived_reference_agreement"])==4
                and all(x["conditional_derived_reference_overlap"]
                        for x in c["conditional_derived_reference_agreement"]),
                "Chen displayed source or derived reference differs")
        for color,claim in (("blue",blue),("red",red)):
            v=c["maxima"][color]
            lo,hi=v["maximum_readable_abs_interval"]
            require(v["readable"]==v["total_anchors"]==21 and v["unreadable"]==0
                    and lo<=claim<=hi,"Chen discrete source max aperture differs")
        require(c["maxima"]["blue"]["maximum_readable_abs_interval"][1]<3.,
                "Chen proposed display guard differs")
    c=cases[-1]
    require(c["maxima"]["red"]["total_anchors"]==11 and c["maxima"]["red"]["readable"]==9
            and c["maxima"]["red"]["unreadable"]==2
            and c["maxima"]["red"]["maximum_readable_abs_interval"][1]<2.
            and [x["anchor"] for x in c["relative"]["red"]
                 if x["status"]!="readable_colored_marker"]==[2,3]
            and not c["conditional_derived_reference_agreement"],
            "Chen near-zero display coverage differs")
    for k in (0,4):
        x=next(a for a in c["denominator_cases"] if a["anchor"]==k)["ratio_overlaps"]
        require(x["derived_reference_signed"] is True and x["derived_reference_abs"] is False
                and x["estimate_signed"] is True and x["estimate_abs"] is False,
                "Chen negative-current denominator counterexample differs")
    x=next(a for a in cases[2]["denominator_cases"] if a["anchor"]==5 and a["series"]=="red")
    require(x["ratio_overlaps"]["derived_reference_signed"] is True
            and x["ratio_overlaps"]["estimate_signed"] is False,
            "Chen conventional estimate-denominator negative differs")


def load_chen_display_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA and type(manifest) is dict
            and document_hash(manifest)==MANIFEST_SHA,"canonical Chen catalog/manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Chen display result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==302735 and _digest(raw)==RESULT_SHA,"Chen display aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Chen display aggregate")
    validate(r)
    p=Path(pdf_path).absolute()
    # This exact PDF exceeds the general 4MiB artifact helper, not the source limit.
    require(p.is_file() and p.resolve()==p and p.stat().st_size==6556756,
            "exact unlinked Chen publisher PDF required")
    pdf=p.read_bytes()
    require(len(pdf)==6556756 and pdf.startswith(b"%PDF-") and _digest(pdf)==PDF_SHA,
            "exact Chen publisher PDF identity differs")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,"Chen runner/core identity differs")
    return r


def render_local_chen_display(r):
    validate(r)
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="chen-dclink-display">',
        "<h4>Chen · DC母线电流 Fig.16–19 离散显示误差及分母边界</h4>",
        "<p>正式版PDF CC BY 4.0，本次核对已审核源/代码/数值聚合，"
        "不解码原图、重跑开关PWM或重建原始波形。Fig.16–18蓝=3µs提出方法，"
        "黑=1.5µs提出方法，红=传统；Fig.19红为3µs提出方法误差。"
        "原文称绝对误差的曲线有正负，保留术语冲突。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>三色阈值、厚标记支持、排除图例和最大值文字；±3px定位与±1px轴校准。"
        "显示区间不是实验置信区间，锚点按图标顺序名义扭矩配对，非精确扭矩或同步采样。</p>",
        "<table><thead><tr><th>rpm或近零</th><th>方法</th><th>可读/选定</th>"
        "<th>可读绝对相对误差最大区间 %</th><th>源标签 %</th></tr></thead><tbody>",
    ]
    def it(x):
        return "不可读" if x is None else f"[{x[0]:.4f},{x[1]:.4f}]"
    for c,speed in zip(r["cases"],("500","1000","1800","1000/近零"),strict=True):
        for color,v in c["maxima"].items():
            claim=c["source_claims_percent"].get(color,c["source_claims_percent"].get("red_limit"))
            method="3µs" if color=="blue" or c["figure"]==19 else "传统"
            parts.append(f"<tr><td>{speed}</td><td>{method}</td>"
                         f"<td>{v['readable']}/{v['total_anchors']}</td>"
                         f"<td>{it(v['maximum_readable_abs_interval'])}</td><td>{claim:g}</td></tr>")
        if c["figure"]<19:
            parts.append(f"<tr><td>{speed}</td><td>1.5µs</td><td>未独立读点</td>"
                         "<td>未知</td>"
                         f"<td>{c['source_claims_percent']['black_label']:g}</td></tr>")
    parts += [
        "</tbody></table><p>三速范围蓝红全部21个可读离散标记覆盖对应源标签，"
        "3µs蓝色所选标记上界&lt;3%，不代表连续真实最大值。1000rpm黑色1.5µs"
        "标签2.33%不同于3µs 2.04%；未独立解析黑色标记，不合并。"
        "近零9/11可读，名义−6/−4Nm两点歧义，不能认证全部±2%。</p>",
        "<p>独立参考绿色/采样红色在15+11选定锚点0可读，"
        "遮挡/歧义不能用估计替代真实测量。条件 E=估计−参考，"
        "由估计−E推导的两个参考区间在12非零锚点重叠，仍是条件推导。"
        "Fig.18名义20Nm传统方法使用估计作分母不交叠、推导参考作分母交叠。"
        "Fig.19名义−10/−2Nm带符号分母两候选交叠、绝对值分母不交叠；"
        "正值不能区分。名义−2/0Nm蓝估计跨负/正间隔，未观察实际零电流样点。"
        "500rpm零载传统分母区间触及条件0.1A保护，未判定。"
        "原文真实同步样本、误差分母和硬件均未恢复；无原论文或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
