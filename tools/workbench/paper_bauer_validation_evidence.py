"""Private aggregate Bauer all-eight actual validation; no raw or model execution."""
import hashlib
import json
from pathlib import Path

from benchmarks import bauer_lubricant_validation as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require
from tools.workbench.paper_oltem_source_fingerprint_evidence import _table

DOI=source.DOI.lower()
RESULT_SHA="f3807d6bac5a34a0b84ededda9e3b5b799711899a55c988892301c5f89d98297"
ENTRY_SHA="14ebbdad11c2c97b348257c8a03b61eb0efca29c9d20aef4c18c7cefadca0a87"
MANIFEST_SHA="e4fb29bc32fdc0b20e9e019d957e81ec00c7aa175a23734d927d05d4fb85271b"
ROOT=Path(__file__).resolve().parents[2]


def _bind(manifest):
    require(manifest.get("doi")==DOI and document_hash(manifest)==MANIFEST_SHA,
            "canonical Bauer raw manifest row differs")


def _validate(r):
    require(
        r["doi"]==source.DOI and r["runner_sha256"]==ENTRY_SHA
        and r["dataset_doi"]=="10.18419/DARUS-5015" and r["dataset_version"]=="1.0"
        and r["dataset_license"]=="CC BY 4.0" and r["dataset_registry_sha256"]==source.REGISTRY_SHA
        and r["complete_validation_file_count"]==8 and r["measured_intervals"]==4348800
        and r["native_equivalent_intervals_four_modes"]==17395200
        and r["measured_friction_replaces_fitted_law"] is True
        and all(r[k] is False for k in (
            "source_table_II_exact_reproduced","original_Kalman_reproduced","source_model_refit",
            "cooldown_motor_enable_measured","native_direct_every_interval",
            "hardware_acceptance","full_paper_acceptance",
        )), "Bauer source identity/scientific scope differs",
    )
    rows=r["results"]
    require([v["file_id"] for v in rows]==list(source.FILES),"Bauer validation inventory differs")
    for v in rows:
        group,name,size,md5,digest,n,dt=source.FILES[v["file_id"]]
        require(
            v["scenario"]==group and v["original_name"]==name and v["bytes"]==size
            and v["registry_md5"]==md5 and v["sha256"]==digest
            and v["rows"]==n and v["period_s"]==dt and v["duration_s"]==(n-1)*dt
            and v["negative_power_rows"]==0
            and all(c["native_direct_actual_step_probes"]==64
                    and c["native_equivalent_intervals"]==n-1
                    and c["native_direct_max_K"]<1e-8
                    and c["native_vs_exact_ZOH_max_K"]<1e-6
                    for c in v["replay_checks"].values())
            and v["initialization_delta_lt1_s"]["luenberger"]<187,
            "Bauer exact source clock or replay mismatch",
        )
        m=v["metrics"]
        if group=="cool-down":
            require(m["luenberger_correct"]["mae_K"][0]<m["model_correct"]["mae_K"][0]
                    and 140<v["measured_energy_abs_J"]<145
                    and v["initial_speed_rad_s"]<-1.5
                    and "model_zero_power_cooldown" in v["replay_checks"]
                    and "luenberger_zero_power_cooldown" in v["replay_checks"],
                    "Bauer cooldown negative witness differs")
        else:
            require(m["luenberger_correct"]["mae_K"][0]>m["model_correct"]["mae_K"][0],
                    "Bauer seven baseline-better scenarios differ")
    require(r["reported_source_table_II"]=={
        "model":{"MAE":.8427,"maximum":3.4389},
        "luenberger":{"MAE":1.3073,"maximum":3.6098},
        "kalman":{"MAE":1.2956,"maximum":3.8232},
    },"Bauer printed TableII differs")


def load_bauer_validation_projection(result_path,result_sha,source_root,manifest_row):
    _bind(manifest_row)
    require(result_sha==RESULT_SHA,"untrusted Bauer validation result identity")
    source.registry(Path(source_root).absolute())
    # Verify each exact local source file, no parsing/replaying trajectories.
    for fid,(_,_,size,md5,digest,_,_) in source.FILES.items():
        raw=source.exact(Path(source_root)/f"{fid}.csv",size,digest)
        require(hashlib.md5(raw).hexdigest()==md5,"official registry MD5 differs")
        del raw
    p=ROOT/"benchmarks/bauer_lubricant_validation.py"
    require(Path(source.__file__).resolve()==p and source.sha(p.read_bytes())==ENTRY_SHA,
            "reviewed Bauer validation entry differs")
    raw=source.exact(result_path,34717,RESULT_SHA)
    r=json.loads(raw)
    require(type(r) is dict and source.encode(r)==raw,"noncanonical Bauer validation aggregate")
    _validate(r)
    return r


def render_local_bauer_validation(r):
    _validate(r)
    groups=[]
    for v in r["results"]:
        m=v["metrics"]
        groups.append([
            v["scenario"],v["file_id"],f"{v['period_s']*1000:g}",v["rows"]-1,
            f"{m['model_correct']['mae_K'][0]:.3f}",f"{m['luenberger_correct']['mae_K'][0]:.3f}",
            f"{m['model_correct']['max_abs_K'][0]:.3f}",
            f"{m['luenberger_correct']['max_abs_K'][0]:.3f}",
            f"{m['model_wrong']['mae_K'][0]:.3f}",f"{m['luenberger_wrong']['mae_K'][0]:.3f}",
            v["initialization_delta_lt1_s"]["model"] or "记录内未达到",
            f"{v['initialization_delta_lt1_s']['luenberger']:.2f}",
        ])
    aggregates=[]
    for name in source.base.LABELS:
        m=r["aggregates"][name]
        aggregates.append([name,*[f"{m[k][0]:.5f}" for k in (
            "sample_weighted_mae_K","equal_file_mean_mae_K","duration_weighted_mae_K","max_abs_K",
        )]])
    reported=[[k,v["MAE"],v["maximum"]] for k,v in r["reported_source_table_II"].items()]
    cool=next(v for v in r["results"] if v["scenario"]=="cool-down")
    m=cool["metrics"]
    return (
        "<section id='local-bauer-all-validation' class='local-paper-evidence'>"
        "<h2>Bauer：齿轮润滑温度观察器全部8组真实验证</h2>"
        f"<p>DOI <a href='https://doi.org/{DOI}'>{DOI}</a>，作者arXiv v1与DaRUS-5015"
        "v1.0真实数据，Christian J. E. Bauer、Markus Neher，CC BY 4.0。"
        "5升温、2长时、1冷却；实际2.5/25/100ms不同采样节拍，无重采样。"
        "4,348,800个测量间隔，四分支17,395,200个原生RK4等价仿射递推间隔，"
        "每组每分支64个实际状态输入直接原生步校验，独立精确ZOH全轨迹对比。"
        "并非每步直接调用RK4。固定作者给出的两节点参数与Luenberger增益，未重拟合。"
        "以实测摩擦功率替代原作者未知拟合摩擦律；未恢复KF或原始观察器实现。</p>"
        "<h3>八组真实润滑温度验证（K）</h3>"
        +_table(["工况","源文件ID","ms","间隔数","正确模型MAE","正确观察器MAE",
                  "模型最大误差","观察器最大误差","初值错模型MAE","初值错观察器MAE",
                  "模型初始差<1K秒","观察器初始差<1K秒"],groups)
        +"<p>7/8组正确初始化时模型MAE更低，仅冷却观察器更低；"
        "全样本最大误差观察器更低。初值错误相对正确初值分支差&lt;1K约186.90s"
        "（不是相对实测误差收敛）；开环模型升温记录内未达到，长时/冷却约10145s。</p>"
        "<h3>不同汇总权重（润滑温度K）</h3>"
        +_table(["分支","样本加权MAE","等文件MAE","按时长文件MAE","最大绝对误差"],aggregates)
        +"<p>时间权重为文件均值按时长汇总，不是连续时间积分；采样频率不同影响样本权重。"
        "真实冷却源初始速度−1.5725rad/s，实测左保持摩擦能量142.33J，"
        "无使能字段，不能推断实际电机使能状态。"
        f"零功率冷却MAE模型{m['model_zero_power_cooldown']['mae_K'][0]:.4f}K、"
        f"观察器{m['luenberger_zero_power_cooldown']['mae_K'][0]:.4f}K；"
        "实测功率分别0.7193/0.6350K。所有实测功率无负号；"
        "这不能证明有负功率时符号公式等价。</p>"
        "<h3>作者原文Table II印刷指标（K）</h3>"
        +_table(["分支","MAE","最大误差"],reported)
        +"<p>原文报告作为独立上下文，实测摩擦替代及权重、KF未恢复；"
        "不宣称原文Table II精确复现、硬件或完整论文验收。"
        "不发布原始温度序列或源文件。</p>"
        f"<p><small>数据登记SHA-256: {source.REGISTRY_SHA}<br>"
        f"结果SHA-256: {RESULT_SHA}<br>代码SHA-256: {ENTRY_SHA}</small></p></section>"
    )
