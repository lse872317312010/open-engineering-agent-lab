"""Private projection of one frozen Hinkkanen harmonic witness; no native replay."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tia.2015.2495288"
ROW_SHA = "fab9277549b35b2bc83ba30eb7e96747b97e688e4ed5ed41d174e2fd6bde8388"
MANIFEST_SHA = "1a5c6a6b48502b9ce0661c58e8988bff8148b51444200f5c84e71ff4224fb826"
RESULT_SHA = "c9d767e2952848d6a73e333678ad8e1f568750d6c5741b26202265088f02c48d"
CODE_SHA = "901eb8774fd54affd703ae9151dd9d1a98550633760dd80d90f4bbe26a71edea"
SOURCE_SHA = "db93b60b9c6fe358ef5c7179306bfffb79c4bde50e99acf7792d527e7b0f08f6"
CODE = "benchmarks/hinkkanen_frequency_scope.py"
PINS = {
    CODE: CODE_SHA,
    "examples/paper/hinkkanen_syrm.md": SOURCE_SHA,
    "benchmarks/reproduce_hinkkanen.py": (
        "3dc8b4f7d663060b778ab0bf6c809beb006173f8f361d34ce8e44af4261866e3"
    ),
    "benchmarks/hinkkanen_reference.py": (
        "23f7b1603aeac56680687f0ea66b03593343cf4bd6dfbad1d45f63edd1fb5345"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
LABELS = {
    "d4_eq": "D4 公式",
    "d4_printed": "D4 印刷增益",
    "d2_eq": "D2 公式",
    "d2_printed": "D2 印刷增益",
    "d2_endpoint": "D2 端点假设",
    "d4_old_angle": "D4 旧角度负例",
}


def _aggregate(r):
    require(
        r["doi"].lower() == DOI and r["schema"] == "oeal.hinkkanen-frequency-scope/1"
        and r["code_sha256"] == CODE_SHA and r["source_transcription_sha256"] == SOURCE_SHA
        and r["prior_runner_sha256"] == PINS["benchmarks/reproduce_hinkkanen.py"]
        and r["reference_sha256"] == PINS["benchmarks/hinkkanen_reference.py"]
        and r["dependency_sha256"] == {k: v for k, v in PINS.items() if k != CODE}
        and r["native_core_sha256"] == {
            k: PINS["src/" + k.replace(".", "/") + ".py"]
            for k in ("oeal.models.pmsm", "oeal.multiphysics", "oeal.transforms")
        }
        and r["period_s"] == .0005 and r["electrical_frequency_hz"] == 200
        and r["reference_frequency_hz"] == 100 and r["peak_reference_a"] == 1
        and r["native_holds"] == 240 and r["rk4_substeps"] == 15360
        and set(r["cases"]) == set(LABELS),
        "Hinkkanen reviewed model/source/clock differs",
    )
    target = complex(r["target"]["real"], r["target"]["imag"])
    z = complex(math.cos(math.tau / 20), math.sin(math.tau / 20))
    p = 1 - math.exp(-math.tau * 100 * .0005)
    require(abs(z * (z - (1 - p)) * target - p) < 1e-14, "Eq32 target differs")
    out = []
    for key, label in LABELS.items():
        item = r["cases"][key]
        g = item["response_a_per_a"]
        mat = [[complex(g["real"][i][j], g["imag"][i][j]) for j in range(2)] for i in range(2)]
        cross = max(abs(mat[0][1]), abs(mat[1][0]))
        error = max(abs(mat[i][j] - (target if i == j else 0))
                    for i in range(2) for j in range(2))
        require(
            math.isclose(cross, item["cross_axis_max_a_per_a"], abs_tol=1e-14)
            and math.isclose(error, item["target_complex_max_error"], abs_tol=1e-14)
            and 0 <= item["reference_max_error_a"] < 2e-8
            and 0 <= item["periodic_current_closure_a"] < 2e-8
            and 0 <= item["periodic_sum_closure_a"] < 2e-8
            and 0 <= item["periodic_held_closure_v"] < 2e-7,
            "Hinkkanen harmonic comparison or closure differs",
        )
        out.append(dict(label=label, dq=abs(mat[0][1]), qd=abs(mat[1][0]),
                        max_error=error, parity=item["reference_max_error_a"]))
    require(out[0]["max_error"] < 2e-8 and out[1]["max_error"] > .002
            and all(x["max_error"] > 1 for x in out[2:5])
            and out[5]["max_error"] > 5, "Hinkkanen positive/negative distinction differs")
    return dict(target=target, cases=out)


def load_hinkkanen_frequency_projection(path, result_sha, raw, row):
    require(
        type(raw) is dict and document_hash(raw) == MANIFEST_SHA
        and type(row) is dict and document_hash(row) == ROW_SHA,
        "canonical Hinkkanen frontier identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Hinkkanen frequency aggregate required")
    p = Path(path).absolute()
    data = _file(p.parent, p.name).read_bytes()
    require(len(data) == 10226 and _digest(data) == RESULT_SHA, "Hinkkanen aggregate differs")
    r = json.loads(data)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == data,
            "Hinkkanen canonical aggregate differs")
    for name, digest in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest,
                "Hinkkanen reviewed source or code differs")
    return _aggregate(r)


def render_local_hinkkanen_frequency(p):
    target = p["target"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="hinkkanen-frequency">',
        "<h4>Hinkkanen · Eq32 100Hz 周期稳态复增益</h4>",
        "<p>既有已审核 Aalto 手稿转写，本次未获取新 PDF，不是原件字节核验。"
        "标称固定速零永磁磁链 SyRM，电气200Hz、0.5ms采样。"
        "100Hz来自源设计极点频率，不是源扫频试验或测得带宽。"
        "两个正交1A峰值参考，以解析周期稳态初始化；每轴20拍，6分支共240次"
        "原生保持/15360 RK4子步，理想无电压限幅，不是从静止起步。</p>",
        f"<p>Eq32 目标对角复增益 {target.real:.9f}{target.imag:+.9f}j A/A，"
        "含两拍延时。独立静止坐标磁链DOP853基响应与复平衡求解，"
        "原生轨迹直接逐周期解调。方向定义：输出d／输入q，输出q／输入d。</p>",
        f"<p>转写 <code>{SOURCE_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<table><thead><tr><th>分支</th><th>|d←q| A/A</th><th>|q←d| A/A</th>"
        "<th>目标复差最大 A/A</th><th>独立参考差最大 A</th></tr></thead><tbody>",
    ]
    for row in p["cases"]:
        parts.append(
            f"<tr><td>{row['label']}</td><td>{row['dq']:.9g}</td>"
            f"<td>{row['qd']:.9g}</td><td>{row['max_error']:.9g}</td>"
            f"<td>{row['parity']:.3e}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>端点近似为既有事后假设（Euler F／无损 G），较接近附录"
        "不保证在本条件精确物理保持下达到 Eq32；D2原附录失败继续保留。"
        "旧角度负例只改变施加电压坐标时序，控制器记忆不变。"
        "周期状态闭合按电流A、积分和A、保持V分别核验。"
        "不重跑既有阶跃或极点网格；不推定作者实现、误差、母线/PWM、启动收敛、"
        "一般稳定性、实测频响、原论文数值或硬件验收，四门槛不变。</p></section>"
    )
    return "".join(parts)
