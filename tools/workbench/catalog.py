"""Restore pinned OEAL experiment artifacts and index offline results."""

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / "outputs/workbench"
OUT = ROOT / "outputs/workbench-results"
REPO = "lse872317312010/open-engineering-agent-lab"
ALIASES = {
    "p6-dashboard": "p6-report-and-evidence",
    "p7-dq": "p7-dq-complete",
    "p7-angle-dynamics": "p7-angle-dynamics",
    "p7-fea-baseline": "p7-fea-report",
    "p7-current-holdout": "p7-current-report",
    "p7-femm-motor": "p7-femm-report",
    "p7-pyleecan": "p7-pyleecan-interactive-report",
    "p7-pyleecan-angle": "p7-angle-interactive-report",
}
EXTRA = {
    "p1-evidence": ("P0 / P1 · 原生电机与电流环基准", "1356"),
    "qemu-arm-processor-evidence": ("P5 · QEMU ARM 处理器验证", "68"),
    "p5-cross-compile-only": ("P5 · 交叉编译与 Float32 内核", "8"),
    "p7-simulation-evidence": ("P7 · 电热反馈、定子热场与长时损耗", "2567"),
    "p7-dq-report": ("dq 标定 · 后续坐标数据（仅记录）", "26"),
    "p8-interactive-map-report": ("P8 · 外部磁图拟合与空间留出", "267"),
    "coupling-report": ("P6 · 中点耦合", "257"),
    "energy-report": ("P6 · 能量核算", "2567"),
    "p6-open-models-report": ("P6 · 开放模型", "247"),
    "unified-design-report": ("P6 · 联合设计", "1257"),
    "open-engineering-report": ("P7 · 2026-11-05 发布快照", "2367"),
}
TITLES = {
    "msl-configured-drive": "MSL · 可配置电驱与冷却",
    "msl-rc": "MSL · 参数化 RC 热网络",
    "p7-refinement": "公开电机 · 角度网格细化与反电势",
}
GROUPS = {
    "1": "cyclic-mismatch joint-robustness fmi-host p7-current-holdout",
    "2": "joint-fmi joint-robustness cyclic-mismatch p6-dashboard",
    "3": (
        "fmi-host fmi-servo p7-angular p7-angle-dynamics p7-cogging p7-dq p7-drive-cycle "
        "p7-femm-motor p7-locked p7-loaded p7-rotation p7-multirate"
    ),
    "4": "p7-femm-motor p7-femm-nonlinear p7-pyleecan p7-pyleecan-angle",
    "5": (
        "p6-dashboard joint-fmi joint-robustness cyclic-mismatch fmi-servo p7-angle-dynamics "
        "p7-drive-cycle p7-multirate p7-transient"
    ),
    "6": (
        "joint-robustness cyclic-mismatch p7-bdm p7-conservative p7-current-holdout "
        "p7-fea-baseline p7-loaded-mesh p7-refinement msl-identification "
        "msl-identification-robustness"
    ),
    "7": (
        "joint-robustness cyclic-mismatch p7-loaded-mesh p7-rotation p7-multirate p7-rom "
        "p7-param-rom p7-drive-cycle p7-angle-dynamics p7-angular p7-cogging p7-transient"
    ),
    "8": "p7-param-rom p7-multirate",
}


def inputs():
    for file in sorted((ROOT / "reports").glob("*.html")):
        if file.stem == "workbench":
            continue
        key = file.stem
        title = re.search("<title>(.*?)</title>", file.read_text("utf8"))[1]
        groups = {i for i, keys in GROUPS.items() if key in keys.split()}
        if key.startswith(("msl-", "p7-")):
            groups.add("2")
        if key.startswith(("msl-", "fmi-", "openmodelica", "joint-fmi")):
            groups.add("4")
        if key.startswith("msl-"):
            groups.add("7")
        yield (
            key,
            ALIASES.get(key, key + "-report"),
            TITLES.get(key, title.removeprefix("OEAL · ")),
            "".join(sorted(groups)),
        )
    for key, (title, groups) in EXTRA.items():
        yield key, key, title, groups


def restore(name, meta, download):
    file = CACHE / (name + ".zip")
    if not file.exists() and download:
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix(".part")
        with tmp.open("wb") as stream:
            args = ["gh", "api", "repos/" + REPO + "/" + meta["api"]]
            if meta["api"].startswith("releases/"):
                args.extend(["-H", "Accept: application/octet-stream"])
            subprocess.run(args, stdout=stream, check=True)
        verify(tmp, meta)
        tmp.replace(file)
    if not file.exists():
        raise FileNotFoundError(f"{file} missing. Run catalog.py --download")
    verify(file, meta)
    return file


def verify(file, meta):
    digest = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    if digest.hexdigest() != meta["sha256"]:
        raise ValueError(f"Digest mismatch: {file}")


def index_file(folder, entry, rel):
    file = folder / rel
    if file.suffix.lower() == ".csv":
        with file.open(encoding="utf-8-sig", newline="") as stream:
            head = next(csv.reader(stream), [])
        if head:
            head[0] = head[0].removeprefix("# ")
        prefix = ""
        if entry["key"] == "p1-evidence" and rel.startswith("p1/") and len(head) == 13:
            # Headerless np.savetxt output in validate_p1.py, FOCTrace.samples.
            head = (
                "time_s id_a iq_a mechanical_speed_rad_s mechanical_angle_rad "
                "vd_v vq_v duty_a duty_b duty_c id_reference_a iq_reference_a "
                "voltage_limited"
            ).split()
            prefix = ",".join(head) + "\n"
        if file.name == "phase-inductance-h.csv":
            with file.open(newline="") as stream:
                matrix = [[float(x) for x in r] for r in csv.reader(stream)]
            if len(matrix) != 3 or any(len(r) != 3 for r in matrix):
                raise ValueError(rel)
            entry.setdefault("matrices", {})[rel] = matrix
        if (
            head
            and len(set(head)) == len(head)
            and all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_. /()-]*", h) for h in head)
        ):
            # External classic scripts work over file:// without a local server.
            with file.with_suffix(".csv.js").open("w", encoding="utf8") as stream:
                stream.write("document.currentScript.rows = ")
                text = prefix + file.read_text("utf-8-sig")
                if head in (["duration_ns"], ["elapsed_ns"]):
                    text = (
                        "sample_index,"
                        + text.splitlines()[0]
                        + "\n"
                        + "\n".join(f"{i},{r}" for i, r in enumerate(text.splitlines()[1:], 1))
                    )
                    head.insert(0, "sample_index")
                stream.write(json.dumps(text, ensure_ascii=False).replace("<", "\\u003c"))
                stream.write(";\n")
            entry["series"].append([rel, head])
    if file.suffix.lower() in {
        ".csv",
        ".json",
        ".pdf",
        ".npz",
        ".svg",
        ".png",
        ".txt",
        ".npy",
        ".html",
    }:
        entry["files"].append(rel)
    if file.name in {"validation.json", "ui-validation.json", "report.json"}:
        data = json.loads(file.read_text("utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("passed"), bool):
            entry["checks"].append([rel, data["passed"]])
        for field in ("cross_compile_passed", "p5_gate_passed", "processor_validation_passed"):
            if field in data:
                entry["checks"].append([rel, data[field], field])
        if entry["key"] in ("p5-cross-compile-only", "qemu-arm-processor-evidence"):
            entry.setdefault("summary", {})[rel] = {
                k: data[k]
                for k in (
                    "target",
                    "compiler",
                    "pil_status",
                    "machine",
                    "cpu",
                    "vector_count",
                    "invalid_count",
                    "hardware_measured",
                )
                if k in data
            }
    if entry["key"] == "p7-dq-report" and file.name == "frame.json":
        data = json.loads(file.read_text("utf8"))
        entry["summary"] = {
            rel: {
                k: data[k]
                for k in (
                    "pole_pairs",
                    "offset_rad",
                    "absolute_offset_rad",
                    "amplitude_wb",
                    "reverse_amplitude_wb",
                )
            }
        }


def experiment(key, title, groups, source, template=False):
    return dict(
        key=key,
        title=title,
        groups=groups,
        source=source,
        template=template,
        files=[],
        series=[],
        checks=[],
        html="",
    )


def build(download=False):
    sources = json.loads((HERE / "sources.json").read_text("utf8"))
    catalog = []
    for key, name, title, groups in inputs():
        meta = sources[name]
        folder = OUT / key
        entry = experiment(key, title, groups, meta, key not in EXTRA)
        with ZipFile(restore(name, meta, download)) as z:
            for item in z.infolist():
                if item.is_dir():
                    continue
                rel = item.filename
                if (
                    PurePosixPath(rel).is_absolute()
                    or ".." in PurePosixPath(rel).parts
                    or ":" in rel
                    or "\\" in rel
                ):
                    raise ValueError(rel)
                file = folder / rel
                file.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, file.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                index_file(folder, entry, rel)
                if file.name in {"index.html", "report.html"} and not entry["html"]:
                    html = file.read_text("utf8")
                    if re.search(r"__(?:DATA|REPORT_DATA|CYCLIC_DATA|CAMPAIGN_DATA)__", html):
                        raise ValueError(f"Unresolved data in {file}")
                    entry["html"] = rel
        if entry["template"] and not entry["html"]:
            raise ValueError(f"Report missing: {name}")
        catalog.append(entry)
    for key, title, groups, original in [
        (
            "current-loop",
            "P3 · 电流环调参与失败重放",
            "13567",
            "evidence/toolkit/current-loop-design/2026-12-10",
        ),
        ("host-pulses", "T1 · 跨宿主脉冲复核", "34567", "evidence/reviews/2026-12-13/fmu"),
    ]:
        folder = OUT / key
        entry = experiment(key, title, groups, {"local": original})
        root = ROOT / original
        for src in sorted(root.rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(root).as_posix()
            file = folder / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, file)
            index_file(folder, entry, rel)
            if "ledger/" in rel and src.suffix == ".json":
                result = json.loads(src.read_text("utf8")).get("result", {})
                if "samples" in result:
                    trace = json.loads((root / "p3/report.json").read_text("utf8"))["iteration"][
                        "trace"
                    ]
                    matches = [
                        t["verification"]
                        for t in trace
                        if t["verification"]["experiment_sha256"] == result["experiment_sha256"]
                    ]
                    if len(matches) != 1 or matches[0]["metrics"] != result["metrics"]:
                        raise ValueError(f"Experiment verification mismatch: {rel}")
                    entry.setdefault("metrics", {})[rel[:-5] + ".csv"] = {
                        **result["metrics"],
                        "passed": matches[0]["passed"],
                    }
                    with file.with_suffix(".csv").open("w", newline="") as stream:
                        writer = csv.writer(stream)
                        writer.writerow(result["columns"])
                        writer.writerows(result["samples"])
                    index_file(folder, entry, rel[:-5] + ".csv")
        if key == "current-loop":
            if __package__:
                from .p3_native_view import render_pair
            else:
                from p3_native_view import render_pair

            for rel in render_pair(root, folder):
                index_file(folder, entry, rel)
            entry["html"] = "p3-native-pass-2000.html"
        catalog.append(entry)
    (HERE / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), "utf8")
    print(len(catalog), "experiments,", sum(len(e["series"]) for e in catalog), "CSV tables")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    build(parser.parse_args().download)
