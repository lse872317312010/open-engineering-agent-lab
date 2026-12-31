"""Private Fig12 manual-source interval projection, no figure or native replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT=Path(__file__).resolve().parents[2]
DOI="10.1109/60.900501"
ROW_SHA="2a15b8f6b4bb5c442b2c1fe98156bfd00152a8122d024bdbb351d824e9b7a45a"
MANIFEST_SHA="63bc44cf73060976d679429343f95aebadfe9f50d44f40588ab4b551129d70a8"
HISTORICAL_SHA="6c7b0e2f8e444cf25e533a7277d39fd8fbe1a199dc2dd62c11e4d37bc7ea98ac"
RESULT_SHA="735a5f288a05fb0d8ef1529aa9afd1148680822d1df5a142fd5f1a574d935e85"
CODE_SHA="5080f68be3d3a8a1f02c614a4eb85c34bf5d3c93c96b3041836cbaca3858cb7a"
SOURCE_SHA="91bd38774c616a4389e2399d1369b7ca610e7212c3556085f447937bb82db1ce"
ENTRY="benchmarks/classic_zhu_slot_opening.py"
NOTE="benchmarks/classic_zhu_slot_opening.md"


def validate(r):
    require(
        r["doi"]==DOI and r["source_note_sha256"]==SOURCE_SHA
        and r["runner_sha256"]==CODE_SHA
        and r["source_kind"]==(
            "two independent manual reads of institutional web-rendered PDF, no binary"
        )
        and r["scope"]==(
            "source display interval arithmetic only; no FEM, reconstructed waveform or hardware"
        )
        and r["Ct"]=={"12/4":4,"6/4":2,"9/8":1},
        "Zhu Fig12 source and scope differs",
    )
    require(
        len(r["readings"])==9 and len(r["same_width"])==3 and len(r["cross_width"])==3
        and [(x["width_mm"],x["geometry"]) for x in r["readings"]]
        ==[(w,g) for w in (2,3,4) for g in ("12/4","6/4","9/8")]
        and all(x["two_ratio_compatible"] and x["half_ratio_compatible"]
                and x["upper_strictly_above_mid"] for x in r["same_width"])
        and [x["mid_strictly_above_low"] for x in r["same_width"]]==[False,True,True]
        and [x["exact_linear_width_ratio_compatible"] for x in r["cross_width"]]
        ==[False,False,True]
        and [x["adjacent_increase_resolved"] for x in r["cross_width"]]
        ==[[True,True],[True,True],[False,False]]
        and all(x["endpoint_increase_resolved"] for x in r["cross_width"])
        and not any(x["exact_width_independent_ratio_compatible"] for x in r["cross_width"]),
        "Zhu Fig12 ratio and ambiguity differs",
    )
    return r


def load_zhu_slot_opening_projection(path,result_sha,row,manifest,historical):
    require(
        type(row) is dict and document_hash(row)==ROW_SHA
        and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA
        and type(historical) is dict and document_hash(historical)==HISTORICAL_SHA,
        "canonical Zhu classic4.4 differs",
    )
    require(result_sha==RESULT_SHA,"reviewed Zhu Fig12 aggregate required")
    p=Path(path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==6346 and _digest(raw)==RESULT_SHA,"Zhu Fig12 aggregate differs")
    r=json.loads(raw)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
        "noncanonical aggregate",
    )
    for rel,pin in ((ENTRY,CODE_SHA),(NOTE,SOURCE_SHA)):
        require(_digest(_file(ROOT,rel).read_bytes())==pin,"Zhu Fig12 reviewed source/code differs")
    return validate(r)


def span(x):
    return f"{x[0]:.4f}…{x[1]:.4f}"


def render_local_zhu_slot_opening(r):
    validate(r)
    out=[
        '<section class="local-paper-evidence" data-local-evidence="zhu-slot-opening" '
        'data-evidence-scope="indexed-source manual-display-interval diagnostic">',
        "<h4>Zhu/Howe 经典4.4 · Fig12 槽口宽度峰值转矩的双人保守区间</h4>",
        "<p>White Rose机构PDF印刷p412、PDF索引6的在线渲染，"
        "两位独立读图者先盲读后合并。仅图示解析设计峰值齿槽转矩（Nm），"
        "槽口宽度（mm）；非峰峰值/实测。只取2、3、4mm内部位置，"
        "不取1/5mm端点，不重构曲线。旧精确PDF状态保留，本轮未取得原PDF字节、"
        "不附图像；数值区间为加宽读图不确定性而非统计置信区间。</p>",
        f"<p>数值说明 <code>{SOURCE_SHA}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>A采用宽墨迹带与独立轴端±2px不确定性，B独立目读保守区间；"
        "取两读数并集的外包络，而非取交集缩小误差。"
        "下表为原图读数的保守并集，不是源样本或新的仿真。</p>",
        "<table><thead><tr><th>宽度mm</th><th>槽/极</th>"
        "<th>A读图Nm</th><th>B读图Nm</th><th>并集Nm</th></tr></thead><tbody>",
    ]
    for x in r["readings"]:
        out.append(
            f"<tr><td>{x['width_mm']}</td><td>{x['geometry']}</td>"
            f"<td>{span(x['reviewer_A_Nm'])}</td><td>{span(x['reviewer_B_Nm'])}</td>"
            f"<td>{span(x['union_hull_Nm'])}</td></tr>"
        )
    out +=[
        "</tbody></table><p>Eq3经验槽极因子Ct=gcd(槽,极)，"
        "12/4→4、6/4→2、9/8→1。各宽度12/4>6/4均可由外包络区分；"
        "6/4>9/8仅3/4mm明确，2mm不辨。"
        "比例2及0.5在三个宽度均相容，不证明精确比例，也不建立普适幅值规律。</p>",
        "<table><thead><tr><th>宽度mm</th><th>12/4 : 6/4</th>"
        "<th>9/8 : 6/4</th><th>共同T/Ct相容区间Nm</th></tr></thead><tbody>",
    ]
    for x in r["same_width"]:
        out.append(
            f"<tr><td>{x['width_mm']}</td><td>{span(x['12_4_over_6_4'])}</td>"
            f"<td>{span(x['9_8_over_6_4'])}</td>"
            f"<td>{span(x['possible_common_Ct_coefficient_Nm'])}</td></tr>"
        )
    out +=[
        "</tbody></table><p>2→4mm宽度翻倍：",
    ]
    for x in r["cross_width"]:
        verdict="相容、未辨" if x["exact_linear_width_ratio_compatible"] else "不相容"
        out.append(
            f"{x['geometry']} 转矩比{span(x['doubling_width_torque_ratio'])}，"
            f"简单精确正比{verdict}；"
        )
    out +=[
        "三组均能区分2→4mm端点增加及拒绝与宽度无关的常数幅值；"
        "12/4和6/4的两段相邻增加均明确，9/8相邻增加仍不辨。"
        "无跨宽拟合、外推或新几何假设，不定性为作者错误。"
        "旧Fig2、3/5、9、10/11及谐波/斜极研究保持，不是FEM、"
        "原生电机仿真、原始论文数值或硬件验收。</p></section>",
    ]
    return "".join(out)
