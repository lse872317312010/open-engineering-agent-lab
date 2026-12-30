"""Private BAM measured momentum fit and complete-log holdout display."""
import json
from pathlib import Path

from benchmarks import bam_erob_momentum_holdout as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require
from tools.workbench.paper_oltem_source_fingerprint_evidence import _table

DOI=source.DOI.lower()
RESULT_SHA="8f08e8b2413e9ba2da4f0c4eba4b2c84a6c3168e9d36a957383e9debfd010dd0"
ENTRY_SHA="5065da7606727bdb8e5930afe95a21250eb84b896a1b94948f59581763bbfc22"
MANIFEST_SHA="ee6680d477eb5675c64da687fd9fcfd04ed594d7b101d4e3f06a3ba1f9609b5d"
ROOT=Path(__file__).resolve().parents[2]
MODES=("fit_measured_current","fit_wrong_demand_port","fit_zero_friction",
       "author_M1_unknown_split")
LABELS=dict(zip(MODES,("独立拟合/实测电流","错误需求量端口","零摩擦对照","作者M1（划分未知）"),
                strict=True))


def _bind(manifest):
    require(manifest.get("doi")==DOI and document_hash(manifest)==MANIFEST_SHA,
            "canonical BAM raw manifest row differs")


def _validate(r):
    require(
        r["doi"]==source.DOI and r["runner_sha256"]==ENTRY_SHA
        and r["author_source_commit"]==source.source.COMMIT
        and r["manuscript_sha256"]==source.source.PINS["manuscript.pdf"][1]
        and r["measured_archive_sha256"]==source.source.PINS["erob80_100.tgz"][1]
        and r["source_author_M1_sha256"]==source.source.PINS["m1.json"][1]
        and r["source_model_sha256"]==source.source.PINS["model.py"][1]
        and r["source_bounds_sha256"]==source.source.PINS["erob_actuator.py"][1]
        and r["source_log_count"]==60 and r["source_samples"]==360060
        and r["split_log_counts"]=={"train":39,"mass_only":6,"gain_only":13,"both":2}
        and r["train_excludes_mass_kg"]==19.6 and r["train_excludes_kp"]==100
        and r["window_samples"]==50 and r["moving_min_abs_speed_rad_s"]==.1
        and r["full_holdout_initial_state_only"] is True
        and all(r[k] is False for k in (
            "source_archive_separate_license_confirmed","train_fit_uses_heldout",
            "author_original_membership_known","measured_flux_or_friction_torque_truth_available",
            "author_optimizer_reproduced","physical_cause_identified",
            "full_paper_acceptance","hardware_acceptance",
        )), "BAM measured source/split/scientific scope mismatch",
    )
    train=r["fit_train_summary"]
    hold=r["heldout_full_summary"]
    require(
        train["accepted_windows"]==2853 and train["excluded"]==
            {"disabled":720,"near_zero_or_reversal":1107}
        and train["rank"]==4 and train["independent_parameter_max_abs"]<1e-8
        and hold["accepted_windows"]==1548 and hold["excluded"]==
            {"disabled":240,"near_zero_or_reversal":732}
        and hold["logs"]==21 and set(hold["modes"])==set(MODES)
        and hold["modes"]["fit_measured_current"]["momentum_residual_Nms"]["rms"]>
            train["training_momentum_rms_Nms"]
        and r["fit_source_bounds"]==[list(v) for v in source.LIMITS],
        "BAM measured window or fit validation mismatch",
    )
    for k,n,logs in (("mass_only",384,6),("gain_only",1041,13),("both",123,2)):
        a=r["heldout_window_summary"][k]
        require(a["accepted_windows"]==n and a["logs"]==logs
                and n+sum(a["excluded"].values())==logs*120
                and a["independent_integral_max"]<1e-12,
                "BAM heldout group inventory differs")
    modes=r["heldout_forward_rollouts"]
    require([v["label"] for v in modes]==list(MODES),"BAM forward branch identity differs")
    require(
        all(v["status"]=="completed" and v["ticks"]==126000 and v["conditions"]==21
            and set(v["group_angle_mae_rad"])=={"mass_only","gain_only","both"}
            and "trace_mae_rad" not in v for v in modes)
        and [v["voltage_limit_ticks"] for v in modes]==[1133,3489,36600,2]
        and modes[0]["compiler_probes"]==1000 and modes[0]["compiler_max_abs"]<1e-10
        and modes[1]["mae_rad"]>modes[0]["mae_rad"]
        and modes[2]["mae_rad"]>3
        and modes[3]["mae_rad"]<modes[0]["mae_rad"]
        and all(modes[3]["group_angle_mae_rad"][k]<modes[0]["group_angle_mae_rad"][k]
                for k in ("mass_only","gain_only","both")),
        "BAM negative/forward error witness differs",
    )


def load_bam_momentum_holdout_projection(result_path,result_sha,source_root,manifest_row):
    _bind(manifest_row)
    require(result_sha==RESULT_SHA,"untrusted BAM momentum result identity")
    # Exact author source file/blob pins, no tar decode or source code execution.
    source.source.source_bytes(Path(source_root).absolute())
    for name,digest in {
        **source.PINS,"benchmarks/bam_erob_momentum_holdout.py":ENTRY_SHA,
    }.items():
        p=ROOT/name
        require(p.resolve()==p and p.is_file() and source.sha(p.read_bytes())==digest,
                "reviewed BAM source/entry code pin differs")
    require(Path(source.__file__).resolve()==ROOT/"benchmarks/bam_erob_momentum_holdout.py",
            "BAM runner import identity mismatch")
    p=Path(result_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==13415,
            "BAM aggregate path/size mismatch")
    raw=p.read_bytes()
    require(source.sha(raw)==RESULT_SHA,"BAM aggregate digest mismatch")
    r=json.loads(raw)
    require(type(r) is dict and source.encode(r)==raw,"noncanonical BAM aggregate")
    _validate(r)
    return r


def render_local_bam_momentum_holdout(r):
    _validate(r)
    fit=r["fit_train_summary"]
    groups=[]
    for name in ("mass_only","gain_only","both"):
        g=r["heldout_window_summary"][name]
        groups.append([name,g["logs"],g["accepted_windows"],g["excluded"]["disabled"],
                       g["excluded"]["near_zero_or_reversal"],
                       *[f"{g['modes'][m]['momentum_residual_Nms']['rms']:.5f}" for m in MODES]])
    hold=r["heldout_full_summary"]
    groups.append(["全留出",21,1548,240,732,
                   *[f"{hold['modes'][m]['momentum_residual_Nms']['rms']:.5f}" for m in MODES]])
    rollouts=[]
    for v in r["heldout_forward_rollouts"]:
        rollouts.append([LABELS[v["label"]],v["ticks"],f"{v['mae_rad']:.5f}",
                         f"{v['speed_mae_rad_s']:.5f}",v["voltage_limit_ticks"],
                         *[f"{v['group_angle_mae_rad'][k]:.5f}"
                           for k in ("mass_only","gain_only","both")]])
    params=r["fit_parameters"]
    return (
        "<section id='local-bam-momentum-holdout' class='local-paper-evidence'>"
        "<h2>BAM eRob：真实数据动量拟合与完整日志留出验证</h2>"
        f"<p>DOI <a href='https://doi.org/{DOI}'>{DOI}</a>；"
        "作者arXiv v1，非会议VOR原件，60段合计360,060插值测量行。"
        "预先划分排除19.6kg与kp100，实际39训练/21留出，"
        "6质量、13增益、2两者，非平衡因子设计。原作者训练成员未知。"
        "50ms窗口全使能、速度绝对值&gt;0.1且不换向，"
        "训练2853/4680，排除720禁用+1107低速/换向；"
        "留出1548/2520，排除240+732；合计排除2799。"
        "完整前向仿真不剔除这些时段，每分支126000转换。</p>"
        "<p>固定源代码M1边界，仅训练日志拟合；"
        f"Kt {params['kt']:.6f} Nm/A、表观惯量 {params['armature']:.6f} kg·m²、"
        f"库仑 {params['friction_base']:.6f} Nm、黏滞 {params['friction_viscous']:.6f} Nm/(rad/s)。"
        f"训练动量RMS {fit['training_momentum_rms_Nms']:.5f} N·m·s，"
        f"独立参数最大差 {fit['independent_parameter_max_abs']:.2e}。"
        "实测电流及运动学形成条件动量方程，非直接测量摩擦或转矩。</p>"
        "<h3>实际留出窗口动量残差RMS（N·m·s）</h3>"
        +_table(["留出组","日志","窗口","禁用","低速/反向","实测端","错误端","零摩擦","作者M1"],groups)
        +"<h3>完整前向留出原生滚动（初始测量状态仅一次）</h3>"
        +_table(["分支","转换","角度MAE rad","速度MAE rad/s","电压限幅次数",
                  "质量角度","增益角度","两者角度"],rollouts)
        +"<p>独立拟合留出角度误差0.27591rad，大于作者M1参考0.15133rad，"
        "三留出组也均更差；保留该反例。作者参数可能见过这些样本，"
        "不能据此主张公平泛化比较。错误需求端和零摩擦对照明显劣化。"
        "模型默认R=2Ω、电压限幅、位置速度更新时序及停止摩擦均为源代码条件，"
        "非实测母线、电阻或原始采集时序。1000个OEAL原生位置/速度探针与独立算式一致。"
        "载荷、增益、速度、惯量、插值及观测端问题混杂，不作因果推断；"
        "无物理摩擦真值、源优化器、完整论文或硬件验收。"
        "仅发布局部聚合数值，无日志、代码原件、原始图或轨迹。</p>"
        f"<p><small>源commit: {source.source.COMMIT}<br>"
        f"数据SHA-256: {source.source.PINS['erob80_100.tgz'][1]}<br>"
        f"原文SHA-256: {source.source.PINS['manuscript.pdf'][1]}<br>"
        f"结果SHA-256: {RESULT_SHA}<br>代码SHA-256: {ENTRY_SHA}</small></p></section>"
    )
