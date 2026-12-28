"""Offline end-to-end checks for the six scientific workbench views.

Run --portable without the large experiment cache. A full run also exercises
external trace tables, native FE time histories and the results-to-lab workflow.
"""

import argparse
import csv
import io
import json
import math
import shutil
import struct
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from browser_config import launch
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HTML = ROOT / "reports/workbench.html"
CONTROL = json.loads((HERE / "data/control.json").read_text("utf8"))
SCIENCE = json.loads((HERE / "data/fields.json").read_text("utf8"))
MOTOR = json.loads((HERE / "data/motor.json").read_text("utf8"))
MODES = ["fft", "bode", "overlay", "magnetic", "thermal", "map"]
LAYOUT = """()=>{
  const bad=[];
  for(const svg of document.querySelectorAll('svg.lab-viz')){
    const {width,height}=svg.viewBox.baseVal;
    const boxes=[];
    for(const t of svg.querySelectorAll('text')){
      const b=t.getBBox();
      if(b.x<-.05||b.y<-.05||b.x+b.width>width+.05||b.y+b.height>height+.05)
        bad.push(['clipped',t.textContent]);
      for(const [s,a] of boxes)
        if(Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x)>0 &&
           Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y)>0)
          bad.push(['overlap',s,t.textContent]);
      boxes.push([t.textContent,b]);
    }
    if(svg.querySelector('[d*="NaN"],[d*="Infinity"],[points*="NaN"]'))bad.push("bad path");
  }
  if(document.body.scrollWidth>innerWidth)bad.push(['overflow',innerWidth,document.body.scrollWidth]);
  return bad
}"""


def close(actual, expected):
    assert math.isclose(float(actual), expected, rel_tol=1e-10, abs_tol=1e-12), (actual, expected)


def check_layout(page):
    issues = page.evaluate(LAYOUT)
    assert not issues, (page.url, issues[:4])


def ready(page, expected_error=""):
    page.wait_for_selector("#labOutput svg.lab-viz,.lab-error")
    problems = page.locator(".lab-error").all_text_contents()
    if expected_error:
        assert problems and expected_error in problems[0], (expected_error, problems)
    else:
        assert not problems, problems
        check_layout(page)


def navigate(page, mode):
    page.goto(page.url.split("#")[0] + "#analysis/" + mode)
    page.wait_for_selector(f'.lab-tabs a[href="#analysis/{mode.split("/")[0]}"][aria-current=page]')
    ready(page)


def select(page, field, value, error=""):
    page.select_option("#" + field, value)
    ready(page, error)


def slide(page, field, value):
    page.eval_on_selector(
        "#" + field, "(s,v)=>{s.value=v;s.dispatchEvent(new Event('input'))}", value
    )
    page.evaluate(
        "()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))"
    )


def export(page, figure, kind):
    with page.expect_download() as download:
        page.click(f"#{kind}-{figure}")
    file = download.value
    assert file.suggested_filename.endswith("." + kind)
    data = file.path().read_bytes()
    file.delete()
    return data


def check_exports(page, labels, figure="labPlot"):
    svg = ElementTree.fromstring(export(page, figure, "svg"))
    assert "interactive" not in str(ElementTree.tostring(svg))
    title = "".join(svg.itertext())
    assert all(v in title for v in labels), (labels, title[:500])
    assert json.loads(svg.find("{*}metadata").text)["title"]
    png = export(page, figure, "png")
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 15000
    assert struct.unpack(">II", png[16:24]) == (
        int(svg.get("width")) * 2,
        int(svg.get("height")) * 2,
    )
    rows = list(csv.reader(io.StringIO(export(page, figure, "csv").decode("utf-8-sig"))))
    assert all(len(r) == len(rows[0]) for r in rows)
    assert any(" / " in h for h in rows[0])
    return rows[1:]


def upload(name, data):
    return {"name": name, "mimeType": "text/csv", "buffer": data.encode("utf8")}


def time_views(page, full):
    navigate(page, "fft/tone")
    assert "0.8803084278" in page.inner_text("#toneCheck")
    cols = check_exports(page, ["频率 f / Hz", "单边幅值 / A", "2500 Hz", "0.05 A", "Hann"])
    assert len(cols) == 801 * 3
    close(cols[200][11], 2500)
    close(cols[200][12], 0.05)
    measured = float(cols[801 + 200][12]) / float(cols[200][12])
    page.click("#toneCheck a")
    page.wait_for_selector("#transfer")
    ready(page)
    sweep = check_exports(page, ["T = YR", "对数刻度", "幅值 / dB", "相位 φ / °", "7000 r/min"])
    assert len(sweep) == 16
    close(sweep[4][3], 2500)
    close(sweep[4][4], measured)
    close(sweep[4][5], 20 * math.log10(measured))
    close(sweep[4][6], -98.70540986612431)
    navigate(page, "overlay")
    select(page, "scenario", "step")
    rows = check_exports(page, ["时间 t / ms", "q 轴电流", "/ A", "解耦 PI", "Hu 双指令"])
    assert len(rows) == 3 * len(CONTROL["steps"][0]["samples"][0])
    page.check("#showDelta")
    ready(page)
    assert "B − A" in page.text_content("#labPlot")
    n = len(rows) // 3
    for i in range(n):
        close(rows[n + i][7], float(rows[n + i][5]) - float(rows[i][5]))
    page.uncheck("#showDelta")
    ready(page)
    expected = next(c for c in CONTROL["steps"] if c["file"] == "step-1166.667hz-1.0-pi.csv")
    for i, (t, iq) in enumerate(zip(expected["samples"][0], expected["samples"][2], strict=True)):
        close(rows[i][3], t)
        close(rows[i][4], t * 1000)
        close(rows[i][5], iq)
    names = page.eval_on_selector_all("#scenario option", "xs=>xs.map(f=>f.value)")
    for mode in ("overlay", "fft"):
        navigate(page, mode)
        for name in (
            names if full else ("step", "cross", "speed", "tone", "witness", "locked", "loaded")
        ):
            error = "时间步长" if name == "witness" and mode == "fft" else ""
            select(page, "scenario", name, error)
            if mode == "overlay":
                info = page.locator(".oeal-info")
                note = page.locator("#oeal-note")
                assert not note.is_visible()
                info.click()
                assert note.is_visible()
                assert note.locator("strong").inner_text() == page.locator(
                    "#scenario option:checked"
                ).inner_text()
                assert note.locator("dd").count() == 3
                page.keyboard.press("Escape")
                assert not note.is_visible()
            if name == "witness" and mode == "overlay":
                assert page.locator("#labPlot .field-witness").count() == 2
                rows = list(
                    csv.reader(io.StringIO(export(page, "labPlot", "csv").decode("utf-8-sig")))
                )
                captured = [r for r in rows[1:] if r[-1] == "1"]
                for r, m in zip(captured, MOTOR["fields"], strict=True):
                    close(r[3], m["witness"]["t_s"])
                    close(r[5], m["witness"]["request"]["iq_a"])
    select(page, "scenario", "tone")
    select(page, "windowName", "blackman")
    select(page, "ampScale", "db")
    assert "dB re 1 A" in page.text_content("#labPlot")
    for field, value in [("fStart", "2400"), ("fEnd", "2600")]:
        page.fill("#" + field, value)
        page.press("#" + field, "Tab")
        ready(page)
    assert len(export(page, "labPlot", "csv").splitlines()) == 3 * 17 + 1
    page.click("#resetRange")
    select(page, "ampScale", "linear")
    select(page, "windowName", "rect")
    data = "time_s,iq_a,torque_nm\n" + "".join(
        f"{i / 1024},{2 * math.sin(math.tau * 64 * i / 1024)},1\n" for i in range(1024)
    )
    page.set_input_files("#addCSV", upload("trial.csv", data))
    page.wait_for_function("()=>document.querySelector('#scenario').value==='custom'")
    ready(page)
    rows = list(csv.reader(io.StringIO(export(page, "labPlot", "csv").decode("utf-8-sig"))))
    close(rows[65][11], 64)
    close(rows[65][12], 2)
    page.click("#plus")
    select(page, "metric1", "torque_nm", "单位不一致")
    page.click("#del1")
    ready(page)
    page.set_input_files(
        "#addCSV", upload("invalid.csv", data.replace("0.0009765625,", "0.00101,"))
    )
    page.wait_for_selector(".lab-error")
    ready(page, "时间步长")
    page.click("#fitRange1")
    ready(page)
    assert float(page.input_value("#tStart")) > 0.001
    select(page, "scenario", "step")
    print(
        "Time, FFT, raw reference injection, exports, custom CSV and invalid input passed.",
        flush=True,
    )


def sampled_rise_views(page):
    """Verify archived and recomputed sample metrics without inventing crossings."""
    page.goto(page.url.split("#")[0] + "#compare")
    page.wait_for_selector("#cmp-plot .op-canvas")
    if page.locator('[data-kind=step]').get_attribute("aria-pressed") != "true":
        page.click("[data-kind=step]")
    initial = page.input_value("#cmp-case")
    # The same production summarizer serves archive and interactive computation.
    results = page.evaluate("""() => {
      const summarize = OEALCompareData.summarize;
      const t = [0, .00005, .00013, .0002];
      return [
        summarize(t, [0,0,.95,1], [0,1,1,1]),
        summarize(t, [1,1,.05,0], [1,0,0,0]),
        summarize(t, [0,1,1,1], [0,1,1,1]),
        summarize(t, [0,.08,.2,.5], [0,1,1,1]),
        summarize(t, [0,0,.5,1], [0,1,1,1]),
        summarize(t, [0,0,.5,0], [0,1,1,0]),
      ]
    }""")
    for r in results[:2]:
        close(r["riseMs"], 0)
        e = r["riseEvidence"]
        assert e["status"] == "same_interval" and e["edgeIndex"] == 1
        for crossing in ("first10", "first90"):
            assert e[crossing]["index"] == 2 and e[crossing]["previous"]["index"] == 1
            close(e[crossing]["intervalMs"], 0.08)  # not the nominal 50 us
    assert results[2]["riseEvidence"]["status"] == "unbracketed"
    assert results[2]["riseEvidence"]["first10"]["previous"] is None
    assert results[3]["riseEvidence"]["status"] == "not_reached"
    assert results[3]["riseMs"] is None
    assert results[4]["riseEvidence"]["status"] == "distinct_samples"
    close(results[4]["riseMs"], 0.07)
    assert results[5]["riseEvidence"] is None
    page.select_option("#cmp-case", "step-125-0.7")
    page.select_option("#cmp-field", "iq_a")
    page.wait_for_function(
        """()=>document.querySelector('#cmp-sources')?.textContent.includes('原始仿真归档')"""
    )
    archived = page.evaluate("""async () => {
      const r = await OEALCompareData.load('step-125-0.7', ['pi'], 'iq_a');
      const a = r.traces[0];
      return {archived:a.metrics, independent:OEALCompareData.summarize(a.t,a.y,r.reference.y)};
    }""")
    assert archived["archived"] == archived["independent"]
    if page.locator('[data-algo=pi]').get_attribute("aria-pressed") != "true":
        page.click("[data-algo=pi]")
    if page.locator("#cmp-edit").get_attribute("aria-expanded") != "true":
        page.click("#cmp-edit")
    page.select_option("#cmp-form [name=kind]", "step")
    for name, value in (("start", "5"), ("amplitude", "0.25"), ("kp", "20"), ("ki", "10000")):
        page.fill(f"#cmp-form [name={name}]", value)
    page.click("#cmp-form button[type=submit]")
    page.wait_for_function(
        "()=>document.querySelector('#cmp-plot .op-table')?"
        ".textContent.includes('未分辨（50 μs）')"
    )
    assert "不是连续轨迹的上升时间" in page.text_content("#cmp-plot .op-info")
    assert "索引 5" in page.text_content("#cmp-plot .op-info")
    assert "索引 6" in page.text_content("#cmp-plot .op-info")
    page.click("#cmp-reset")
    page.wait_for_function(
        """()=>document.querySelector('#cmp-sources')?.textContent.includes('原始仿真归档')"""
    )
    page.click("#cmp-edit")
    page.select_option("#cmp-case", initial)
    page.wait_for_selector("#cmp-plot .op-canvas")
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    print("Signed, nonuniform, unbracketed and same-sample rise evidence passed.", flush=True)


def imported_bode_criteria(page):
    """Delay-only T and L=T/(1-T) have different crossing semantics."""
    page.select_option("#family", "local")
    page.select_option("#frfUnits", "1")
    freqs = [100, 1000, 20000 / 6, 5000, 7500]
    closed = "frequency_hz,gain_db,phase_deg\n"
    opened = closed
    for f in freqs:
        a = math.tau * f / 20000
        t = complex(math.cos(a), -math.sin(a))
        loop = t / (1 - t)
        closed += f"{f},0,{-math.degrees(a)}\n"
        magnitude_db = 20 * math.log10(abs(loop))
        phase_deg = math.degrees(math.atan2(loop.imag, loop.real))
        opened += f"{f},{magnitude_db},{phase_deg}\n"
    page.set_input_files("#frfFiles", [upload("closed.csv", closed), upload("open.csv", opened)])
    page.wait_for_function(
        "()=>document.querySelector('#labPlot')?.textContent.includes('closed.csv')"
    )
    ready(page)
    assert "不自动报告交越频率、闭环带宽或相位裕量" in page.text_content("#labOutput")
    assert page.locator("#labOutput article table").count() == 0
    rows = list(csv.reader(io.StringIO(export(page, "labPlot", "csv").decode("utf-8-sig"))))[1:]
    assert len(rows) == 2 * len(freqs)
    for row in rows[: len(freqs)]:
        close(row[5], 0)
    close(rows[3][6], -90)  # closed T has no -3.0103 dB event at this phase
    close(rows[7][5], 0)
    close(rows[7][6], -120)  # open L: 0 dB crossover, 60 deg margin
    close(rows[8][5], -10 * math.log10(2))
    close(rows[8][6], -135)  # not a 45 deg phase margin: wrong crossing
    select(page, "family", "paper")
    print("Delay-only FRF import preserves values without inferred metrics.", flush=True)


def bode_views(page):
    navigate(page, "bode")
    select(page, "family", "paper")
    assert page.locator("#labPlot path").count() > 0
    assert "交越" in page.text_content("#labPlot")
    assert "0 dB 开环交越频率 / Hz" in page.text_content("#labOutput article")
    assert "开环相位裕量 / °" in page.text_content("#labOutput article")
    select(page, "family", "nominal")
    assert "带宽" in page.text_content("#labPlot")
    assert "闭环 −3.0103 dB 带宽 / Hz" in page.text_content("#labOutput article")
    assert "开环相位裕量 / °" not in page.text_content("#labOutput article")
    select(page, "family", "sfra")
    assert "不自动报告交越频率、闭环带宽或相位裕量" in page.text_content("#labOutput")
    page.click("#addCase")
    page.click("#addCase")
    select(page, "case3", "reverse_plus30pct_l/1.0")
    assert page.locator("#addCase").is_disabled()
    for k in ["tracking", "plant", "disturbance", "return", "sensitivity"]:
        select(page, "transfer", k)
        for axis in ["dd", "qd", "dq", "qq"]:
            select(page, "axis", axis)
    select(page, "amp", "0.1")
    page.uncheck("#unwrap")
    ready(page)
    assert "相位主值" in page.text_content("#labPlot")
    select(page, "transfer", "plant")
    assert "dB re 1 A/V" in page.text_content("#labPlot")
    page.select_option("#family", "local")
    frf = "frequency_hz,gain_db,phase_deg\n10,1,-170\n20,-3,173\n100,-20,111\n"
    page.set_input_files("#frfFiles", [upload("A.csv", frf), upload("B.csv", frf)])
    ready(page)
    page.check("#unwrap")
    select(page, "frfUnits", "V/A")
    rows = list(csv.reader(io.StringIO(export(page, "labPlot", "csv").decode("utf-8-sig"))))
    assert len(rows) == 7 and "dB re 1 V/A" in rows[0][5]
    close(rows[2][6], -187)
    page.set_input_files("#frfFiles", upload("bad.csv", frf.replace("10,1", "0,1")))
    ready(page, "频率必须为正")
    select(page, "family", "paper")
    imported_bode_criteria(page)
    print(
        "Bode references, 20 SFRA matrix channels, operating points and local import passed.",
        flush=True,
    )


def field_views(page, full):
    navigate(page, "magnetic")
    pair = check_exports(
        page, ["统一色标", "SPMSM_001", "锁轴", "带载反转", "|B| / T"], "fieldPair"
    )
    assert len(pair) == 2 * 37930 and pair[0][0] == "A" and pair[-1][0] == "B"
    for i, m in enumerate(MOTOR["fields"]):
        rows = check_exports(
            page, ["SPMSM_001", "xFEMM", "|B| / T", "x / mm", "y / mm"], f"field{i}"
        )
        assert len(rows) == 37930
        close(max(float(r[6]) for r in rows), m["peak_t"])
        close(rows[0][2], m["witness"]["t_s"])
    for metric in ("bx", "by", "az"):
        select(page, "physical", metric)
    assert "mWb/m" in page.text_content("#field0")
    select(page, "view", "diff", "时刻")
    navigate(page, "magnetic/p7-magnetic")
    assert page.locator("svg.lab-viz").count() == 2
    page.wait_for_function("()=>document.getElementById('physical')?.value==='by'")
    page.locator("#field0").hover()
    page.wait_for_function("()=>document.getElementById('reading0').textContent.includes('单元')")

    def coords(i):
        return page.inner_text("#reading" + str(i)).split("x = ")[-1].splitlines()[0]

    assert coords(0) == coords(1) and "mm" in coords(0)
    rows = check_exports(page, ["x / mm", "y / mm", "Bᵧ / µT", "箭头", "单元常值"], "field0")
    assert len(rows) == 4096
    close(rows[0][6], -12.255956300710883)
    close(max(float(r[6]) for r in rows), 61.194214041424146)
    for metric in ("normB", "bx", "by", "normH", "hx", "hy", "az", "jz"):
        select(page, "physical", metric)
    select(page, "physical", "by")
    page.check("#mesh")
    ready(page)
    select(page, "view", "diff")
    select(page, "fieldCase1", "0", "网格")
    select(page, "view", "pair")
    page.click("#swap")
    ready(page)
    navigate(page, "thermal")
    select(page, "view", "diff")
    rows = check_exports(page, ["温升", "µK", "0.05 s", "FE", "ROM 33", "节点线性插值"], "field0")
    assert len(rows) == 14566
    for row in rows:
        close(row[6], float(row[7]) - float(row[8]))
    close(max(abs(float(r[6])) for r in rows), 0.19455477007945068)
    close(math.sqrt(sum(float(r[6]) ** 2 for r in rows) / len(rows)), 0.020853977156304104)
    select(page, "physical", "statorT")
    assert "温差" in page.text_content("#field0") and " / K" in page.text_content("#field0")
    select(page, "view", "single")
    assert "°C" in page.text_content("#field0")
    temperatures = list(csv.reader(io.StringIO(export(page, "field0", "csv").decode("utf-8-sig"))))
    close(max(float(r[6]) for r in temperatures[1:]), 25 + 1.6383797008150482e-05)
    select(page, "family0", "p7-contact")
    select(page, "physical", "error")
    assert "T_FE − T_ref / K" in page.text_content("#field0")
    if full:
        select(page, "family0", "p7-transient")
        slide(page, "frame", 2)
        ready(page)
        assert page.inner_text("#frameLabel").startswith("3 /")
        select(page, "family0", "定子 · FE 与 ROM")
        select(page, "fieldCase0", "38")
        select(page, "view", "pair")
        select(page, "fieldCase1", "50")
        select(page, "view", "diff", "时刻")
        select(page, "view", "single")
        slide(page, "frame", 0)
        ready(page)
        assert "0 s" in page.text_content("#field0")
    print(
        "Magnetic and thermal values, linked probes, FE/ROM difference, units and guards passed.",
        flush=True,
    )


def map_views(page):
    navigate(page, "map")
    first = SCIENCE["maps"][0]
    rows = check_exports(page, ["i_d / A", "i_q / A", "ψ_q / Wb", "色标", "Baldor"], "field0")
    assert len(rows) == 567
    for row, v in zip(rows, first["samples"], strict=True):
        close(row[2], v[0])
        close(row[3], v[1])
        close(row[4], v[3])
    assert page.locator("#mapBody0 polygon").count() == 520
    page.uncheck("#surface")
    page.wait_for_function("()=>!document.querySelector('#mapBody0 polygon')")
    page.check("#surface")
    page.wait_for_function("()=>!!document.querySelector('#mapBody0 polygon')")
    for axis, n in (("d", 27), ("q", 21)):
        select(page, "sliceAxis", axis)
        page.click("#sliceProbe")
        assert page.locator("#sliceTable tbody tr").count() == n
        rows = check_exports(page, ["磁图截面", "轴电流", "/ Wb", "/ A"])
        assert len(rows) == n
        samples = {(a, b): q for a, b, d, q in first["samples"]}
        for r in rows:
            close(r[3], samples[float(r[1]), float(r[2])])
    select(page, "mapMode", "motor")
    for metric in ("q", "d", "flux", "zero", "torque", "radial", "tangent"):
        select(page, "mapQuantity", metric)
    select(page, "mapQuantity", "torque")
    select(page, "mapAngle0", "52")
    select(page, "mapMode", "motorPair")
    select(page, "mapAngle1", "90")
    assert page.locator("#mapBody1 polygon").count() == 4
    pair = check_exports(page, ["统一色标", "N·m", "52°", "90°", "SPMSM_001"], "fieldPair")
    assert len(pair) == 18 and pair[8][0] == "A" and pair[9][0] == "B"
    select(page, "mapMode", "motorDiff")
    rows = check_exports(page, ["N·m", "52°", "90°", "SPMSM_001"], "field0")
    assert len(rows) == 9
    table = {(a, d, q): t for a, d, q, ld, lq, f0, t, br, bt in MOTOR["map"]["samples"]}
    for row in rows:
        d, q = map(float, row[2:4])
        close(row[4], table[52, d, q] - table[90, d, q])
    select(page, "sliceAxis", "angle")
    select(page, "sliceD", "0.6")
    select(page, "sliceQ", "-1.5")
    rows = check_exports(page, ["机械角 θ_m / °", "转矩", "N·m", "i_d", "i_q"])
    assert len(rows) == 91
    for k, row in enumerate(rows):
        close(row[3], table[k, 0.6, -1.5])
    for source in ("baldor", "grid0", "grid1", "pair", "diff"):
        select(page, "mapMode", source)
        for metric in ["q", "d", "flux"] + ([] if source == "baldor" else ["dq", "torque"]):
            select(page, "mapQuantity", metric)
        if source in ("baldor", "pair", "diff"):
            for el in (16, 38, 65):
                slide(page, "elevation", el)
                for az in (0, 10, 45, 70, 90, 145, 180, 253, 270, 315, 359):
                    slide(page, "azimuth", az)
                    assert page.inner_text("#azText") == f"{az}°"
                    check_layout(page)
                    body = page.text_content("#mapBody0")
                    assert "i_q / A" in body and "i_d / A" in body, (source, az, el)
            page.click("#resetView")
        if source == "pair":
            page.press("#field1", "ArrowLeft")
            readings = [page.inner_text(f"#reading{i}").split("·")[0] for i in range(2)]
            assert readings[0] == readings[1]
            assert page.locator("#sliceTable tbody tr").count() == 5
    rows = check_exports(page, ["N·m", "grid0", "grid1", "固定角度 0°"], "field0")
    assert len(rows) == 25
    for row in rows:
        close(row[4], float(row[6]) - float(row[7]))
    print("3D grids, linked probes, two slice directions, camera and exports passed.", flush=True)


def from_results(page):
    page.goto(HTML.as_uri() + "#results/current-loop")
    page.wait_for_selector("#pinTime")
    page.click("#pinTime")
    page.select_option("#dataset", index=1)
    page.wait_for_selector("#pinTime")
    page.click("#pinTime")
    page.click("#openTime")
    page.wait_for_selector("#scenario")
    ready(page)
    assert page.locator(".lane").count() == 2
    assert page.input_value("#file0") != page.input_value("#file1")
    page.click('#labOptions a[href="#analysis/fft"]')
    page.wait_for_selector("#windowName")
    ready(page)
    assert page.locator(".lane").count() == 2
    page.click("#clearPins")
    assert page.locator("#shelf").is_disabled()
    select(page, "scenario", "tone")
    print("Results, comparison tray and transition to the same FFT selection passed.", flush=True)


# Drive selectors as the UI does. Each dataset gets its default signal.
SWEEP_TRACES = """async ()=>{
   const want=Object.keys(D.traces.clocks)
   const invalid=[], visited=new Set()
   let validCharts=0
   const groupIds=Array.from($("group0").options,o=>o.value).filter(k=>D.catalog.some(e=>e.key===k))
   async function draw(id,value){
     const el=$(id);el.value=value;el.onchange({target:el})
     const start=performance.now()
     while(!document.querySelector("#labPlot,.lab-error")){
       if(performance.now()-start>15000)throw Error("timeout "+value)
       await new Promise(done=>setTimeout(done,5))
     }
     return document.querySelector(".lab-error")?.textContent||""
   }
   const fft=!!$("windowName")
   for(const g of groupIds){
     await draw("group0",g)
     const files=Array.from($("file0").options,o=>o.value)
     for(const path of files){
       const err=await draw("file0",path)
       const key=g+"/"+path
       const c=D.traces.clocks[key]
       visited.add(key)
       const problem=fft&&c&&(c.kind!=="uniform"||c.n<8)
       const clockError=/时间步长|时间戳重复|FFT 需要/.test(err)
       if(!c||err&&!problem||!err&&problem||err&&problem&&!clockError){
          invalid.push([key,$("metric0").value,err.slice(0,150)])
       }else if(!err){
          const svg=$('labPlot')
          const box=svg.viewBox.baseVal
          const bad=Array.from(svg.querySelectorAll('text'),t=>t.getBBox()).some(
              b=>b.x<-.01||b.y<-.01||b.x+b.width>box.width+.01||b.y+b.height>box.height+.01
          )
          if(bad||svg.querySelector('[d*="NaN"],[d*="Infinity"]'))invalid.push([key,"layout"])
          else validCharts++
       }
     }
   }
   return {invalid,groups:groupIds.length,count:visited.size,validCharts,
           missing:want.filter(k=>!visited.has(k))}
}"""


def sweep_traces(page):
    navigate(page, "overlay/current-loop")
    for mode in ("overlay", "fft"):
        navigate(page, mode)
        counts = page.evaluate(SWEEP_TRACES)
        assert not counts["invalid"], counts["invalid"][:3]
        assert not counts["missing"], counts["missing"]
        assert counts["count"] == 431 and counts["groups"] == 34
        assert counts["validCharts"] == (431 if mode == "overlay" else 379), counts
        print(mode, counts["validCharts"], "charts verified with clock checks.", flush=True)


def sweep_fields(page):
    # Each field is rendered in single-record mode. Others cover pair and delta rendering.
    count = 0
    for mode in ("magnetic", "thermal"):
        navigate(page, mode)
        select(page, "view", "single")
        groups = page.eval_on_selector_all("#family0 option", "xs=>xs.map(x=>x.value)")
        for group in groups:
            select(page, "family0", group)
            opts = page.eval_on_selector_all("#fieldCase0 option", "xs=>xs.map(x=>x.value)")
            for v in opts:
                select(page, "fieldCase0", v)
                count += 1
    assert count == len(SCIENCE["fields"]) + len(MOTOR["fields"])
    print(f"Rendered all {count} field records at their final stored state.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portable", action="store_true", help="Only use an isolated HTML copy")
    args = parser.parse_args()
    errors = []
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.set_default_timeout(15000)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("requestfailed", lambda r: errors.append(str(r.url)))
        page.on(
            "request",
            lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None,
        )
        html = Path(tmp) / "reports" / "workbench.html"
        html.parent.mkdir()
        shutil.copyfile(HTML, html)
        page.goto(html.as_uri())
        page.wait_for_selector("#cmp-plot .op-canvas")
        assert page.locator("#cmp-root [data-algo][aria-pressed=true]").count() == 2
        assert page.evaluate("OEALCompareData.cases.length") == 38
        # Compare the browser integrator with archived RK4 for both axes and all cases.
        error = page.evaluate("""async () => {
          let worst = 0
          for (const c of OEALCompareData.cases.filter(c => c.kind==='step')) {
            for (const id of ['iq_a','id_a']) {
              const result = await OEALCompareData.load(c.id, c.algorithms, id)
              for (const r of result.traces) {
                const sim = OEALStep.solve(c, OEALStep.defaults(c), r.id)
                if (sim.t.length !== r.t.length) throw Error('sample count')
                r.y.forEach((v,i) => {
                  if(sim.t[i] !== r.t[i]) throw Error('time mismatch')
                  worst=Math.max(worst,Math.abs(v-sim[id][i]))
                })
              }
            }
          }
          return worst
        }""")
        assert error < 2e-6, error
        sampled_rise_views(page)
        page.click("#cmp-edit")
        page.select_option("#cmp-form [name=kind]", "pulse")
        page.click("#cmp-form button[type=submit]")
        page.wait_for_selector("#cmp-plot .op-canvas")
        page.click("#cmp-reset")
        page.goto(html.as_uri() + "#model")
        page.click("[data-port=u1q]:enabled")
        assert page.locator(".ocm-bank").count() == 2
        page.locator(".ocm-scope input").press("ArrowRight")
        assert "#6" in page.locator(".ocm-scope").inner_text()
        page.select_option("#cmp-model", "hu_dual")
        page.click("[data-port=xq]:enabled")
        page.click("[data-kind=locked]")
        page.wait_for_selector("[data-port=u1q]:enabled")
        page.select_option(".ocm-scope select[aria-label='端口时钟']", "main")
        page.locator(".ocm-box").last.click()
        page.wait_for_selector("[data-port=torque_nm]:enabled")
        page.goto(html.as_uri() + "#overview")
        page.click("#guideOpen")
        page.wait_for_selector("#guideDialog[open]")
        with page.expect_download() as guide:
            page.click("#guideSave")
        assert guide.value.path().read_text("utf8") == (HERE / "README.md").read_text("utf8")
        page.press("#guideSave", "Escape")
        page.wait_for_selector("#guideDialog", state="hidden")
        for i in range(8):
            page.locator(".flow button").nth(i).click()
            assert page.locator('#detail a[href^="#analysis/"]').count() >= 1
        for mode in MODES:
            navigate(page, mode)
        assert not errors, errors
        if not args.portable:
            page.goto(HTML.as_uri())
            from_results(page)
        time_views(page, True)
        bode_views(page)
        field_views(page, not args.portable)
        map_views(page)
        if not args.portable:
            sweep_fields(page)
            sweep_traces(page)
        page.set_viewport_size({"width": 390, "height": 844})
        for mode in MODES:
            navigate(page, mode)
        navigate(page, "bode")
        imported_bode_criteria(page)
        sampled_rise_views(page)
        browser.close()
    assert not errors, errors
    print("All six views passed on desktop and 390 px width, offline.")


if __name__ == "__main__":
    main()
