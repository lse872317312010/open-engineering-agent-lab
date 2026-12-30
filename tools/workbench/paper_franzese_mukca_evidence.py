"""Private, derived-only Franzese MUKCa recorded-encoder consistency display."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1038/s44172-026-00633-4"
ENTRY = "benchmarks/frontier_franzese_mukca.py"
MODULE = "benchmarks.frontier_franzese_mukca"
CODE_SHA = "8b7beab00eb628a02b40bd505437acb4a48516e6ce33de1814c6a8ed74ae4ecb"
RESULT_SHA = "64fa544a2816524916b451b671933c33d040d10e4e7cbe59e8df8edc2b690f29"
SOURCE_SHA = "1903acfb01ab3c73b8502babcd07329775bdc2b39f2b52ccd245d58a693b764a"
MODEL_SHA = "ab21f2b83253b158162a5484ed2b58460e32f22baa7a4fa03cdb595577dc26f1"
TRACE_SHA = "954b41e511a9de78c8f9008b9be578186b1230e1cca61d76b2cc5ac580e9b3ff"
COMMIT = "58cb04a203d3bd5694677d8e8248ef7240feb343"
ROOT = Path(__file__).resolve().parents[2]
ASSETS = {
    "calibrate_fk/parameter_optimizer.py": (
        "015374b338513b058070c9f9e64e2df502a2b81500f0db213fb9501d792b3d23"
    ),
    "calibrate_fk/utils.py": "0a3ce30123470f3b5fa3411772cbd7793365a8f98aefe8cd44256785717799f0",
    "calibrated_urdf/panda_3/kpis.yaml": (
        "4880e2995fde4ce1333de04a33e52a3b827812933e37e11730aafd4a7ceea81f"
    ),
    "calibrated_urdf/panda_3/panda.urdf": (
        "b9fdd6fba48b5d7b3bbcb503fdaa9c40b4bf7272ac886ac269002b443c961a6b"
    ),
    "data/panda_3/front/hole_0.csv": (
        "dbb3381b9adc320237f65411a4eb99c98cb96f51af8640f6b780d86c77d9a551"
    ),
    "data/panda_3/front/hole_1.csv": (
        "ecb7bce6a2b7689c502d1bf3bb552cac25e894de6056165e7779d5a511ad95c9"
    ),
    "data/panda_3/left/hole_0.csv": (
        "c6dc79e0dd05723245e01a9243e765e0f9e4ee33d424fa99f2378d939875c3b9"
    ),
    "data/panda_3/left/hole_1.csv": (
        "005df07250483e790ac42177eed4135db4b2d61e1f61a9377c21bd93aaaa0dcb"
    ),
    "data/panda_3/right/hole_0.csv": (
        "686695bbf1c544d5738357ed7822fe57b2302549aaa108327072f1f7bcb699a7"
    ),
    "data/panda_3/right/hole_1.csv": (
        "e64978bae469e5798a8546aaebdc8b143d5f95ad1062fc33f55562e82efe3b68"
    ),
    "paper_reproducibility.md": "38d8e167a3ee2ae4718db975f726fcaca9f715641826634c868c796a97e4c096",
    "urdf/panda.urdf": "f8934018be989d95795d5a63ea2762f481cad68bf17bac522f1692b26bfebf32",
}
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
LOCS = ("front", "left", "right")
COUNTS = ((31, 31), (30, 30), (44, 33))
METRICS = (
    "mean_absolute_consistency_m", "rms_consistency_m",
    "predicted_socket_distance_m", "distance_distortion_m",
)


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _bind(row):
    e = row.get("entrypoint")
    require(row.get("doi") == DOI and row.get("source_status") == "author_code_and_data_required"
            and row.get("input_policy") == "operator_local"
            and row.get("intake_cohort") == "frontier_dec30" and row.get("cohort_ref") is None
            and isinstance(e, dict) and e.get("path") == ENTRY and e.get("module") == MODULE
            and e.get("sha256") == CODE_SHA, "reviewed Franzese canonical entry differs")


def _metric(v):
    require(all(_num(v[k]) and v[k] >= 0 for k in METRICS)
            and v["rms_consistency_m"] >= v["mean_absolute_consistency_m"]
            and abs(v["distance_distortion_m"] -
                    abs(v["predicted_socket_distance_m"] - .05)) < 1e-13,
            "Franzese metric identity differs")


def _validate(r):
    require(
        r["paper_doi"] == DOI
        and r["paper_source"] == "https://pmc.ncbi.nlm.nih.gov/articles/PMC13421692/pdf/"
        and r["author_repository"] == "https://github.com/platonics-delft/kinematics_calibration"
        and r["author_commit"] == COMMIT
        and r["source_status"] == (
            "publisher VOR indexed PDF and original public author code/data bytes reviewed")
        and r["source_asset_hashes"] == ASSETS and len(ASSETS) == 12
        and r["source_transcription_sha256"] == SOURCE_SHA
        and r["model_description_sha256"] == MODEL_SHA
        and r["derived_trace_sha256"] == TRACE_SHA
        and r["source_data_kind"] == (
            "original recorded ball-in-socket joint configurations, no external Cartesian truth")
        and r["source_robot"] == "Panda3" and r["source_socket_distance_m"] == .05
        and r["source_recorded_joint_rows"] == 199 and r["native_transform_products"] == 5060
        and r["independent_external_pose_rows"] == 0
        and r["source_calibrated_saved_FK_rows"] == 60
        and r["source_optimizer_rerun"] is False and r["full_paper_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Franzese source identity or acceptance scope differs",
    )
    require(0 <= r["native_vs_independent_max_m"] < 1e-12
            and 0 <= r["saved_source_skip1_coordinate_max_m"] < 1e-12
            and .0004 < r["wrong_first_rows_coordinate_max_m"] < .0005
            and r["source_printed_table1_training_calibrated_MAE_m"] == .000184
            and r["source_printed_table1_test_calibrated_MAE_m"] == .000262,
            "Franzese source coordinate audit differs")
    cases = r["cases"]
    require(len(cases) == 12, "Franzese case inventory differs")
    for i, v in enumerate(cases):
        loc = (i % 6) // 2
        skip = i % 2
        require(v["model"] == ("nominal" if i < 6 else "calibrated")
                and v["location"] == LOCS[loc]
                and v["row_policy"] == ("source_skip1" if skip else "all")
                and v["sample_counts"] == [n-skip for n in COUNTS[loc]],
                "Franzese measured encoder row inventory differs")
        _metric(v)
        if i >= 6:
            require(v["mean_absolute_consistency_m"] < cases[i-6]["mean_absolute_consistency_m"],
                    "Franzese stored calibration effect differs")
    require(abs(cases[7]["mean_absolute_consistency_m"]-r["source_saved_kpi_MAE_m"]) < 1e-12
            and abs(cases[7]["distance_distortion_m"]-r["source_saved_kpi_distortion_m"]) < 1e-12,
            "Franzese saved KPI comparison differs")
    base = r["translation_gauge_base"]
    shifted = r["translation_gauge_shifted"]
    scaled = r["uniformly_scaled_model_metrics"]
    for v in (base, shifted, scaled):
        _metric(v)
    require(r["translation_gauge_offset_m"] == [.1, -.2, .3]
            and r["uniformly_scaled_model_factor"] == .01
            and all(abs(base[k]-shifted[k]) < 1e-14 for k in METRICS)
            and all(base[k] == cases[6][k] for k in METRICS)
            and abs(scaled["mean_absolute_consistency_m"] /
                    base["mean_absolute_consistency_m"]-.01) < 1e-12
            and scaled["distance_distortion_m"] > .049,
            "Franzese translation or scale negative differs")
    return r


def load_franzese_projection(result_path, result_sha, source_root, catalog_row):
    _bind(catalog_row)
    require(result_sha == RESULT_SHA, "reviewed Franzese result digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Franzese derived bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Franzese JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r, sort_keys=True, indent=2, allow_nan=False)+"\n").encode() == raw,
            "noncanonical Franzese result")
    _validate(r)
    root = Path(source_root).absolute()
    for name, digest in ASSETS.items():
        require(_digest(_file(root, name).read_bytes()) == digest, "Franzese source bytes differ")
    for name, digest in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest,
                "Franzese implementation bytes differ")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_franzese(p):
    r = p["report"]
    cases = r["cases"]
    graph = [
        '<svg viewBox="0 0 640 235" role="img" aria-label="Panda3 三位置一致性误差比较">',
        '<text x="8" y="16" font-size="12">各套筒内部预测球心一致性 (mm)，按作者读取规则</text>',
    ]

    def y(v):
        return 190-150*v/12

    for v in (0, 3, 6, 9, 12):
        graph.append(f'<text x="5" y="{y(v)+3:.2f}" font-size="10">{v}</text>'
                     f'<line x1="35" x2="630" y1="{y(v)}" y2="{y(v)}" stroke="#ddd"/>')
    for j, loc in enumerate(LOCS):
        for k, color in ((0, "#d65b45"), (1, "#2878b5")):
            v = cases[2*j+1+6*k]["mean_absolute_consistency_m"]*1000
            x = 80+j*180+k*54
            graph.append(f'<rect x="{x}" y="{y(v):.2f}" width="45" '
                         f'height="{190-y(v):.2f}" fill="{color}"/>'
                         f'<text x="{x}" y="{y(v)-4:.2f}" font-size="10">{v:.3f}</text>')
        graph.append(f'<text x="{100+j*180}" y="209" font-size="11">{loc}</text>')
    graph.append('</svg>')
    parts = [
        '<div class="panel" data-local-evidence="franzese-derived">',
        '<h4>Franzese 2026 · Panda3 两套筒关节运动学标定：真实编码器输入与保存标定比较</h4>',
        '<p>已核查作者公开仓库精确提交及12份源文件（原始编码器记录、标定前后 URDF、'
        '保存 KPI 与代码）。未在页面分发原始记录或机器人模型；VOR 在线索引而非保存原件。</p>',
        f'<p>作者提交 <code>{COMMIT}</code><br>审核代码 <code>{_h(p["code_sha"])}</code><br>'
        f'派生结果 <code>{_h(p["result_sha"])}</code><br>'
        f'模型 <code>{MODEL_SHA}</code><br>派生轨迹 <code>{TRACE_SHA}</code></p>',
        f'<p>{r["source_recorded_joint_rows"]} 条真实关节配置，'
        f'{r["native_transform_products"]:,} 次 OEAL 原生刚体变换组合；'
        f'独立 SciPy 参考最大坐标差 {r["native_vs_independent_max_m"]:.3e} m。'
        '这只是静态运动学算术和保存模型验证，不是外部位置测量。</p>',
        "".join(graph),
        '<p>红＝名义模型，蓝＝作者保存的标定模型。front 是源脚本指定训练位置；'
        'left/right 为另外两个保存位置，不认定与论文测试集完全相同。'
        '误差指标是各套筒内部预测球心离均值的距离，而非绝对末端精度。</p>',
        '<table><thead><tr><th>模型</th><th>位置</th><th>行规则</th><th>行数</th>'
        '<th>一致性 MAE (mm)</th><th>50 mm 距离偏差 (mm)</th></tr></thead><tbody>',
    ]
    for v in cases:
        parts.append(f'<tr><td>{v["model"]}</td><td>{v["location"]}</td>'
                     f'<td>{v["row_policy"]}</td><td>{sum(v["sample_counts"])}</td>'
                     f'<td>{v["mean_absolute_consistency_m"]*1000:.6f}</td>'
                     f'<td>{v["distance_distortion_m"]*1000:.6f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<h5>行选择反例与论文表1差异</h5>',
        f'<p>front 无表头的原始数字记录每孔31行，作者读取时各跳过首行；'
        f'保存60个 FK 坐标最大差 {r["saved_source_skip1_coordinate_max_m"]:.3e} m，'
        f'错取前60个对应坐标最大差 {r["wrong_first_rows_coordinate_max_m"]*1000:.3f} mm。'
        f'作者保存 KPI 一致性 {r["source_saved_kpi_MAE_m"]*1000:.6f} mm；'
        'VOR 表1的 Panda3 标定前后训练 8.79→0.184 mm、测试 10.6→0.262 mm。'
        '源保存标定、测试分区、名义初始化未确认完全相同，不将差异判为原论文错误。</p>',
        '<h5>可辨识性负例（人为代数构造）</h5>',
        '<p>所有预测位置平移 (+0.1, −0.2, +0.3) m，'
        '套筒内部一致性和距离偏差均保持不变，不能据此确定绝对位置。</p>',
        f'<p>将全部链路平移尺度缩小为1%，一致性误差也缩为1%，但50 mm距离偏差达到'
        f'{r["uniformly_scaled_model_metrics"]["distance_distortion_m"]*1000:.3f} mm；'
        '仅优化方差会产生错误几何。论文打印设备标称精度不能充当外部测量真值。</p>',
        '<p>零条独立外部位姿测量，未重跑优化器，未声称完整论文或硬件验收。</p>',
        '</div>',
    ]
    return "".join(parts)
