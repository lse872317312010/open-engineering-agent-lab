"""Private measured-input firmware evidence; no author code or replay."""
import json
from pathlib import Path

from benchmarks import lizarraga_firmware_replay as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
ROW_SHA = "0b57755d0763b57e9c759169437dbb330acaaa8890f841ad0b29957409fb1d18"
MANIFEST_SHA = "e0e08828983d7bf8cb919f2b617f7cbbbdd8033b3b0b1a52a43b1d86b153ba76"
RESULT_SHA = "9ae8a19a4d44cf62bd23168f8011aa30f07abd854e9fcf5122389beb379200ef"
CODE_SHA = "873040582ac542d72c8bb4fc3d5ca0c9d3e24117b41e75a195d01c57f604921b"


def load_lizarraga_firmware_projection(result_path, result_sha, source, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Lizarraga canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "reviewed Lizarraga aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 40155 and _digest(raw) == RESULT_SHA,
            "Lizarraga exact aggregate differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "Lizarraga canonical aggregate differs")
    require(r["doi"] == DOI and r["source_commit"] == b.COMMIT
            and r["source_tree_sha256"] == b.TREE_SHA
            and r["runner_sha256"] == CODE_SHA and r["core_pins"] == b.PINS
            and r["host_harness_sha256"] == b.sha(b.HARNESS.encode())
            and all(r[k] is False for k in (
                "actual_firmware_binary_verified", "native_closed_loop",
                "original_scientific_acceptance", "independent_hardware",
                "measured_terminal_voltage_available", "source_paper_campaign_mapping_verified")),
            "Lizarraga reviewed source/code/scope differs")
    require(_digest(_file(b.ROOT, "benchmarks/lizarraga_firmware_replay.py").read_bytes())
            == CODE_SHA, "Lizarraga reviewed runner differs")
    blobs, _ = b.pinned(source)
    require(len(blobs) == 43
            and r["source_files"] == {
                k: {"bytes": len(v), "sha256": b.sha(v)} for k, v in blobs.items()},
            "Lizarraga exact reviewed source/blob manifest differs")
    require(r["command_samples"] == 3388 and r["actual_controller_updates"] == 3360
            and len(r["rows"]) == 28, "Lizarraga reviewed inventory differs")
    return r


def render_local_lizarraga_firmware(r):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="lizarraga-firmware">',
        "<h4>Lizarraga · 实测输入固件命令与Policy时序</h4>",
        "<p>作者MIT Git精确commit，43个blob（含28个实验记录与2个代际状态）；"
        "本次核验源文件/代码/聚合，不执行作者代码、MAT解码或控制仿真。"
        "前次20条六月惩罚诊断保留；本次另含8条独立四月首代记录，"
        "非已确认论文60×8批次。</p>",
        "<p>同一实测编码器输入：25ms记录/控制调度、500ms阶跃、3000ms终止；"
        "独立于1kHz/8bit PWM。初始0为强制日志标记，没有C/Policy，"
        "不是实测桥臂命令。记录u为Policy前整数命令；"
        "比较的有效命令严格为Policy后、finish前的代码推断。"
        "3000ms行后立即停止，无后续保持；不推断终端PWM。</p>",
        "<p>此前冻结的Python逐操作binary32和主机C++模拟G/stop_G路径："
        "3388/3388记录命令一致（3360次实际控制更新）。"
        "主机代码复现非历史固件二进制；没有端电压/驱动电流实测。</p>",
        "<table><thead><tr><th>实测输入组</th><th>日志/更新</th>"
        "<th>命令不符</th><th>积分保持/死区</th>"
        "<th>Policy后误作日志</th><th>旧y</th><th>无死区重置</th>"
        "<th>无条件积分</th><th>绝对角超135°</th></tr></thead><tbody>",
    ]
    for cohort, label in zip(b.COHORTS, ("六月补充", "四月名义"), strict=True):
        rows = [q for q in r["rows"] if q["cohort"] == cohort]

        def total(key, rows=rows):
            return sum(q[key] for q in rows)

        def mismatches(key, rows=rows):
            return sum(q["negative"][key]["mismatch_ticks"] for q in rows)

        parts.append(
            f"<tr><td>{label}</td><td>{len(rows)}/{total('closed_loop_command_updates')}</td>"
            f"<td>{sum(q['command']['mismatch_ticks'] for q in rows)}</td>"
            f"<td>{total('conditional_integrator_holds')}/{total('deadband_ticks')}</td>"
            f"<td>{total('conditional_driver_command_changes')}</td>"
            f"<td>{mismatches('stale_y')}</td><td>{mismatches('no_deadband_reset')}</td>"
            f"<td>{mismatches('unconditional_integrator')}</td>"
            f"<td>{total('source_abs_angle_guard_exceeded')}/{len(rows)}</td></tr>"
        )
    parts += [
        "</tbody></table><p>六月负例难以区分积分/重置；四月138处Policy前后不一致"
        "（最大38计数）、旧y/无死区重置/无条件积分分别546/367/277处。"
        "这些都是同一输入的反例，不是被控对象动态仿真或硬件实验。28条采集标记为真，"
        "但P≥Jfail，非控制成功；原论文整批、原生动态闭环、独立硬件均未知。"
        "不公开原始日志，不改变历史门槛。</p></section>",
    ]
    return "".join(parts)
