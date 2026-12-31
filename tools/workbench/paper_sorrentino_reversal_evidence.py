"""Private measured Sorrentino reversal aggregate projection, no HDF5 decoding."""
import json
from pathlib import Path

from benchmarks import frontier_sorrentino_friction as fr
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/humanoids58906.2024.10769966"
ROW_SHA = "820c00540431534a8bfd5aab1e20d327f4bc76484ff62de303ea7cbeb488f368"
MANIFEST_SHA = "33a1fba6ffaf8003279dd1da3ca126556d8be370d8c273458848f181dabce906"
RESULT_SHA = "41bb9533d354e6e74fc3bec501ff9ccc92a39cc88302118d753cb4877ecd96ba"
CODE_SHA = "287635ee85d652cd2801e82c1888f95c3c8b1bc73a6555d4e8a36ca039842974"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/sorrentino_reversal_scope.py"
PINS = {
    "benchmarks/frontier_sorrentino_friction.py":
        "6b6b21e7f31f3c24d03f98907b5811b5915bf0baae1401a692a41c7eb5a8e7dc",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
MODELS = ("uncorrected","cv","scv_abs","helper","wrong_motor_velocity","wrong_ratio")


def validate(r):
    require(r["doi"]==fr.DOI and r["source"]==fr.SOURCE and r["repo"]==fr.REPO
            and r["commit"]==fr.COMMIT and r["dataset"]==fr.DATASET and r["revision"]==fr.REV
            and r["source_sha256"]=={k:v[1] for k,v in fr.PINS.items()}
            and r["runner_sha256"]==CODE_SHA and r["core_pins"]==PINS
            and r["source_is_author_preprint_not_vor"] is True
            and all(r[k] is False for k in ("source_joint_load_truth_available",
                    "model_fit_performed","original_pinn_recovered","original_closed_loop_acceptance",
                    "independent_hardware_acceptance")),
            "Sorrentino reversal source/scope differs")
    require(r["source_current_loop_hz"]==20000 and r["source_acquisition_hz"]==500
            and r["source_resampled_hz"]==1000 and r["signed_ratio"]==-160
            and r["kt_Nm_A"]==fr.KT and r["position_bin_rad"]==.05
            and r["absolute_speed_bin_rad_s"]==.05 and r["minimum_speed_rad_s"]==.02
            and r["accel_guards_rad_s2"]==[1.,10.],
            "Sorrentino reversal conditions differ")
    require(set(r["rows"])=={"sinusoid.mat","ramp.mat"},"Sorrentino source records differ")
    for g,e,p,u,er,nb in (("1.0",8160,2410,3340,32571,54),
                         ("10.0",20717,7692,5333,40384,94)):
        sine=r["rows"]["sinusoid.mat"][g]
        ramp=r["rows"]["ramp.mat"][g]
        c=sine["coverage"]
        cr=ramp["coverage"]
        require(sine["status"]=="matched" and c["eligible"]==e and sine["pair_count"]==p
                and c["matched_pairs"]==p and c["unmatched_eligible"]==u
                and c["samples"]==26354 and c["eligible"]==2*p+u
                and sine["chunks_with_pairs"]==2 and sine["motor_joint_sign_opposed_samples"]==2*p
                and sine["max_position_gap_rad"]<.05 and sine["max_abs_speed_gap_rad_s"]<.05
                and sine["compiled_probe_count"]==256 and sine["compiler_error_Nm"]<1e-12
                and len(sine["groups"])==nb and sum(x["pairs"] for x in sine["groups"])==p
                and ramp["status"]=="no_matches" and ramp["pair_count"]==0
                and cr["eligible"]==er and cr["unmatched_eligible"]==er
                and cr["samples"]==94275 and not ramp["groups"] and not ramp["summary"],
                "Sorrentino reversal matched coverage differs")
        for values in sine["summary"].values():
            require(set(values)==set(MODELS)
                    and all(values[m]["abs_odd_less_than_uncorrected"]==p
                            for m in ("cv","scv_abs","helper"))
                    and values["wrong_motor_velocity"]["modeled_negative_friction_power_samples"]
                    ==2*p
                    and values["wrong_motor_velocity"]["abs_odd_greater_than_uncorrected"]==p
                    and values["wrong_ratio"]["abs_odd_greater_than_uncorrected"]==p,
                    "Sorrentino reversal directional diagnostics differ")
        t=r["transfer"][g]
        require(t["common_bins"]==0 and t["sine_only_bins"]==nb and t["ramp_only_bins"]==0
                and all(v is None for item in t["model"].values() for v in item.values()),
                "Sorrentino reversal transfer must remain unavailable")


def load_sorrentino_reversal_projection(result_path,result_sha,source_root,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA and type(manifest) is dict
            and document_hash(manifest)==MANIFEST_SHA,
            "canonical Sorrentino catalog/manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Sorrentino reversal result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==179665 and _digest(raw)==RESULT_SHA,
            "Sorrentino reversal aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Sorrentino reversal aggregate")
    validate(r)
    root=Path(source_root).absolute()
    require(root.is_dir() and root.resolve()==root,"invalid Sorrentino exact source root")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,
                "Sorrentino runner/core identity differs")
    fr.source_identity(root)
    return r


def render_local_sorrentino_reversal(r):
    validate(r)
    rows=r["rows"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="sorrentino-reversal">',
        "<h4>Sorrentino · 实测电流构造努力代理，同块同位置/速率反向配对</h4>",
        "<p>作者arXiv V1版（非VOR）、作者仓库及BSD标记数据集版本锁定。"
        "20kHz电流环、500Hz原始采集、1kHz离线重采样不同。"
        "源头完整关节载荷真值与PINN未恢复；本次只核对数据字节/聚合/代码，不解码或重跑。</p>",
        f"<p>源PDF <code>{r['source_sha256']['article.pdf']}</code><br>"
        f"数据版本 <code>{r['revision']}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>位置与绝对速度按0.05rad/0.05rad/s分箱，速度≥0.02且&lt;10rad/s，"
        "原始电流绝对值&lt;10A，|加速度|&lt;1或10rad/s²。"
        "同原始数据块、同箱、正负方向按时间顺序不重复配对；不按残差选择、不跨块或文件。"
        "相近配置不等于完全相同，串行样本不是独立重复试验。</p>",
        "<table><thead><tr><th>记录/加速度阈值</th><th>合格</th><th>配对</th>"
        "<th>未匹配</th><th>重叠配对箱</th></tr></thead><tbody>",
    ]
    for name in ("sinusoid.mat","ramp.mat"):
        for g in ("1.0","10.0"):
            x=rows[name][g]
            c=x["coverage"]
            parts.append(f"<tr><td>{name}/{g}</td><td>{c['eligible']}</td>"
                         f"<td>{c['matched_pairs']}</td><td>{c['unmatched_eligible']}</td>"
                         f"<td>{r['transfer'][g]['common_bins']}</td></tr>")
    parts += [
        "</tbody></table><p>正弦26354样本/4块，仅2块形成配对；"
        "斜坡94275样本/39块，两阈值均0合法配对，跨记录迁移0重叠箱、不可评估。"
        "不跨块补充样本。</p>",
        "<p>方向奇分量=(正向修正努力−反向修正努力)/2，偶分量为和的一半；"
        "签名比−160和kt=0.066468037Nm/A。不是独立摩擦/负载真值。"
        "分块因果滤波使用作者文件端点替换，底层数据仍离线重采样/滤波，非在线因果估计器。</p>",
        "<table><thead><tr><th>固定模型</th><th>严格/宽松奇分量RMS Nm</th>"
        "<th>严格/宽松缩小对数</th><th>严格/宽松扩大对数</th></tr></thead><tbody>",
    ]
    for m in MODELS:
        a=rows["sinusoid.mat"]["1.0"]["summary"]["chunk_causal"][m]
        b=rows["sinusoid.mat"]["10.0"]["summary"]["chunk_causal"][m]
        parts.append(f"<tr><td>{m}</td><td>{a['odd_RMS_Nm']:.4f}/{b['odd_RMS_Nm']:.4f}</td>"
                     f"<td>{a['abs_odd_less_than_uncorrected']}/{b['abs_odd_less_than_uncorrected']}</td>"
                     f"<td>{a['abs_odd_greater_than_uncorrected']}/"
                     f"{b['abs_odd_greater_than_uncorrected']}</td></tr>")
    parts += [
        "</tbody></table><p>固定SCV减小配对努力奇分量，不训练或确定真摩擦。"
        "错误电机速度代替关节速度在4820/15384已匹配样本均产生模型负摩擦功率；"
        "错误齿比也扩大代理残差。独立SCV编译等式最大差8.88e−16Nm，"
        "仅静态算法组件。无原生动力学、原论文完整复现或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
