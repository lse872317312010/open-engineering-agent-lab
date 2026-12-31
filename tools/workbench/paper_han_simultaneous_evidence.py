"""Private Han Eq26 algebraic epoch hypothesis, no PDF re-read or model replay."""
import json
from pathlib import Path

from benchmarks import classic_han_simultaneous as b
from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

# ruff: noqa: E501
DOI=b.DOI.lower()
ROW_SHA="53882396c582bbc3d5e973c7ec2ed297f6c712b868e1dc965461c0b0fffdef75"
MANIFEST_SHA="a8b6e8f17696fd534e6f7db39502b54dddf755354dc89a98ba2a594c294b0b72"
HISTORICAL_SHA="685f561515f685d51f018fa9504f28cd4264629fef41243a40f245fd12eb697d"
RESULT_SHA="4238f19ae9f03975102da12badf2789c799195805792c033cb86b2656f8b9a1a"
CODE_SHA="ad42612db0c90dc418eef6cee3016c363822d5c2097eb80447fc631ad653d81d"


def load_han_simultaneous_projection(result_path,result_sha,row,manifest):
    hist=[v for v in classic_inventory()[0] if v.get("id")=="2.4"]
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA
            and len(hist)==1 and document_hash(hist[0])==HISTORICAL_SHA
            and hist[0]["source_artifact_sha256"]==b.prior.SOURCE_SHA,
            "Han canonical/historical identity differs")
    require(result_sha==RESULT_SHA,"exact reviewed Han simultaneous result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==5485 and _digest(raw)==RESULT_SHA,"Han simultaneous reviewed result differs")
    for rel,digest in {"benchmarks/classic_han_simultaneous.py":CODE_SHA,**b.PINS}.items():
        require(_digest(_file(b.ROOT,rel).read_bytes())==digest,"Han reviewed code differs")
    r=json.loads(raw)
    require(b.canonical(r)==raw and r["schema"]=="oeal.classic-han-simultaneous/1"
            and r["doi"].lower()==DOI and r["runner_sha256"]==CODE_SHA and r["code_pins"]==b.PINS
            and r["prior_pdf_sha256"]==b.prior.SOURCE_SHA and r["source_url"]==b.SOURCE_URL
            and r["actual_new_native_segments"]==12003
            and all(r[k] is False for k in (
                "source_pdf_binary_reverified","prior_explicit_trajectories_replayed",
                "actual_author_order_known","original_numerical_acceptance","independent_hardware")),
            "Han simultaneous reviewed scope differs")
    require([(v["variant"],v["conditional_applied_limit"]) for v in r["rows"]]
            ==[("printed",None),("dimensional",None),("dimensional",2.)]
            and all(v["ticks"]==4000 and not v["stopped_scope"] for v in r["rows"])
            and r["rows"][-1]["clipped_ticks"]==3896,
            "Han conditional inventory differs")
    return r


def render_local_han_simultaneous(r):
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="han-simultaneous">',
        "<h4>Han Eq26 · 同拍代数闭合假设（非作者时序）</h4>",
        "<p>本次核验冻结结果、程序、历史与现行目录指纹；来源为机构公开PDF"
        "903页Eq26网页视觉核对，原PDF二进制本次未重新取得或核验。"
        "此前16种显式时序与两种d尺度、"
        "listed/b0=.5独立演化不吻合和raw反馈分支2.412s停止仍保留，"
        "本次未重跑或覆盖历史凭证。</p>",
        "<p>Eq26中更新z2依赖u，若同拍更新后再用z2计算e2和u，"
        "冻结旧态与本拍已测y可形成一维代数方程；不读取未来测量。"
        "内区a对速度斜率2h1，外区≤5h1/3，y=±d和a=±d切换连续；"
        "fhan及其裁剪给出非增、Lipschitz边界。"
        "在本条件h=.002s、h1=.008s、r=20、c=1、b0=b=1，"
        "两种d的标量收缩上界为 .0002 / .5；有限包络内唯一根，"
        "对称限幅不扩张。解代数方程不等于证明闭环稳定或还原作者时钟。</p>",
        "<p>两种尺度各一条未限幅轨迹及量纲候选±2实际反馈："
        "三条共12,000控制拍、12,003原生积分段；同原归一化二阶系统与参数，"
        "独立迭代/二分和同输入解析积分，不重新执行此前显式轨迹。"
        "同状态比较列仅为同一旧态的显式候选u差。</p>",
        "<table><thead><tr><th>尺度/条件</th><th>原参考 RMS</th><th>末1s RMS</th>"
        "<th>端点TD/位置</th><th>限幅拍数</th><th>峰值原始u</th>"
        "<th>同态listed/predict最大u差</th></tr></thead><tbody>",
    ]
    labels=("印刷d/不限幅","量纲候选d/不限幅","量纲候选d/±2")
    for v,label in zip(r["rows"],labels,strict=True):
        d=v["same_state_explicit_order_applied_u_difference_max"]
        parts.append(f"<tr><td>{label}</td><td>{v['raw_reference_rms']:.6f}</td>"
                     f"<td>{v['final_1s_rms']:.6g}</td>"
                     f"<td>{v['endpoint_td_position']:.6f}/{v['endpoint_position']:.6f}</td>"
                     f"<td>{v['clipped_ticks']}</td><td>{v['peak_raw_demand']:.4g}</td>"
                     f"<td>{d['listed']:.5g}/{d['predict']:.5g}</td></tr>")
    maxfp=max(v["fixed_point_residual_max"] for v in r["rows"])
    maxlocal=max(v["same_state_independent_u_max"] for v in r["rows"])
    maxplant=max(max(v["independently_evolved_position_speed_max"]) for v in r["rows"])
    maxsame=max(max(v["same_input_native_position_speed_max"]) for v in r["rows"])
    parts += [
        "</tbody></table><p>两尺度各20切换附近斜率检查；同态迭代/二分命令最大差"
        f"{maxlocal:.3g}，固定点残差{maxfp:.3g}。"
        f"原生同施加输入位置/速度最大数值差{maxsame:.3g}；"
        f"独立演化位置/速度最大数值差{maxplant:.3g}。"
        "这些为归一化条件量，不等于电机硬件单位。</p>",
        "<p>±2限幅条件3896拍，原始u峰值21；若在相同旧态错误用raw代替施加值"
        f"送回ESO，z2更新差最大{r['rows'][-1]['max_wrong_raw_feedback_z2_delta']:.3f}，"
        "这是局部输入端口反例，不是新增raw反馈轨迹或来源限幅策略。"
        "未推定真实作者时序、原始实验、全局稳定性或独立硬件验证；"
        "不发布原文/轨迹，不改四级门槛。</p></section>",
    ]
    return "".join(parts)
