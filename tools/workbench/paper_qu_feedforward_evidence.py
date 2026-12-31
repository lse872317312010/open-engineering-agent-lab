"""Read-only opt-in Qu Fig12 conditional native aggregate, never a replay."""
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_experiments import load_manifest
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_qu_double_position_evidence import DOI, PDF_BYTES, PDF_SHA, ROOT

MANIFEST_SHA = "745ecd8396cbdf255ddeb316cbd5bc84ccae81b297e89a4fa0de049d848abb83"
RAW_ROW_SHA = "d10ba29e7e8db5fde0fea349404e9040075f87bd8625d1e3611b072d34233f73"
ROW_SHA = "b229a99466fa26f0efdb3b0881fd2d449846a7b30c73d58fbd01cf1d35332c45"
RESULT_SHA = "caf63d70c0b443029910273103ac7f6061ca6516d3e5cb7b52de55d8b7fab536"
CODE_SHA = "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
ENTRY = "benchmarks/qu_source_feedforward.py"
CORE = {
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "benchmarks/frontier_qu_double_position.py":
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917",
    "benchmarks/track_e/joint.py":
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    # Also bind mechanical constructor dependencies.
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
PINS = {ENTRY: CODE_SHA, **CORE}


def close(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def _validate(r):
    require(
        r['doi'] == DOI and r['source_sha256'] == PDF_SHA and r['runner_sha256'] == CODE_SHA
        and r['core_pins'] == CORE and r['source_fig12_printed_coefficient'] == .25
        and r['source_claim'] == 'position tracking error eliminated during constant-speed segment'
        and r['source_gains'] == [32., 20., 80.] and r['source_ratio'] == 81.
        and r['source_motor_inertia_kg_m2'] == 7.17e-5
        and r['source_load_inertia_kg_m2'] == 7.31 and r['source_stiffness_Nm_rad'] == 50000.
        and r['source_Kt_Nm_A'] == 1.6 and r['source_T_s'] == .1
        and r['source_solver_ode3_step_s'] == 1/16000
        and r['conditional_motor_speed_rpm'] == 200.
        and r['source_experiment_approx_load_speed_rpm'] == 2.4691
        and all(r[k] is True for k in (
            'source_fig12_speed_unknown', 'source_feedforward_normalization_unknown',
            'source_fig9_graphical_block_labels_not_verified',
            'source_fig12_not_the_section6_experiment',
            'assumed_zero_friction_backlash_transmission_error', 'source_unknown_load_torque',
            'native_initial_relative_state_zero', 'native_initial_rigid_speed_at_command',
            'native_no_leso', 'prior_leso_relative_degree_gate_unchanged',
            'source_84_4_percent_vibration_not_reproduced',
        ))
        and r['original_scientific_acceptance'] is False
        and r['independent_hardware_acceptance'] is False,
        'Qu Fig12 source/conditional scope differs',
    )
    rows = r['rows']
    expected = [(s, g, k, 0., 1/16000) for s, g, ks in (
        (1/81, 1., (0., .25, 1., .25*81, .25/81)), (1/81, 1.6, (0., .25, 1.)),
        (1., 1., (.25, .25/81)), (1., 1.6, (.25, .25/81)),
    ) for k in ks] + [(1/81, 1.6, k, 1., dt) for k in (.25, 1.) for dt in (1/16000, 1/32000)]
    require(
        len(rows) == 16 and sum(x['native_ticks'] for x in rows) == 448000
        and [(x['scale'],x['torque_gain'],x['effective_gain'],x['load_Nm'],x['dt_s'])
             for x in rows] == expected,
        'Qu Fig12 exact condition roster differs',
    )
    for x in rows:
        require(x['duration_s'] == 2. and x['motor_reference_rpm'] == 200., 'Qu epoch differs')
        if x['scale'] == 1.:
            require(
                x['status'] == 'rejected_unstable_or_step_grid' and x['native_ticks'] == 0
                and x['maximum_real_pole_per_s'] > 0. and x['source_ode3_radius'] > 1.
                and 'native_final_load_error_rad' not in x,
                'Qu rejected branch differs',
            )
        else:
            e = (1-x['effective_gain'])*200*math.tau/60/81/32
            require(x['status'] == 'completed_conditional'
                and x['native_ticks'] == round(2/x['dt_s'])
                and x['maximum_real_pole_per_s'] < 0. and x['source_ode3_radius'] < 1.
                and x['native_rk4_radius'] < 1.
                and close(x['analytic_physical_load_error_rad'], e)
                and abs(x['native_final_load_error_rad']-e) < 2e-7
                and 0 <= x['native_vs_independent_max_sample_state_abs'] < 2e-9
                and 0 <= x['native_final_state_max_abs_error'] < 2e-12
                and 0 <= x['independent_equilibrium_state_max_error'] < 1e-12,
                'Qu conditional numerical result differs',
            )


def load_qu_feedforward_projection(result_path, result_sha, source_pdf, catalog_row):
    require(type(catalog_row) is dict and document_hash(catalog_row) == ROW_SHA,
            'canonical Qu Fig12 row differs')
    manifest = load_manifest()
    raw_rows = [x for x in manifest['entries'] if x['doi'] == DOI]
    require(document_hash(manifest) == MANIFEST_SHA and len(raw_rows) == 1
            and document_hash(raw_rows[0]) == RAW_ROW_SHA, 'Qu reviewed manifest differs')
    require(result_sha == RESULT_SHA, 'reviewed Qu Fig12 result digest required')
    p = Path(result_path).absolute()
    raw = _file(p.parent,p.name).read_bytes()
    require(len(raw) == 19110 and _digest(raw) == RESULT_SHA, 'Qu Fig12 aggregate bytes differ')
    r = json.loads(raw)
    canonical = (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    require(type(r) is dict and canonical == raw, 'noncanonical Qu Fig12 aggregate')
    _validate(r)
    pdf = Path(source_pdf).absolute()
    raw_pdf = _file(pdf.parent,pdf.name).read_bytes()
    require(len(raw_pdf) == PDF_BYTES and raw_pdf.startswith(b'%PDF-')
            and _digest(raw_pdf) == PDF_SHA, 'Qu exact source bytes differ')
    for name,pin in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes()) == pin, 'Qu Fig12 runtime code differs')
    return r


def render_local_qu_feedforward(r):
    parts = [
        '<div class="panel" data-local-evidence="qu-feedforward-derived">',
        '<h4>Qu 2026 · Fig.12 恒速跟踪误差：源式与条件原生复验</h4>',
        '<p>原文称速度前馈系数 0.25 消除恒速段误差。原 Fig.9 归一化未知，'
        '图形标签未核验；Fig.12 实际速度及负载未知。200 motor rpm / 81 = '
        '2.4691358 load rpm 来自独立的 §6 实验条件，仅用于条件诊断，不是 Fig.12 工况。</p>',
        f'<p>源 PDF <code>{PDF_SHA}</code><br>审核入口 <code>{CODE_SHA}</code><br>'
        f'数值汇总 <code>{RESULT_SHA}</code><br>目录身份 <code>{ROW_SHA}</code></p>',
        '<p>双位置互补反馈稳态、速度 PI 积分误差为零：'
        'e<sub>ss</sub>=(1−k<sub>eff</sub>)ω<sub>ctrl</sub>/K<sub>p</sub>；'
        '负载端误差为 e<sub>ss</sub>/(scale·N)。N=81，Kp=32，T=0.1s。'
        '同坐标字面0.25保留0.006060171 rad稳态误差；有效1才为零。'
        '假设×4可使0.25映射至1，但不是来源证据；不判定作者错误。</p>',
        '<p>12个条件运行 / 4个拒绝；448000原生 RK4 积分步。起始已处于刚性参考速度，'
        '相对状态、积分和低通状态为零；省略未知摩擦、间隙、传动误差与LESO。'
        '两种速度增益物理单位为转矩或电流×Kt假设；1 Nm负载仅为独立敏感性测试。'
        '源ode3稳定多项式只是条件线性模型网格门槛，不是源求解器复现。</p>',
        '<table><thead><tr><th>坐标</th><th>转矩增益</th><th>有效前馈</th><th>负载 Nm</th>'
        '<th>步长 µs</th><th>最大实部 s⁻¹</th><th>源步长谱半径</th><th>积分步</th>'
        '<th>解析负载误差 rad</th><th>末值负载误差 rad</th></tr></thead><tbody>',
    ]
    for x in r['rows']:
        frame = '输出' if x['scale'] == 1/81 else '电机'
        analytic = ('拒绝' if x['native_ticks'] == 0
                    else f"{x['analytic_physical_load_error_rad']:.9g}")
        native = '未运行' if x['native_ticks'] == 0 else f"{x['native_final_load_error_rad']:.9g}"
        parts.append(f"<tr><td>{frame}</td><td>{x['torque_gain']:g}</td>"
            f"<td>{x['effective_gain']:.9g}</td><td>{x['load_Nm']:g}</td>"
            f"<td>{x['dt_s']*1e6:g}</td><td>{x['maximum_real_pole_per_s']:.6g}</td>"
            f"<td>{x['source_ode3_radius']:.6g}</td><td>{x['native_ticks']}</td>"
            f"<td>{analytic}</td><td>{native}</td></tr>")
    accepted = [x for x in r['rows'] if x['native_ticks']]
    sample = max(x['native_vs_independent_max_sample_state_abs'] for x in accepted)
    terminal = max(x['native_final_state_max_abs_error'] for x in accepted)
    parts += ['</tbody></table>',
        f'<p>与独立仿射矩阵指数最大混合状态数值差 {sample:.6e}；末值 {terminal:.6e}。'
        '不是物理范数或实验误差。有效20.25导致反号跟踪误差；电机坐标候选连续不稳定且'
        '源步长谱半径大于1，拒绝而非模拟发散，并非作者失稳判断。</p>',
        '<p>只核对已审核汇总、原文及代码身份；本页不重新积分，不含源图、原始波形或数据。'
        '此前 Fig.6 与 LESO 输入/相对阶问题保留；未复现源84.4%振动抑制，未经完整论文、'
        '真实控制器或独立硬件验收。</p></div>']
    return ''.join(parts)
