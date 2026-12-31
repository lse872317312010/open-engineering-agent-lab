"""Private original Table 7/Fig. 15 summary, without fitting or replay."""

import json
from pathlib import Path

from benchmarks import tulupov_table7_firmware as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.5281/zenodo.22767461"
ROW_SHA = "8d1f1c4ddb0a0f55a471750dd28ae4a2e9d589c4800a2d545516eafae7ca75a5"
MANIFEST_SHA = "d5358467b543e22d593251d05b97bf7f8513796c82f891b3a0d27c1bcf5f28c0"
RESULT_SHA = "2eef11031e31375c948558d0194a443580e3dee6db4b20f7b5bf4a1a54b482e9"
CODE_SHA = "c4b68e223786d6a38961c6a82907ea84351e12e98f9c9929ff568e35816bd70e"


def load_tulupov_table7_firmware_projection(result_path, result_sha, source, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "Tulupov canonical catalog/manifest differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Tulupov Table7/Fig15 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 13797 and _digest(raw) == RESULT_SHA, "Tulupov aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Tulupov canonical aggregate differs",
    )
    require(
        r["doi"] == DOI
        and r["data_doi"] == "10.5281/zenodo.21826940"
        and r["source_commit"] == b.prior.COMMIT
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == {**b.PINS, **b.prior.PINS}
        and all(r[k] is False for k in ("original_full_paper_accepted", "independent_hardware")),
        "Tulupov reviewed identity/scope differs",
    )
    require(
        _digest(_file(b.ROOT, "benchmarks/tulupov_table7_firmware.py").read_bytes()) == CODE_SHA,
        "Tulupov reviewed runner differs",
    )
    for name, pin in r["dependency_sha256"].items():
        require(_digest(_file(b.ROOT, name).read_bytes()) == pin, "Tulupov dependency differs")
    assets = b.prior.assets(source)
    members, _ = b.prior.source_manifest(assets)
    require(
        r["source_assets"] == {k: list(v) for k, v in b.prior.ASSETS.items()}
        and all(members.get(n) == v for n, v in r["source_manifest"].items()),
        "Tulupov source version/manifest differs",
    )
    a, f = r["table7"], r["fig15"]
    require(
        a["compatible"] == 34
        and a["total"] == 35
        and a["native_deployed"] is False
        and a["all_predictions_offline"] is True
        and a["rectangular_counts"] == [372, 396, 15]
        and a["verdict"] == "not_all_display_fields_compatible"
        and [
            (k, n)
            for k, fields in a["fields"].items()
            for n, v in fields.items()
            if not v["compatible"]
        ]
        == [("constant_dq", "cross_rmse")]
        and f["compatible"] == 6
        and f["total"] == 6
        and f["common_count"] == 22
        and f["controller_replayed"] is False
        and f["measured_torque_source_only"] is True
        and f["verdict"] == "all_display_fields_compatible",
        "Tulupov reviewed comparison scope differs",
    )
    return r


def render_local_tulupov_table7_firmware(r):
    a, f = r["table7"], r["fig15"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="tulupov-table7-firmware">',
        "<h4>Tulupov · Table7 与 Fig15 原始数值对照（两项独立门槛）</h4>",
        "<p>精确v1.0预印本和v2.0.0补充包。核验原文件和冻结聚合，"
        "不执行作者代码、训练或仿真。仅汇总，不发布源文件。</p>",
        "<h5>Table7 静态模型比较：34/35，未全部相容</h5>",
        "<p>372训练点（电机976.5rpm）/396跨速点（2929.5rpm）/15随机点，"
        "全部在源矩形域；非OEAL更严格物理凸包准入，不在留出集拟合。"
        "印刷值按末位半单位区间比较，整数存储字段精确比较。</p>",
        "<table><thead><tr><th>模型</th><th>值数/字节</th><th>训练RMSE Nm</th>"
        "<th>跨速RMSE Nm</th><th>随机RMSE Nm</th><th>随机MAE Nm</th>"
        "<th>随机MaxAE Nm</th></tr></thead><tbody>",
    ]
    for k, label in (
        ("constant_dq", "常参数dq"),
        ("quadratic", "二次多项式"),
        ("cubic", "三次多项式"),
        ("bilinear", "双线性LUT"),
        ("cotm", "COTM"),
    ):
        z = a["fields"][k]
        parts.append(
            f"<tr><td>{label}</td><td>{z['values']['actual']:.0f}/{z['bytes']['actual']:.0f}</td>"
        )
        for name in ("calibration_rmse", "cross_rmse", "random_rmse", "random_mae", "random_maxae"):
            v = z[name]
            parts.append(
                f"<td>{v['actual']:.9f} / {v['printed']} "
                f"{'相容' if v['compatible'] else '不相容'}</td>"
            )
        parts.append("</tr>")
    parts.extend(
        [
            "</tbody></table>",
            "<p>常参数dq跨速RMSE 14.334998036410196 Nm，印刷14.34，"
            "比下界14.335少0.000001963590 Nm；独立高精度审查确认，保留失败，不判作者错误。"
            "LUT 22×18，372实节点、4线性补点、20最近补点；"
            "训练零误差属插值。印刷float32存储仅计模型值，"
            "不含40轴值、未折叠时4个多项式标准化参数，不是总固件内存。</p>",
            "<h5>Fig15 实测记录汇总：6/6 印刷相容（非新硬件）</h5>",
            "<p>新旧固件各22个记录，22个相同指令转矩，"
            "按共同参考分别比较实际来源的轴转矩；不是同步采样、"
            "重跑闭环或对改进原因作因果归因。</p>",
            "<table><thead><tr><th>固件</th><th>R²</th><th>RMSE Nm</th>"
            "<th>MAE Nm</th></tr></thead><tbody>",
        ]
    )
    for k, label in (("new", "新"), ("old", "旧")):
        z = f["fields"][k]
        parts.append(
            f"<tr><td>{label}</td>"
            + "".join(
                f"<td>{z[n]['actual']:.9f} / {z[n]['printed']}</td>" for n in ("r2", "rmse", "mae")
            )
            + "</tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>Fig15只确认精确原记录和统计值相容；"
            "不提高完整论文、原生闭环或独立硬件验收。"
            "历史Table5/6/8及原归一化失败不变。</p></section>"
        ]
    )
    return "".join(parts)
