"""Private source-locked Haddadin Fig7–8 numerical projection, no vector replay."""

import io
import json
import zipfile
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tro.2017.2723903"
ROW_SHA = "afd260ee92ff48ce7ab5cceb3e3cf2ed5c0efc380232d187d9b94d53495d4fd4"
RESULT_SHA = "592e3f847a8f110b81f8f4e1d720c5f12a4e33e243602a20f5b8f01a56294343"
CODE_SHA = "b9982082a20f0bcbdac35a3fe12781617474bb257b82d1a4422348644355551d"
NOTE_SHA = "00c1fbdd15ac61d705e7317dfa9dad7637a2e4502be127f8065b8f65dc4c8975"
ZIP_SHA = "56155cd4e0d0ed669e8fa6f4d4cada09013f1ad2a4359ad95306298780effdae"
PDF_SHA = "9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f"
MEMBER = "papers/2017_Haddadin_robot-collisions.pdf"
EFFECTS = (
    ("torque_delay_1ms", "转矩延迟1ms"),
    ("torque_filter_300Hz", "转矩滤波300Hz"),
    ("velocity_filter_300Hz", "速度滤波300Hz"),
    ("hysteresis_0.2Nm", "迟滞0.2Nm"),
    ("harmonic_drive_0.2Nm_flat_segment", "谐波减速器0.2Nm（平直显示段）"),
    ("friction_0.4Nm", "摩擦0.4Nm标记"),
    ("friction_0.6Nm", "摩擦0.6Nm标记"),
)


def validate(r):
    require(
        r["doi"]==DOI and r["runner_sha256"]==CODE_SHA and r["source_note_sha256"]==NOTE_SHA
        and r["source_archive_sha256"]==ZIP_SHA and r["source_pdf_sha256"]==PDF_SHA
        and r["scope"]==(
            "source display geometric peak intervals and single-effect marker labels only"
        )
        and r["fig8_metric_unspecified"] is True and r["fig8_friction_0.5_not_marker"] is True
        and sorted(r["fig8_display_ordinate_Nm"])==sorted(k for k,_ in EFFECTS)
        and [x["axis"] for x in r["fig7"]]==list(range(1,8))
        and [x["path_split_count"] for x in r["fig7"]]==[0,1,0,1,0,0,0],
        "reviewed Haddadin Fig7–8 scope differs",
    )
    for window in ("perturbed","full_perturbed_display"):
        require([x["windows"][window]["ordering"] for x in r["fig7"]]
                ==["velocity_lower"]*4+["momentum_lower"]*3,"Haddadin peak ordering differs")
    require([x["windows"]["pre"]["ordering"] for x in r["fig7"]]==["overlap_unresolved"]*7
            and [x["windows"]["post"]["ordering"] for x in r["fig7"]]
            ==["overlap_unresolved","momentum_lower"]+["overlap_unresolved"]*5,
            "Haddadin unperturbed display intervals differ")
    return r


def _archive(path):
    p=Path(path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==10485782,
            "exact unlinked private Haddadin archive required")
    with p.open("rb") as f:
        raw=f.read(10485783)
    require(len(raw)==10485782 and _digest(raw)==ZIP_SHA,"Haddadin archive differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        i=z.getinfo(MEMBER)
        require(i.file_size==2124082 and z.namelist().count(MEMBER)==1,
                "Haddadin archive member differs")
        with z.open(i) as f:
            pdf=f.read(2124083)
    require(len(pdf)==2124082 and _digest(pdf)==PDF_SHA and pdf.startswith(b"%PDF-"),
            "Haddadin source PDF differs")


def load_haddadin_perturbation_projection(path,result_sha,archive,historical):
    require(type(historical) is dict and document_hash(historical)==ROW_SHA,
            "canonical Haddadin classic8.1 differs")
    require(result_sha==RESULT_SHA,"reviewed Haddadin Fig7–8 aggregate required")
    p=Path(path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==9324 and _digest(raw)==RESULT_SHA,"Haddadin aggregate differs")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Haddadin aggregate")
    for rel,pin in (("benchmarks/classic_haddadin_perturbation.py",CODE_SHA),
                    ("benchmarks/classic_haddadin_perturbation.md",NOTE_SHA)):
        require(_digest(_file(ROOT,rel).read_bytes())==pin,"Haddadin reviewed source/code differs")
    _archive(archive)
    return validate(r)


def span(v):
    return f"{v[0]:.3f}…{v[1]:.3f}"


def render_local_haddadin_perturbation(r):
    validate(r)
    out=[
        '<section class="local-paper-evidence" data-local-evidence="haddadin-perturbation" '
        'data-evidence-scope="exact-source geometric-display-interval">',
        "<h4>Haddadin 经典8.1 · Fig7–8 扰动残差显示区间</h4>",
        "<p>已核对21页作者实验室副本与私有ZIP成员；Fig7/8印刷p1304、"
        "源条件§VII-B Observer Errors and Thresholding p1306。"
        "具体再分发许可未核实，不附图像或源原件。"
        "源LWR III柔性关节模型、真实逐轴轨迹/测量、噪声序列不齐备。</p>",
        f"<p>聚合 <code>{RESULT_SHA}</code><br>原文 <code>{PDF_SHA}</code>"
        f"<br>代码 <code>{CODE_SHA}</code><br>范围 <code>{NOTE_SHA}</code></p>",
        "<p>Fig7 τext=0、观测增益25/s，目标位置正弦幅值0.6rad，"
        "逐轴频率范围0.75–1.6rad/s；扰动1&lt;t&lt;4s。蓝实线速度观测器，"
        "橙虚线动量观测器。比较选定时窗显示向量中心线的max |μ|（Nm），"
        "不是有符号最大值、均值、RMS或检测阈值。各轴纵标不同，"
        "独立轴端±0.5 PDF点、半线宽0.375，时间内/外窗构造保守区间。"
        "2/4轴动量显示轨迹有小间断，不补线，虚线中心线不保证实际有墨迹。"
        "图外或被裁剪峰值未知。</p>",
        "<table><thead><tr><th>轴</th><th>1.1–3.9s 速度 Nm</th>"
        "<th>1.1–3.9s 动量 Nm</th><th>区间比较</th></tr></thead><tbody>",
    ]
    for x in r["fig7"]:
        p=x["windows"]["perturbed"]
        verdict="速度较低" if p["ordering"]=="velocity_lower" else "动量较低"
        out.append(f"<tr><td>{x['axis']}</td><td>{span(p['velocity_Nm'])}</td>"
                   f"<td>{span(p['momentum_Nm'])}</td><td>{verdict}</td></tr>")
    out +=[
        "</tbody></table><p>内部扰动窗以及1–4s全显示窗均为1–4轴速度峰值较低、"
        "5–7轴动量较低（区间分离）。源称3/4轴可比，本峰值指标下有序并非证实论文错误。"
        "扰动前0.1–0.9s全部重叠；扰动后4.1–4.9s仅2轴动量较低，其余六轴重叠，"
        "不是稳态或恢复时间认证。图示区间不是置信区间。</p>",
        "<p>Fig8 为单效应仿真，无测量噪声，纵标μ2 [Nm]未明示峰值、RMS或其他汇总；"
        "下列仅匹配已标示条件的图示纵坐标（频率图纵轴为对数）。"
        "源合成条件摩擦0.5Nm不恰为图中标记，保留邻近0.4/0.6Nm。</p>",
        "<table><thead><tr><th>单效应条件</th><th>显示纵标Nm</th></tr></thead><tbody>",
    ]
    for key,label in EFFECTS:
        out.append(f"<tr><td>{label}</td><td>{span(r['fig8_display_ordinate_Nm'][key])}</td></tr>")
    out +=[
        "</tbody></table><p>不插值源0.5Nm，不相加单效应，不直接等同Fig7的max |μ|。"
        "保留源关于滤波和延迟影响的定性说明；不建立普适敏感性排序。"
        "旧Fig6/经典投影研究不变；本轮不是原机器人模型、碰撞估计、"
        "安全阈值或完整论文与硬件验收，不晋升科学状态。</p></section>",
    ]
    return "".join(out)
