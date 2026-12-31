"""Private Khorshidi same-record derivative aggregate; no source data decoding."""

import hashlib
import json
from pathlib import Path

from benchmarks import frontier_khorshidi_spot_contact as prior
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT=Path(__file__).resolve().parents[2]
DOI="10.1109/icra55743.2025.11128710"
ROW_SHA="9acf094b65532a629396832ea88536afee0d624cc209b0a12645058baaa9f9e3"
MANIFEST_SHA="85560c1831a086bc90b52d3c8ef0aef34da355e043a424e6c191e4838393aea6"
RESULT_SHA="d1b4661332ac987a12f1524a7916a0206bf8dca717655dae569b7888733fef28"
RESULT_BYTES=260001
CODE_SHA="ac79f5db5bc0a1846947138980ca7d4674b5389f37a644f0e9e3648734d4b445"
CODE="benchmarks/khorshidi_joint_clock_holdout.py"
AAM_SHA="e0ad20a029efb51d1f628619adeafeb7e2d4c98b0231c86daa3f43e8d08c26d1"
PINS={
    "benchmarks/frontier_khorshidi_spot_contact.py": (
        "a788d4479006f0d14adf6b5ba89b2a2794d927e12a3c10d9df1c76ad31eb127f"
    ),
    "benchmarks/frontier_khorshidi_spot_contact.md": (
        "59947ff80d588524562713ac226d4168961cc6c3f5f8771baa654c2804f66bb2"
    ),
}
SELECTED=(
    "data/spot_robot_q.dat","data/spot_robot_dq.dat","data/spot_robot_ddq.dat",
    "data/spot_robot_contact.dat","LICENSE","README.md","demo/run_identification.py",
    "src/dynamics/quadrupd_dynamics.py","src/dynamics/rigid_body_dynamics.py",
)
MODES=("recorded","additional_7p5Hz","additional_10Hz")


def _aggregate(r):
    require(
        r["doi"].lower()==DOI and r["paper_sha256"]==AAM_SHA
        and r["author_commit"]=="016dcd15b9bda8af5fb5660debde98cb9393bf53"
        and r["runner_sha256"]==CODE_SHA and r["dependency_sha256"]==PINS
        and r["source_pins"]=={n:list(prior.PINS[n]) for n in SELECTED}
        and r["raw_timestamps_absent"] is True
        and r["actual_paper_train_holdout_membership_unknown"] is True
        and all(r[k] is False for k in (
            "actual_device_clock_inferred","author_code_executed","old_projection_replayed",
            "raw_samples_exported","original_numerical_acceptance","hardware_acceptance",
        )),
        "Khorshidi reviewed source/scope differs",
    )
    require(
        r["recorded_rows"]==10500 and r["paper_identification_samples_reported"]==10000
        and r["author_demo_file_samples"]==10500
        and r["block_ranges"]==[["calibration",0,3500],["heldout",7000,10500]]
        and r["excluded_middle"]==[3500,7000] and r["per_block_edge_discard"]==100
        and r["shift_rows"]==list(range(-3,4))
        and r["source_filter_says_Hz"]==10 and r["demo_filter_Hz_at_stated_rate"]==7.5,
        "Khorshidi partition/filter differs",
    )
    modes=r["modes"]
    require([m["mode"] for m in modes]==list(MODES),"Khorshidi mode inventory differs")
    projections=[]
    for m in modes:
        selected=m["selection"]
        require(
            [(x["channel"],x["metric"]) for x in selected]
            == [(c,n) for c in ("q_to_dq","dq_to_ddq")
                for n in ("central","forward_trapezoid","forward_left")]
            and all(x["calibration_selected_lag_rows"]==1 for x in selected)
            and [x["heldout_frozen_improved"] for x in selected]
            == [False,False,True,False,False,True],
            "Khorshidi heldout falsification differs",
        )
        for s in selected:
            require(
                s["heldout_frozen_improved"]==(s["heldout_frozen_rmse"]<s["heldout_zero_rmse"]),
                "Khorshidi selection arithmetic differs",
            )
        for label,stable in (("calibration",3300),("heldout",2032)):
            for channel in ("q_to_dq","dq_to_ddq"):
                seq=m["blocks"][label][channel]["shifts"]
                require(
                    [v["lag_rows"] for v in seq]==list(range(-3,4))
                    and all(v["central"]["rows"]==3300 and v["central"]["joint_channels"]==12
                            and v["central"]["same_contact_window_rows"]==stable for v in seq),
                    "Khorshidi common aperture differs",
                )
        projections.append(dict(mode=m["mode"],selection=selected))
    raw=modes[0]["blocks"]["heldout"]
    return dict(modes=projections,stable={c:raw[c]["shifts"][3]["central"] for c in raw})


def load_khorshidi_clock_projection(path,result_sha,source_root,raw,row):
    require(
        type(raw) is dict and document_hash(raw)==MANIFEST_SHA
        and type(row) is dict and document_hash(row)==ROW_SHA,
        "canonical Khorshidi frontier identities differ",
    )
    require(result_sha==RESULT_SHA,"reviewed Khorshidi aggregate required")
    p=Path(path).absolute()
    data=_file(p.parent,p.name).read_bytes()
    require(len(data)==RESULT_BYTES and _digest(data)==RESULT_SHA,"Khorshidi aggregate differs")
    r=json.loads(data)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==data,
        "Khorshidi canonical aggregate differs",
    )
    for name,d in (PINS | {CODE:CODE_SHA}).items():
        require(_digest(_file(ROOT,name).read_bytes())==d,"Khorshidi reviewed code differs")
    root=Path(source_root).absolute()
    require(root.resolve()==root and root.is_dir(),"Khorshidi linked/missing source root")
    pdf=_file(root,"paper.pdf").read_bytes()
    require(len(pdf)==2596806 and _digest(pdf)==AAM_SHA,"Khorshidi exact AAM differs")
    for name in SELECTED:
        n,d,g=prior.PINS[name]
        # Original pinned data exceed the generic small evidence cap.
        # Permit only the reviewed exact size for these explicit source members.
        src=root/"author"/name
        require(src.resolve()==src and src.is_file() and src.stat().st_size==n,
                "Khorshidi linked or wrong-size source member")
        with src.open("rb") as stream:
            b=stream.read(n+1)
        require(
            len(b)==n and _digest(b)==d and hashlib.sha1(f"blob {n}\0".encode()+b).hexdigest()==g,
            "Khorshidi exact private author member differs",
        )
    return _aggregate(r)


def render_local_khorshidi_clock(p):
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="khorshidi-joint-clock">',
        "<h4>Khorshidi · Spot同一记录的名义采样及关节导数留出核查</h4>",
        "<p>作者arXiv v2（非IEEE VOR），公开作者仓库固定提交BSD-3-Clause，"
        "原记录私有保留。论文传感发布100Hz、辨识10000点；提供文件10500点，"
        "真实时间戳、轨迹边界和作者训练/验证归属未知。"
        "只用12关节，不含浮动基座。</p>",
        f"<p>AAM <code>{AAM_SHA}</code><br>聚合 <code>{RESULT_SHA}</code><br>"
        f"运行器 <code>{CODE_SHA}</code></p>",
        "<p>固定同一记录0:3500校准、7000:10500留出，中间3500排除，"
        "各块两侧丢100行；同一3300×12逐通道比较7种−3至+3行偏移。"
        "正行偏移只是较晚比较行，不代表设备延迟。"
        "每指标只在校准选择，冻结后留出评估；并保留零偏移及错号对照。"
        "同记录不同片段，非独立试验或作者留出轨迹。</p>",
        "<p>论文5阶双向10Hz滤波，公开示例归一0.15×Nyquist=7.5Hz。"
        "实际预处理未知。附加7.5/10Hz为各块单独离线假设，q不再滤波，"
        "不等于作者原始滤波，不验证实际时钟或作者错误。</p>",
        "<table><thead><tr><th>滤波/通道/指标</th><th>校准选择行</th>"
        "<th>留出零偏移 RMSE</th><th>冻结偏移 RMSE</th><th>改善</th></tr></thead><tbody>",
    ]
    labels={"recorded":"记录","additional_7p5Hz":"附加7.5Hz","additional_10Hz":"附加10Hz"}
    metrics={"central":"中心差分","forward_trapezoid":"前向/梯形","forward_left":"前向/左端"}
    for mode in p["modes"]:
        for x in mode["selection"]:
            channel="q→dq rad/s" if x["channel"]=="q_to_dq" else "dq→ddq rad/s²"
            improved="是" if x["heldout_frozen_improved"] else "否"
            parts.append(
                f"<tr><td>{labels[mode['mode']]}/{channel}/{metrics[x['metric']]}</td>"
                f"<td>{x['calibration_selected_lag_rows']:+d}</td>"
                f"<td>{x['heldout_zero_rmse']:.6f}</td><td>{x['heldout_frozen_rmse']:.6f}</td>"
                f"<td>{improved}</td></tr>"
            )
    parts.append(
        "</tbody></table><p>18个校准选择均+1行，留出12个中心/梯形比较全部变差，"
        "6个前向左端改善（区间口径）；不能作为通用时序修正。"
        "附加滤波改善加速度比较却恶化q→dq，不能确认真实预处理。</p>"
        "<p>接触标志窗口稳定校准3300/3300，留出2032/3300；"
        "余1268不是已证实物理滑移或步态。校准q→dq中心误差集中在少数行，"
        "未知轨迹边界及稳定接触标志不能证明连续性。留出原记录零偏移中心差分RMSE：</p>"
        "<table><thead><tr><th>通道</th><th>稳定标志</th><th>变化标志</th></tr></thead><tbody>"
    )
    for channel in ("q_to_dq","dq_to_ddq"):
        x=p["stable"][channel]
        label="q→dq rad/s" if channel=="q_to_dq" else "dq→ddq rad/s²"
        parts.append(
            f"<tr><td>{label}</td><td>{x['same_contact_rmse']:.6f}</td>"
            f"<td>{x['transition_window_rmse']:.6f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>未执行作者代码或重跑既有1050样本接触投影。"
        "未辨识真实时间戳、接触力、惯量或原论文数值；无动态运行及独立硬件验收，"
        "保持历史四门槛。</p></section>"
    )
    return "".join(parts)
