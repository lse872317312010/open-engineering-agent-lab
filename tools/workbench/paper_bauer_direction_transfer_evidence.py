"""Private nominal matched-direction diagnostic; no catalog admission."""

import json
from pathlib import Path

from benchmarks import bauer_direction_transfer as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = b.DOI.lower()
RESULT_SHA = "91fb14cc00ed00f1df3be255c1ada2cf935c06d10f6b94db8687e8dbbc0ba1dc"
CODE_SHA = "c0537647c8526b8ca4a988a36421d56e2724fb552a3a1dbba754e3549de59390"
ROW_SHA = "227ab7cdf7d313cd50724ea602e8b6aaf162bf81e9189fa9e7f0e22b7d59422f"


def load_bauer_direction_transfer_projection(result_path, result_sha, source_root, manifest_row):
    require(result_sha == RESULT_SHA, "reviewed Bauer transfer result required")
    require(document_hash(manifest_row) == ROW_SHA, "canonical Bauer manifest identity differs")
    require(b.sha(Path(b.__file__).read_bytes()) == CODE_SHA, "reviewed Bauer runner differs")
    b.source(Path(source_root).absolute())
    p = Path(result_path).absolute()
    raw = b.exact(p, p.stat().st_size, RESULT_SHA)
    r = json.loads(raw)
    require(
        b.encode(r) == raw
        and r["runner_sha256"] == CODE_SHA
        and r["doi"] == b.DOI
        and r["registry_sha256"] == b.REGISTRY_SHA
        and r["source_pins"] == [list(x) for x in b.PINS]
        and r["prior_code_sha256"] == b.PRIOR_SHA
        and r["license"] == "CC BY 4.0"
        and r["source_identification_not_author_validation"] is True
        and r["author_separate_forward_backward_parameter_sets"] is True
        and r["prior_subset_disjoint"] is True
        and all(
            r[k] is False
            for k in (
                "actual_load_speed_temperature_clock_observed",
                "holdout_fit_or_selection",
                "full_model_or_negative_domain_admitted",
                "source_raw_redistributed",
                "hardware_acceptance",
            )
        ),
        "Bauer transfer source/scope differs",
    )
    require(
        [q["train_direction"] for q in r["results"]] == [1, -1], "Bauer direction inventory differs"
    )
    for q in r["results"]:
        require(
            q["train_rows"] == q["test_rows"] == 72014
            and q["test_direction"] == -q["train_direction"]
            and q["fit"]["rank"] == 41
            and q["fit"]["independent_coeff_max_rad"] < 1e-10
            and [(x["angle_sign"], x["te_sign"]) for x in q["comparisons"]]
            == [(1, 1), (1, -1), (-1, 1), (-1, -1)]
            and q["comparisons"][0]["full_rmse_rad"] > 0.0003
            and q["comparisons"][0]["offset_excluded_rmse_rad"] > q["fit"]["fit_rmse_rad"]
            and all(
                x["compiler_reference_max"] < 1e-12
                and x["compiler_probes"] == 128
                and x["nonpositive_kinematic_count"] == 0
                for x in q["comparisons"]
            ),
            "Bauer matched transfer witness differs",
        )
    return r


def render_local_bauer_direction_transfer(r):
    rows = []
    for q in r["results"]:
        for x in q["comparisons"]:
            rows.append(
                f"<tr><td>{q['train_direction']:+d}→{q['test_direction']:+d}</td>"
                f"<td>{x['angle_sign']:+d}/{x['te_sign']:+d}</td>"
                f"<td>{x['full_rmse_rad'] * 1000:.6f}</td>"
                f"<td>{x['offset_excluded_rmse_rad'] * 1000:.6f}</td>"
                f"<td>{x['minimum_kinematic_derivative_rad_per_rad']:.8f}</td></tr>"
            )
    return (
        '<section class="paper-evidence"><h4>Bauer：同名义工况跨转向传动误差</h4>'
        "<p>DaRUS4454 v1.1 CC BY4.0，原始识别日志366059/366100，"
        "−333Nm、±0.1745rad/s、40.4°C均为文件名标称。各72014行；只含角度和传动误差，"
        "无逐行负载、速度、温度或采集时钟。实际角度顺序确认方向；原作者验证集没有匹配同负载反向成对。"
        "本身是旧OEAL子集未用的作者识别记录，不是原作者验证。</p>"
        "<p>两方向各自仅用训练日志固定20个源频率，反向记录不参与拟合，"
        "比较角度原符号/镜像和误差符号正/负，不选优、不求最优相位或偏置。"
        "偏置剔除仅误差统计，不是补偿拟合。原文§II-C明确对正反转分别估计参数集；此处故意跨向迁移单向拟合，失配不评价原作者方向专用模型。</p>"
        "<table><thead><tr><th>训练→留出方向</th><th>角/误差符号</th><th>全RMSE mrad</th>"
        "<th>偏置剔除RMSE mrad</th><th>最小角传递斜率</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
        "<p>同日志训练误差0.01890/0.02119mrad；跨向全误差约0.305mrad，"
        "偏置剔除仍0.04085/0.03971mrad；保留跨向失配而非外推正向模型。"
        "两组均值差0.30207mrad，绝对角度对齐/真实工况未独立确认。"
        "512个实际角位置原生标量探针与独立向量计算一致。斜率检查仅在测量角位置，不是连续可行证书。"
        "不扩展既有正转域、不发布源数据、不宣称原作者整体模型、动态闭环或独立硬件验收。"
        "</p></section>"
    )
