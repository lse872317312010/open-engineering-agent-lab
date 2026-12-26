"""Offline FMI mechanism/state report, exportable figures, and real browser checks."""

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import shutil
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from playwright.sync_api import sync_playwright

from fmi_model_view import project_fmi_model_view
from validate_fmi_servo_view_ui import validate_fmi_servo_view_ui

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/fmi-servo"
OUT = ROOT / "outputs/fmi-servo-report"


def build_report():
    OUT.mkdir(parents=True, exist_ok=True)
    plots = OUT / "plots"
    plots.mkdir(exist_ok=True)
    data = json.loads((SOURCE / "validation.json").read_text())
    names = [case["id"] for case in data["cases"]]
    rows = {name: np.genfromtxt(SOURCE / (name+".csv"), delimiter=",", names=True)
            for name in names}
    figures = []
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for name, row in rows.items():
        axes[0].plot(row["time_s"], row["load_angle_rad"], label=name)
        axes[1].plot(row["time_s"], row["load_speed_rad_s"])
    legacy = np.asarray(data["legacy_feedback"]["samples"])
    axes[0].plot(legacy[:, 0], legacy[:, 1], color="black", linestyle="--",
                 label="original A load-velocity")
    axes[0].set(ylabel="Load angle (rad)", title="Joint FMU: mechanical response")
    axes[0].legend(fontsize=8)
    axes[1].set(xlabel="Time (s)", ylabel="Load speed (rad/s)")
    figures.append(("01-mechanics", fig))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for name, row in rows.items():
        axes[0].plot(row["time_s"], row["iq_a"], label=name)
    axes[0].set(xlabel="Time (s)", ylabel="q current (A)", title="Electrical response")
    axes[0].legend(fontsize=8)
    positions = np.arange(len(names))
    axes[1].bar(positions, [c["metrics"]["position_tail_error_rad"] for c in data["cases"]])
    axes[1].axhline(.003, color="red", linestyle="--", label="fixed .003 rad goal")
    axes[1].set(yscale="log", title="Position tracking: retain expected failure",
                ylabel="Tail position error (rad)")
    axes[1].set_xticks(positions, names, rotation=20)
    axes[1].legend(fontsize=8)
    figures.append(("02-electrical-reference", fig))
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for name, row in rows.items():
        axes[0].plot(row["time_s"], row["balance_j"], label=name)
        axes[1].plot(row["time_s"], row["board_c"]-25)
    axes[0].axhline(2e-6, color="red", linestyle="--")
    axes[0].axhline(-2e-6, color="red", linestyle="--")
    axes[0].set(ylabel="Energy balance (J)", title="All-domain energy ledger")
    axes[0].legend(fontsize=8)
    axes[1].set(xlabel="Time (s)", ylabel="Board rise (K)")
    figures.append(("03-energy-thermal", fig))
    fig, ax = plt.subplots(figsize=(10, 4))
    keys = ["stator_resistance_ohm", "d_inductance_h", "q_inductance_h",
            "flux_linkage_wb", "inertia_kg_m2", "viscous_friction_nms"]
    case = next(c for c in data["cases"] if c["id"] == "mismatch")
    deviations = [100*(case["physical_parameters"][k]/case["nominal_parameters"][k]-1)
                  for k in keys]
    ax.bar(np.arange(len(keys)), deviations)
    ax.set_xticks(np.arange(len(keys)), ["R25", "Ld", "Lq", "flux", "Jm", "Bm"])
    ax.set(ylabel="Actual / frozen nominal deviation (%)",
           title="Mismatch case: physical parameters change, controller estimates stay fixed")
    figures.append(("04-physical-parameters", fig))
    with PdfPages(OUT / "report.pdf") as pdf:
        for name, fig in figures:
            fig.tight_layout()
            fig.savefig(plots / (name+".png"), dpi=170)
            fig.savefig(plots / (name+".svg"))
            pdf.savefig(fig)
            plt.close(fig)
    for name in names:
        shutil.copyfile(SOURCE / (name+".csv"), OUT / (name+".csv"))
    shutil.copyfile(SOURCE / "oeal-servo.fmu", OUT / "oeal-servo.fmu")
    shutil.copyfile(SOURCE / "validation.json", OUT / "report-data.json")
    shutil.copyfile(ROOT / "docs/fmi-servo-contract.md", OUT / "contract.md")
    render_report(OUT, SOURCE)
    validate_report(OUT, SOURCE)


def _bind_legacy_feedback(data, view, evidence_root):
    """Bind the archived failed A comparison, without re-running or re-gating it."""
    path = evidence_root / "legacy-load-velocity.json.gz"
    raw = path.read_bytes()
    if len(raw) > 12_000_000:
        raise ValueError("oversized legacy feedback artifact")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        expanded = stream.read(48_000_001)
    if len(expanded) > 48_000_000:
        raise ValueError("oversized inflated legacy feedback artifact")
    legacy = json.loads(expanded)
    displayed = data["legacy_feedback"]
    boundary = view["boundary"]
    assets = {"archive_sha256": boundary["fmu_sha256"], "binary_sha256": boundary["binary_sha256"],
              "xml_sha256": boundary["xml_sha256"]}
    nominal_input = json.loads((evidence_root / "nominal" / "input.json").read_text())
    if (legacy["passed"] is not False or displayed["passed"] is not False
            or legacy["metrics"] != displayed["metrics"] or legacy["input"] != nominal_input
            or legacy["parameters"] != view["cases"]["nominal"]["physical_parameters"]
            or legacy["context"]["fmi_asset_hashes"] != assets
            or [[row[0], row[5]] for row in legacy["rows"][::10]] != displayed["samples"]):
        raise ValueError("legacy A raw/control summary mismatch")
    view["controller"]["historical_raw_sha256"] = hashlib.sha256(raw).hexdigest()
    view["controller"]["historical_raw_file"] = path.name


def render_report(report: Path, evidence_root: Path):
    """Re-render the existing verified inputs, without regenerating any physics."""
    data = json.loads((report / "report-data.json").read_text())
    view = project_fmi_model_view(report, evidence_root=evidence_root)
    _bind_legacy_feedback(data, view, evidence_root)
    revision = os.environ.get("GITHUB_SHA", "")
    view["provenance"]["viewer_revision"] = (
        revision if re.fullmatch(r"[0-9a-f]{40}", revision) else None
    )
    for case in data["cases"]:
        name = case["id"]
        dest = report / "evidence" / name
        dest.mkdir(parents=True, exist_ok=True)
        source = evidence_root / name / "input.json"
        if source.resolve() != (dest / "input.json").resolve():
            shutil.copyfile(source, dest / "input.json")
    (report / "model-view.json").write_text(
        json.dumps(view, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    )
    template = (ROOT / "reports/fmi-servo.html").read_text()
    payload = json.dumps(dict(data, model_view=view), ensure_ascii=False, allow_nan=False)
    assert template.count("__DATA__") == 1
    (report / "index.html").write_text(template.replace("__DATA__", payload.replace("</", "<\\/")))
    (report / "README.txt").write_text(
        "解压后打开 index.html。离线运行，无服务端。FMU 为 Linux x86_64 FMI 2.0。\n"
        "四个 PNG/SVG/PDF 图、六组完整控制 CSV、原始 report-data.json 与固定契约随包提供。\n"
        "新增 FMI 接口视图与实际输入快照；model-view.json 绑定原始结果收据与哈希，"
        "完整细步结果仍位于原运行的 raw evidence。\n"
        "本版为外部位置/电流主机与可配置九状态 FMI 植物，不含 MuJoCo、开关 PWM 或 OpenModelica。\n"
    )


def validate_report(report: Path, evidence_root: Path):
    data = json.loads((report / "report-data.json").read_text())
    names = [case["id"] for case in data["cases"]]
    errors, network = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport=dict(width=1440, height=1000), accept_downloads=True)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: network.append(req.url)
                if req.url.startswith(("http://", "https://")) else None)
        page.goto((report / "index.html").as_uri())
        assert page.locator("#case option").count() == 6
        assert page.locator("#results tbody tr").count() == 6
        for name in names:
            page.select_option("#case", name)
            page.locator("#time").focus()
            page.keyboard.press("Home")
            assert page.locator("#now").inner_text().startswith("0.00000 s")
            page.keyboard.press("End")
            assert page.locator("#now").inner_text().startswith("0.25000 s")
            assert page.locator("#states .card").count() == 4
            assert page.locator("#trace polyline").count() == 2
            assert page.locator("#parameters tbody tr").count() == 7
            with page.expect_download() as download:
                page.locator("#csv").click()
            lines = Path(download.value.path()).read_text().splitlines()
            assert len(lines) == 5002
            assert abs(float(lines[-1].split(",")[0])-.25) < 1e-12
        page.select_option("#case", "unreachable")
        assert "未达标" in page.locator("#case-result").inner_text()
        assert page.locator("#results tbody tr").last.locator("td").nth(1).inner_text() == "未达标"
        page.screenshot(path=str(report / "ui-desktop.png"), full_page=True)
        page.set_viewport_size(dict(width=390, height=844))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(report / "ui-mobile.png"), full_page=True)
        version = browser.version
        browser.close()
    assert not errors and not network, (errors, network)
    assert (report / "report.pdf").read_bytes().startswith(b"%PDF")
    result = dict(passed=True, browser=version, charts=4, page_errors=errors,
                  external_requests=network, matplotlib=matplotlib.__version__,
                  checks=["six cases with expected failure", "mechanism and state cards",
                          "keyboard endpoints",
                          "six full CSV exports", "390px layout", "PDF/PNG/SVG"])
    (report / "ui-validation.json").write_text(json.dumps(result, indent=2))
    print("fmi-servo-ui: " + json.dumps(result))
    model_view_checks = validate_fmi_servo_view_ui(report, evidence_root=evidence_root)
    (report / "model-view-ui-validation.json").write_text(
        json.dumps(model_view_checks, ensure_ascii=False, indent=2) + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay-report", type=Path)
    parser.add_argument("--evidence-root", type=Path)
    args = parser.parse_args()
    if args.replay_report is not None:
        if args.evidence_root is None:
            parser.error("--replay-report requires original --evidence-root")
        report, evidence_root = args.replay_report.resolve(), args.evidence_root.resolve()
        render_report(report, evidence_root)
        validate_report(report, evidence_root)
    elif args.evidence_root is not None:
        parser.error("--evidence-root requires --replay-report")
    else:
        build_report()


if __name__ == "__main__":
    main()
