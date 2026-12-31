"""Opt-in Franzese six pose-file static geometry diagnostic; no raw records or replay."""

import hashlib
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_franzese_mukca_evidence import ASSETS, COMMIT
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1038/s44172-026-00633-4"
ROW_SHA = "f554eb51220c9bf28b03dc261b22403a1a73da563acd0d8eb5d4b91d0d9b9f06"
MANIFEST_SHA = "c23c024f6b83eb05e5adb4cae16aa3db4b63729a0eb850ef0e4624dbb1937c1c"
CODE_SHA = "ba6133a08ca165ccc47364d51f0a441c4d2417d3ad818434601c64161375d1cd"
RESULT_SHA = "f9cd4f0f87664bacd776c0da7589ea9895f05e972de7e81722d07bedcb046150"
RESULT_BYTES = 133821
ENTRY = "benchmarks/franzese_pose_geometry.py"
POSE_PINS = {
    "data/panda_3/front/hole_0_pose.csv": [
        "fba614d3b81192de21eede92645df5fe170d3c1acc1f222bb60c88872a2ecf5c",
        "acbd4d636d1d116913f9c26bf9bf4fdbed006d21",
    ],
    "data/panda_3/front/hole_1_pose.csv": [
        "f68883bc5a9d023327e5a66b70a925d6533ffd3667c9588d214e0db888a6620c",
        "37a3897ec2ef9366317de9e10fc7062f77a1c8c8",
    ],
    "data/panda_3/left/hole_0_pose.csv": [
        "572c452f16aeee4cd3fad582f932269e7c5a0a5fd4601c2b7674b1c9008308df",
        "b1a8c2a732e1ea03fcaed57ea83f59f12dbf5136",
    ],
    "data/panda_3/left/hole_1_pose.csv": [
        "edbad9705fa67f08cb561ff0276a915c840f390f38f187084db1fa584cac60c5",
        "26a673172c0c5d566f431a76ecbfeda4f198b24a",
    ],
    "data/panda_3/right/hole_0_pose.csv": [
        "c7bb7222a7dba78d687617a3b0b05519ca9420794e525eda0316b2fcb3d6cb05",
        "5f2d46ce650f4544b044508a2c2aae032fe8527c",
    ],
    "data/panda_3/right/hole_1_pose.csv": [
        "a3fadc80e6dc6718c7331f3c216a3a86d30ff3340c68dccdc5c2d5cb4df372bb",
        "5faf11d3f0021788c3264b44405d6076ba4a1020",
    ],
}
METADATA_PINS = {
    "LICENSE": [
        "5c99e58fd6214f2f23ae975bfc69eacd90fcc9430945545494c29b01ad0e7338",
        "a6474d41805d26eb8bb394524c887d2d71257a37",
    ],
    "data/README.md": [
        "47eae7c0467f089d6a4d944afe51e20d727af523ff63f4c319a7c4c023911974",
        "45c307d3291f9770d2071a8cfcc237347bc8552e",
    ],
}
PINS = {
    "benchmarks/frontier_franzese_mukca.py": (
        "8b7beab00eb628a02b40bd505437acb4a48516e6ce33de1814c6a8ed74ae4ecb"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
FRAMES = {
    "panda_joint8": "法兰",
    "panda_hand_joint": "手部",
    "panda_hand_tcp_joint": "TCP",
    "ball_joint": "球中心",
}


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["author_commit"] == COMMIT
        and r["prior_asset_hashes"] == ASSETS
        and r["pose_asset_hash_blob"] == POSE_PINS
        and r["metadata_asset_hash_blob"] == METADATA_PINS
        and r["code_dependencies"] == PINS
        and r["runner_sha256"] == CODE_SHA
        and r["runtime"] == {"numpy": "2.3.5"}
        and r["tolerances_pos_m_angle_rad"] == [[0.0001, 0.001], [0.00001, 0.0001]]
        and r["source_q_rows"] == 199
        and r["source_pose_like_rows"] == 204
        and r["native_transform_products"] == 4378
        and r["independent_translation_max_m"] < 1e-12
        and r["independent_rotation_matrix_max"] < 1e-12
        and r["source_timestamp_rows"] == 0
        and r["independent_external_pose_rows"] == 0
        and r["source_pose_producer_frame_documented"] is False
        and r["source_original_pdf_bytes_verified"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Franzese reviewed static pose source or scope differs",
    )
    cases = r["cases"]
    s = r["summary"]
    keys = [(k, f, q) for k in ("nominal", "calibrated") for f in FRAMES for q in ("wxyz", "xyzw")]
    require(
        [(a["location"], a["socket"]) for a in cases]
        == [(loc, i) for loc in ("front", "left", "right") for i in (0, 1)]
        and [a["q_rows"] for a in cases] == [31, 31, 30, 30, 44, 33]
        and [a["pose_rows"] for a in cases] == [34, 31, 31, 30, 44, 34]
        and [a["nominal_tcp_wxyz_primary"]["matched"] for a in cases] == [28, 28, 28, 28, 41, 28]
        and [a["nominal_tcp_wxyz_strict"]["matched"] for a in cases] == [15, 12, 12, 13, 18, 12]
        and s["primary_matched"] == 181
        and s["strict_matched"] == 82
        and s["primary_unmatched_q"] == 18
        and s["primary_unmatched_pose"] == 23
        and s["primary_q_without_pos_candidate"] == 4
        and s["primary_pose_without_pos_candidate"] == 9
        and s["primary_q_with_pos_but_no_joint_candidate"] == 14
        and s["primary_pose_with_pos_but_no_joint_candidate"] == 14
        and s["primary_same_index"] == 169
        and s["primary_skip_first_q_only_same_index"] == 0
        and s["primary_skip_first_both_same_index"] == 163
        and s["primary_multi_candidate_q"] == 0
        and s["primary_multi_candidate_pose"] == 0
        and s["primary_optimal_sequence_product"] == 1
        and s["other_alternative_count"] == 90
        and s["other_alternative_matched"] == 0
        and all(
            [(a["model"], a["frame"], a["quaternion_order"]) for a in c["alternatives"]] == keys
            for c in cases
        ),
        "Franzese correspondence or negative evidence differs",
    )
    alt = []
    for i, (kind, frame, order) in enumerate(keys):
        rows = [a["alternatives"][i] for a in cases]
        matched = sum(a["candidate_alignment"]["matched"] for a in rows)
        ms = [a["nominal_selected_indices_metrics"] for a in rows]
        n = sum(a["count"] for a in ms)
        require(
            n == 181
            and matched
            == (181 if (kind, frame, order) == ("nominal", "panda_hand_tcp_joint", "wxyz") else 0),
            "Franzese alternative alignment differs",
        )
        alt.append(
            dict(
                model=kind,
                frame=frame,
                order=order,
                matched=matched,
                pos_rms_m=math.sqrt(sum(a["count"] * a["position_rms_m"] ** 2 for a in ms) / n),
                angle_rms_rad=math.sqrt(
                    sum(a["count"] * a["orientation_rms_rad"] ** 2 for a in ms) / n
                ),
            )
        )
    return dict(
        summary=s,
        cases=[
            dict(
                location=a["location"],
                socket=a["socket"],
                q_rows=a["q_rows"],
                pose_rows=a["pose_rows"],
                primary=a["nominal_tcp_wxyz_primary"],
                strict=a["nominal_tcp_wxyz_strict"]["matched"],
            )
            for a in cases
        ],
        alternatives=alt,
        parity=(r["independent_translation_max_m"], r["independent_rotation_matrix_max"]),
    )


def load_franzese_pose_projection(result_path, result_sha, source_root, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Franzese catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Franzese pose aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Franzese pose bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Franzese pose aggregate",
    )
    root = Path(source_root).absolute()
    require(
        root.resolve() == root and root.is_dir(), "canonical operator-local author source required"
    )
    for name, digest in ASSETS.items():
        require(_digest(_file(root, name).read_bytes()) == digest, "Franzese prior asset differs")
    for name, (digest, blob) in (POSE_PINS | METADATA_PINS).items():
        data = _file(root, name).read_bytes()
        require(
            _digest(data) == digest
            and hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == blob,
            "Franzese added asset differs",
        )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Franzese exact code pin differs"
        )
    return _aggregate(r)


def render_local_franzese_pose(p):
    s = p["summary"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="franzese-pose-geometry">',
        "<h4>Franzese MUKCa · 六文件三维位置/姿态静态配对验证</h4>",
        "<p>原作者MIT仓库精确提交及既有12项原始关节记录、模型和源码哈希；"
        "另6份pose-like记录和2份许可/数据说明文件的SHA-256及Git blob身份。"
        "论文正式出版文本在线曾审阅，未核对PDF字节；数据说明未定义pose记录的生产器、"
        "实际坐标框架或时间戳，不能把pose当外部实测真值。"
        "仅假设前3列为m、后4列四元数，分别比较wxyz/xyzw，单位范数偏差"
        f"最大{s['source_pose_norm_deviation_max']:.3e}，条件归一化。"
        "不展示原数据、行号对应关系、路径或源代码。</p>",
        f"<p>作者提交 <code>{COMMIT}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<h5>几何候选配对（非时间对齐）</h5>",
        "<p>199关节记录、204 pose-like记录，三文件数量不等。"
        "事先声明位置≤0.1mm且SO(3)角≤0.001rad；"
        "另严格敏感度≤10µm且≤0.0001rad。使用已有OEAL静态SE(3)组合DAG，"
        "名义/标定URDF各四个前缀；对候选边求最大严格单调匹配，并计不同最优序列。"
        "原始行数失配不自动修复；配对仅是几何候选、非同步证明。"
        "主条件名义TCP/wxyz的181条匹配均唯一，未选18关节/23 pose；"
        "其中4关节/9 pose无位置候选，双方各14有位置但无同时满足姿态条件。"
        "同序号169、假设仅关节端跳首行0、双方跳首行163；"
        "不是作者优化KPI读入程序的重新认证。严格阈值82。"
        "其他90个模型/帧/四元数组合在同一主阈值0匹配。</p>",
        "<table><thead><tr><th>位置/孔</th><th>关节/pose行数</th><th>主匹配/严格</th>"
        "<th>未选关节/pose</th><th>同序号</th><th>不同最优序列数</th></tr></thead><tbody>",
    ]
    for a in p["cases"]:
        b = a["primary"]
        parts.append(
            f"<tr><td>{a['location']} / {a['socket']}</td>"
            f"<td>{a['q_rows']}/{a['pose_rows']}</td><td>{b['matched']}/{a['strict']}</td>"
            f"<td>{b['unmatched_q']}/{b['unmatched_pose']}</td><td>{b['same_index_eligible']}</td>"
            f"<td>{b['optimal_sequence_count']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h5>同一181名义选中几何配对上的替代模型/帧/四元数</h5>",
            "<p>下表独立候选匹配数与固定主几何配对上的位置/姿态RMS分开；"
            "固定对应不代表原记录确实同步。标定模型与名义近似pose的差异不是外部定位误差，"
            "不能用于判定校准质量或恶化。</p>",
            "<table><thead><tr><th>模型</th><th>帧</th><th>四元数</th>"
            "<th>候选单调匹配数</th><th>同配对位置 RMS m</th><th>同配对姿态 RMS rad</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in p["alternatives"]:
        label = "名义" if a["model"] == "nominal" else "标定"
        parts.append(
            f"<tr><td>{label}</td><td>{FRAMES[a['frame']]}</td><td>{a['order']}</td>"
            f"<td>{a['matched']}</td><td>{a['pos_rms_m']:.9f}</td><td>{a['angle_rms_rad']:.9f}</td></tr>"
        )
    ep, er = p["parity"]
    parts.append(
        "</tbody></table><p>4,378次原生静态刚体变换乘积；"
        f"独立平移数值最大差{ep:.3e}m，旋转矩阵元素差{er:.3e}（无量纲）。"
        "不是机器人动力学步数。无时间戳、无独立外部pose行、未重跑校准优化器、"
        "无硬件验证；不改原目录状态。</p></section>"
    )
    return "".join(parts)
