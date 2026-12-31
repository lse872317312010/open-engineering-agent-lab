"""Private source-locked Wensing Fig10 numeric projection; no PDF parsing."""

import io
import json
import zipfile
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tro.2016.2640183"
ROW_SHA = "b771e2c91c78086c6f475040fcff8d985d55509001cca8d72a167e6014875504"
MANIFEST_SHA = "fb05408573f9ebfde85ef81f85fbeb3a5c3d0c45bd456567005cac0637de6c69"
HISTORICAL_SHA = "07fe9cee06e9f8b3ebbd8b302a2a5d3b32c7838984768f822fa6560870291bcd"
RESULT_SHA = "39e668f6a9be30f9719ddce1a20c5a27f7bbf93f2ed549aa6874604b677ba10f"
CODE_SHA = "f68a914b49f2aeb16520d76995626bc4f6d63cee0cfec049cf6a99cd514fa9d5"
NOTE_SHA = "cdd110431a52e774377da1c370e5b3e7972e5d5e4805e6261279708115d97af3"
ZIP_SHA = "56155cd4e0d0ed669e8fa6f4d4cada09013f1ad2a4359ad95306298780effdae"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
MEMBER = "papers/2017_Wensing_Cheetah_author-proof.pdf"


def validate(r):
    require(
        r["doi"] == DOI and r["runner_sha256"] == CODE_SHA
        and r["source_note_sha256"] == NOTE_SHA
        and r["source_archive_sha256"] == ZIP_SHA
        and r["source_pdf_sha256"] == PDF_SHA and r["source_pdf_bytes"] == 4871537
        and r["scope"] == ("source display and matrix necessity only; "
                           "no reconstructed robot or hardware")
        and len(r["rows"]) == 35 and r["relation_counts"] == {
            "resolved_order": 102, "overlap_unresolved": 3}
        and r["visible_diagonal_hypothesis_rows"] == 35
        and r["diagonal_equality_compatible_rows"] == 26
        and r["raw_graphical_box_outside_unit_count"] == 4,
        "reviewed Wensing Fig10 scope differs",
    )
    return r


def _archive(path):
    p = Path(path).absolute()
    require(p.resolve() == p and p.is_file() and p.stat().st_size == 10485782,
            "exact unlinked private Wensing archive required")
    with p.open("rb") as f:
        raw = f.read(10485783)
    require(len(raw) == 10485782 and _digest(raw) == ZIP_SHA,
            "Wensing archive differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        i = z.getinfo(MEMBER)
        require(i.file_size == 4871537 and z.namelist().count(MEMBER) == 1,
                "Wensing member identity differs")
        with z.open(i) as f:
            pdf = f.read(4871538)
    require(len(pdf) == 4871537 and _digest(pdf) == PDF_SHA and pdf.startswith(b"%PDF-"),
            "Wensing PDF identity differs")


def load_wensing_imf_projection(path, result_sha, archive, row, manifest, historical):
    require(
        type(row) is dict and document_hash(row) == ROW_SHA
        and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA
        and type(historical) is dict and document_hash(historical) == HISTORICAL_SHA,
        "canonical Wensing classic8.2 differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wensing Fig10 aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 28197 and _digest(raw) == RESULT_SHA, "Wensing aggregate differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "noncanonical Wensing aggregate")
    for rel, pin in (("benchmarks/classic_wensing_imf_fig10.py", CODE_SHA),
                     ("benchmarks/classic_wensing_imf_fig10.md", NOTE_SHA)):
        require(_digest(_file(ROOT, rel).read_bytes()) == pin, "Wensing reviewed code differs")
    _archive(archive)
    return validate(r)


def render_local_wensing_imf(r):
    validate(r)
    out = [
        '<section class="local-paper-evidence" data-local-evidence="wensing-imf-fig10" '
        'data-evidence-scope="exact-author-proof source-display-interval matrix-necessity">',
        "<h4>Wensing 经典8.2 · Fig10 IMF 与方向 IMF 必要不等式</h4>",
        "<p>已核对14页作者校样及私有原件；Eq32–36、Fig10（PDF索引8）。"
        "整体IMF与x/y/z方向IMF均为无量纲，膝角为rad。源内5组模型、"
        "七个内部角度共35个显示位置，左右坐标轴独立标定，轴端与笔画各±0.5 PDF点。"
        "遮挡图例区拒绝读取；不重建全曲线或作者CAD矩阵。</p>",
        f"<p>PDF <code>{PDF_SHA}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>范围 <code>{NOTE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>条件：锁定惯量L正定，自由惯量F满足0&lt;F≤L，S=L−F。"
        "IMF=det(S)/det(L)，等于对称相似矩阵的[0,1]特征值乘积，"
        "不超过最小特征值；所有同一物理方向的DIMF=xᵀSx/(xᵀLx)不小于该最小值。"
        "非奇异坐标变换同时对L、S作合同变换，方向按C⁻¹变换；"
        "不能把新坐标轴本身当作不变的物理方向。</p>",
        "<p>105项必要比较：102区间明确有序，3重叠未辨（StarlETH 0.25rad z，"
        "2.75/3rad x），无分离区间反例。读图区间不是置信区间，"
        "也不证明全部源工况。4个原始图示框轻微越过[0,1]，原框保留；"
        "仅对角假设运算按该物理范围裁定。</p>",
        "<p>若两个矩阵在所选物理轴同时对角，三方向DIMF之积等于IMF；"
        "35个可见位置仅26相容、9区间分离，不能据此认定作者矩阵或论文错误。"
        "两个一般性正矩阵例子各自的矩阵对均可交换，但在物理轴不同时对角："
        "IMF 0.128、方向积0.144；IMF 0.128、方向积0.096。"
        "乘积既可高估也可低估。合同变换数值误差≤1.12e−16，"
        "不表示源机器人矩阵已获得。</p>",
        "<p>源90%与52%为实际与假想SEA模型的构型平均比较，权重/支持集未知，"
        "不做任意角度平均。原Fig4/5、Fig11、Fig13–15与SEA端口证据不变。"
        "仅源图显示与数学必要条件，不是新的机器人动力学、碰撞安全、"
        "完整论文复现或硬件验收。</p></section>",
    ]
    return "".join(out)
