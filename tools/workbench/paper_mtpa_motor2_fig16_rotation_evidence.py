"""Private source display supplement for Motor2 rotating torque comparison."""
# ruff: noqa: E501

import json
from pathlib import Path

from benchmarks import mtpa_motor2_fig16_rotation as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
RESULT_SHA = "37ac6a37d6c7f50af176bb6756020c85f86dcdf5807f5f88c326cd771ce8e3b7"
CODE_SHA = "b1b3a5f7511a8d34bd198b0bb9b336587e7d23a6380df55d3b535f9cb5a6d715"
ROW_SHA = "00aa7b2928d83435ecc6e03298176a059036f2b7d0bd596278f44108adbb4cce"


def load_mtpa_motor2_fig16_rotation_projection(
    result_path, result_sha, pdf_path, prior_path, catalog_row
):
    require(result_sha == RESULT_SHA, "reviewed Motor2 Fig16 rotation result required")
    require(document_hash(catalog_row) == ROW_SHA, "canonical Motor2 row differs")
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed Fig16 code differs")
    m.verify_inputs(pdf_path, prior_path)
    r = json.loads(m.exact(result_path, 132173, RESULT_SHA))
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == m.PDF_SHA
        and r["prior_result_sha256"] == m.PRIOR_SHA
        and r["prior_code_sha256"] == m.PRIOR_CODE
        and r["native_code_sha256"] == m.CORE
        and r["runner_sha256"] == CODE_SHA
        and r["source_page"] == 14
        and r["image_pins"] == [[i, list(shape), h] for i, shape, h in m.PINS]
        and r["source_rotating_torque_transducer_display"] is True
        and all(
            r[k] is False
            for k in (
                "source_current_semantics_confirmed",
                "source_speed_temperature_confirmed",
                "raw_samples_available",
                "source_max_gain_same_fig16_aperture_confirmed",
                "native_dynamic_rerun",
                "scientific_acceptance",
                "hardware_acceptance",
            )
        ),
        "Fig16 source and scope differ",
    )
    rows = r["torque_display"]
    require(
        len(rows) == 48
        and sum(q["readable"] for q in rows) == 44
        and len(r["paired_display"]) == 32
        and all(
            sum(q["frozen_model_branches"][k]["overlap"][1] is True for q in rows) == 13
            for k in m.prior.LDS
        ),
        "Fig16 inventory differs",
    )
    return r


def render_local_mtpa_motor2_fig16_rotation(r):
    def f(x):
        return "不可辨" if x is None else f"{x:.5f}"

    def span(a):
        return "不可辨" if a is None else f"{f(a[0])}–{f(a[1])}"

    out = [
        '<section class="local-paper-evidence" data-local-evidence="mtpa-motor2-fig16-rotation">',
        "<h4>Motor2 MTPA · Fig.16 旋转测力矩显示与既有冻结参数图比较</h4>",
        f"<p>出版PDF第14页 <code>{m.PDF_SHA}</code>；之前Fig14/15静止实验聚合 <code>{m.PRIOR_SHA}</code>；本次 <code>{RESULT_SHA}</code>。三张内嵌源图，16个电流窗口、48条曲线孔径；44可读、4遮挡不可辨，不补数据。曲线连接点的实际电流不完全相同，显示窗口不代表同一真实采样。宽窄±4/2px显示孔径不是测量置信区间。</p>",
        "<p>源电机额定400rpm、4A并不等于Fig16的真实转速/电流约定；温度和测量零偏、实际d/q指令、机械电磁转矩差均未知。原先共同辨识参数图固定Ld32.9mH，算法参考分别使用32.9/38.1mH两分支；只在显示宽电流孔径端点和中心求同一冻结图的转矩，不拟合源图，不做旋转闭环。</p>",
        "<table><thead><tr><th>图/Is A/算法</th><th>显示中心 Nm</th><th>窄/宽显示 Nm</th><th>32.9mH 共同图中心 Nm</th><th>38.1mH 共同图中心 Nm</th></tr></thead><tbody>",
    ]
    for q in r["torque_display"]:
        b = q["frozen_model_branches"]
        out.append(
            f"<tr><td>{q['panel']}/{q['current_nominal_a']:.2f}/{q['scheme']}</td><td>{f(q['center_torque_nm'])}</td><td>{span(q['guards'][0]['torque_nm'])} / {span(q['guards'][1]['torque_nm'])}</td><td>{f(b['estimated_32_9mH']['common_map_center_nm'])}</td><td>{f(b['nominal_38_1mH']['common_map_center_nm'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>以宽电流孔径三点范围比较，两个分支均为窄显示10/44、宽显示13/44相交；高电流区c可读17项全不相交（不是物理模型证明）。3.97A显示红线4.09792Nm，静态图预测3.85429Nm，未知转速/温度/电流标定/转矩端口，保留失配而不调参。</p>",
        "<table><thead><tr><th>图/Is A</th><th>红线相对</th><th>中心差 Nm</th><th>宽显示相对差 %</th></tr></thead><tbody>",
    ]
    for q in r["paired_display"]:
        g = q["guards"][1]
        out.append(
            f"<tr><td>{q['panel']}/{q['current_a']:.2f}</td><td>{q['comparison']}</td><td>{f(q['center_gain_nm'])}</td><td>{span(None if g is None else g['gain_percent'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>可辨中心红线高于固定参数12/12，高于仅Lq变化13/14（a图1.05A微弱反例）。窄孔径两类比较各仅1项差值严格正，宽孔径26/26均含零。源结论称Motor2在3A以上最大输出转矩提升3.2%；本次高电流固定参数可辨宽区间上界最高3.179%，并非精确最高转矩或同工况证明，不判定论文错误。上一静止测力臂结果独立保留。原生转矩与独立标量公式最大偏差8.88e−16Nm；无原始测力矩数据、转速、温度、完整作者数值/硬件复现或科学验收。</p></section>",
    ]
    return "".join(out)
