"""Check linked playback in an isolated file:// page, including downloaded data."""

import argparse
import csv
import json
import math
import shutil
import struct
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from browser_config import launch
from playwright.sync_api import sync_playwright
from verify_analysis import HTML, MOTOR

# Use screen coordinates to include SVG transforms applied to vertical titles.
LAYOUT = """() => {
 const bad=[];
 for(const svg of document.querySelectorAll('#rWork svg.lab-viz')){
    if(!svg.getClientRects().length)continue;
    const area=svg.getBoundingClientRect(), boxes=[];
    for(const t of svg.querySelectorAll('text')){
      const b=t.getBoundingClientRect(),id=svg.id, label=t.textContent;
      if(b.left<area.left-.5||b.top<area.top-.5||b.right>area.right+.5||b.bottom>area.bottom+.5)
        bad.push([id,'clipped',label,Math.round(b.left-area.left), Math.round(b.right-area.right)]);
      for(const [s,a] of boxes){
        if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>0.5 &&
           Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>0.5)
          bad.push([id,'overlap',s,label])
      }
      boxes.push([label,b])
    }
    if(svg.querySelector('[d*="NaN"],[d*="Infinity"],[points*="NaN"]'))
      bad.push([svg.id,'bad path']);
 }
 if(document.body.scrollWidth>innerWidth+1)bad.push(['overflow',innerWidth,document.body.scrollWidth]);
 return bad
}"""
TRACE = [t for t in MOTOR["traces"] if t["kind"] == "motion"]
READ_FRAME = """() => Array.from(document.querySelectorAll('#rWavePlot,.r-panel'),
                                   e=>Number(e.dataset.frame))"""
SET_FRAME = """k=>{const s=document.querySelector('#rTime')
                    s.value=k;s.dispatchEvent(new Event('input'))}"""


def ready(page):
    page.wait_for_selector("#rBundle,.lab-error")
    assert not page.locator(".lab-error").count(), page.locator(".lab-error").all_text_contents()


def layout(page):
    problems = page.evaluate(LAYOUT)
    assert not problems, (page.url, problems[:5])


def synced(page, k):
    assert page.evaluate(READ_FRAME) == [k] * 7
    assert page.locator("#rFrame").inner_text() == f"{k + 1} / 285 帧"
    assert page.locator("#rStamp").inner_text() == f"t = {k * 0.05:.2f} ms"
    assert int(page.locator("#rTime").input_value()) == k


def seek(page, k):
    page.evaluate(SET_FRAME, k)
    synced(page, k)


def shape(page):
    for w, h in [
        (1920, 1080),
        (1440, 900),
        (1366, 768),
        (1280, 720),
        (1024, 768),
        (844, 900),
        (390, 844),
        (320, 780),
    ]:
        page.set_viewport_size(dict(width=w, height=h))
        page.wait_for_function("""()=>Math.abs(document.querySelector('#rWavePlot').viewBox.baseVal.width
         - document.querySelector('#rWave').clientWidth)<2""")
        for window in ("start", "pulse", "release", "tail", "final", "full"):
            page.select_option("#rWindow", window)
            layout(page)
        if w >= 1024:
            page.click("#rFit")
            layout(page)
            assert page.locator("#rWork").evaluate(
                "(e)=>e.scrollHeight<=e.clientHeight+1 && e.scrollWidth<=e.clientWidth+1"
            ), (w, h)
            page.keyboard.press("Escape")
            assert not page.locator(".r-fit").count()
    page.set_viewport_size(dict(width=1440, height=960))
    for control in ["rSignal", "rMag", "rTemp", "rMap", "rLayout"]:
        options = page.locator(f"#{control} option").evaluate_all("xs=>xs.map(x=>x.value)")
        for option in [*options, options[0]]:
            page.select_option("#" + control, option)
            layout(page)


def playback(page, quick):
    seek(page, 0)
    assert page.is_disabled("#rPrev")
    page.click("#rNext")
    synced(page, 1)
    page.keyboard.press("ArrowRight")
    synced(page, 2)
    page.click("#rPrev")
    synced(page, 1)
    page.keyboard.press("End")
    synced(page, 284)
    assert page.is_disabled("#rNext")
    page.keyboard.press("Home")
    synced(page, 0)
    page.click("#rDifference")
    synced(page, 13)
    page.click('[data-k="45"]')
    synced(page, 45)
    # Drag the actual range input, then the cursor. Compare all seven panels.
    for selector in ("#rTime", "#rWavePlot"):
        box = page.locator(selector).bounding_box()
        x, y, w = box["x"], box["y"] + box["height"] / 2, box["width"]
        page.mouse.move(x + w * 0.27, y)
        page.mouse.down()
        page.mouse.move(x + w * 0.74, y, steps=5)
        page.mouse.up()
        k = int(page.locator("#rTime").input_value())
        assert 188 < k < 225, (selector, k)
        synced(page, k)
    page.select_option("#rWindow", "release")
    synced(page, 40)
    assert page.locator("#rTime").get_attribute("max") == "72"
    page.select_option("#rRate", "24")
    # Verify sequential frame commits and the terminal pause independently of FPS.
    page.evaluate("""()=>{
        window.observed=[];
        window.observer=new MutationObserver(()=>{
          const panels=document.querySelectorAll('#rWavePlot,.r-panel')
          const indices=Array.from(panels,n=>n.dataset.frame)
          observed.push(new Set(indices).size===1 ? +indices[0] : 'torn')
        })
        observer.observe(document.querySelector('#rWavePlot'),{attributes:true,
                           attributeFilter:['data-frame']})
    }""")
    page.click("#rPlay")
    page.wait_for_function("()=>document.querySelector('#rPlay').textContent==='重播'")
    assert page.evaluate("observed") == list(range(41, 73)), page.evaluate("observed")
    synced(page, 72)
    page.check("#rLoop")
    page.evaluate("observed=[]")
    page.click("#rPlay")
    page.wait_for_function("()=>observed.length>=36")
    page.click("#rPlay")
    assert page.evaluate("observed.slice(0,36)") == [*range(40, 73), 40, 41, 42]
    page.evaluate("observer.disconnect()")
    page.uncheck("#rLoop")
    page.click("#rPlay")
    seek(page, 60)
    page.wait_for_timeout(150)
    synced(page, 60)
    page.select_option("#rWindow", "full")
    if not quick:
        page.click("#rFit")
        seek(page, 0)
        page.evaluate("""()=>{
            window.observed=[0]
            observer.observe(document.querySelector('#rWavePlot'),
                {attributes:true,attributeFilter:['data-frame']})
        }""")
        page.click("#rPlay")
        page.wait_for_function(
            "()=>document.querySelector('#rPlay').textContent==='重播'", timeout=120000
        )
        page.evaluate("observer.disconnect()")
        assert page.evaluate("observed") == list(range(285))
        synced(page, 284)
        page.keyboard.press("Escape")
        seek(page, 45)
        print("All 285 frames presented in order on seven panels", flush=True)
    page.select_option("#rRate", "12")


def matrix(page):
    def check_matrix_download():
        ids = page.locator("#rMatrix [data-match]").evaluate_all(
            "nodes=>nodes.map(x=>+x.dataset.match)"
        )
        with page.expect_download() as pending:
            page.click("#rMatrixCSV")
        with pending.value.path().open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert [int(r["run_index"]) for r in rows] == ids
        for row, i in zip(rows, ids, strict=True):
            assert row["trace_sha256"] == TRACE[i]["sha256"]
            assert row["joint_pass"] == str(TRACE[i]["joint_pass"]).lower()
            assert row["algorithm"] == TRACE[i]["controller"]
            assert float(row["peak_copper_rise_k"]) > 0
            assert float(row["target_a"]) == TRACE[i]["target_a"]

    pairs = page.locator("#rPreset option").evaluate_all("nodes=>nodes.map(n=>n.value)")
    expected = {
        "strategy": {"controller"},
        "observer": {"controller"},
        "tracking": {"controller"},
        "direction": {"scenario"},
        "holdout": {"scenario", "deadtime_ns"},
        "sign": {"target_a"},
        "deadtime": {"deadtime_ns"},
        "refinement": {"refinement"},
    }
    for key in pairs:
        if key == "custom":
            continue
        page.select_option("#rPreset", key)
        ready(page)
        a, b = [TRACE[int(page.locator(f"#rRun{i}").input_value())] for i in range(2)]
        params = ("scenario", "controller", "target_a", "deadtime_ns", "refinement")
        assert {k for k in params if a[k] != b[k]} == expected[key], key
    page.select_option("#rPreset", "strategy")
    ready(page)
    page.click("#rCatalogue summary")
    check_matrix_download()
    page.check("#rSame")
    assert page.locator("#rMatrix [data-match]").count() == 4
    check_matrix_download()
    page.click('#rMatrix [data-match="35"]')
    ready(page)
    assert page.locator("#rRun1").input_value() == "35"
    assert "通过" in page.locator("#rGate").inner_text()
    page.uncheck("#rSame")
    page.click("#rCollapse")
    page.click('[data-turn="0"]')
    synced(page, 269)
    assert page.locator("#rSignal").input_value() == "speed"
    assert page.locator("#rWindow").input_value() == "final"
    page.select_option("#rWindow", "full")
    page.select_option("#rSignal", "iq")


def click_at(page, selector, x, y):
    element = page.locator(selector)
    element.scroll_into_view_if_needed()
    r = element.bounding_box()
    page.mouse.click(r["x"] + r["width"] * x / 414, r["y"] + r["height"] * y / 316)


def interaction(page):
    seek(page, 45)
    page.select_option("#rPreset", "direction")
    ready(page)
    synced(page, 45)
    assert [page.locator("#rRun" + str(i)).input_value() for i in range(2)] == ["14", "30"]
    click_at(page, "#rPlotmag0", 281, 118)
    probe = page.locator("#rProbe")
    assert probe.evaluate("e=>e.classList.contains('r-pinned')")
    before = probe.inner_text()
    assert "µK" in before and " T" in before and "无解" not in before
    seek(page, 46)
    assert (
        probe.inner_text() != before
        and probe.inner_text().splitlines()[0] == before.splitlines()[0]
    )
    assert page.locator(".r-cross:visible").count() == 4
    # A stored link must reproduce the same physical point after a cold reload.
    linked = page.locator("#rLink").get_attribute("href")
    assert "~" in linked
    expected_probe = probe.inner_text()
    page.goto(base_url(page) + linked)
    page.reload()
    ready(page)
    synced(page, 46)
    assert probe.inner_text() == expected_probe
    assert page.locator(".r-cross:visible").count() == 4
    page.click("#rFit")
    for w, h in [(1280, 720), (1366, 768), (1024, 768), (1440, 960)]:
        page.set_viewport_size(dict(width=w, height=h))
        page.wait_for_function("""()=>Math.abs(document.querySelector('#rWavePlot').viewBox.baseVal.width
         - document.querySelector('#rWave').clientWidth)<2""")
        layout(page)
        assert page.locator("#rWork").evaluate("""e=>{
          const p=e.querySelector('#rProbe').getBoundingClientRect();
          return p.height>0 && e.scrollHeight<=e.clientHeight+1 &&
           Array.from(e.querySelectorAll('.r-panel')).every(cell=>{
             const rect=cell.getBoundingClientRect()
             return rect.top>=p.bottom && rect.bottom<=innerHeight+1
           })
        }"""), (w, h)
    page.keyboard.press("Escape")
    probe.locator("#rUnlock").click()
    assert "~" not in page.locator("#rLink").get_attribute("href")
    assert not page.locator(".r-cross:visible").count()
    click_at(page, "#rPlotmag0", 281, 118)
    click_at(page, "#rPlotmag1", 189, 145)
    click_at(page, "#rPlotmag1", 189, 145)
    assert probe.inner_text().count("无解") == 4
    click_at(page, "#rPlotmag1", 189, 145)
    # Both maps must rotate even if only A is dragged.
    page.locator("#rPlotmap0").scroll_into_view_if_needed()
    box = page.locator("#rPlotmap0").bounding_box()
    maps = page.locator(".r-map svg.lab-viz")
    points = "elements=>elements.map(e=>e.querySelector('polygon').getAttribute('points'))"
    before = maps.evaluate_all(points)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 100, y - 50, steps=3)
    page.mouse.up()
    assert all(a != b for a, b in zip(before, maps.evaluate_all(points), strict=True))
    layout(page)
    page.click("#rReset")
    assert maps.evaluate_all(points) == before
    page.select_option("#rMag", "bx")
    page.select_option("#rTemp", "absolute")
    page.select_option("#rMap", "lq")
    page.select_option("#rSignal", "winding")
    assert " K" in page.locator("#rLegend").inner_text()
    page.click("#rSwap")
    ready(page)
    synced(page, 46)
    assert page.locator("#rRun0").input_value() == "30"
    link = page.locator("#rLink").get_attribute("href")
    page.goto(base_url(page) + link)
    page.reload()
    ready(page)
    synced(page, 46)
    assert [
        page.locator("#" + s).input_value()
        for s in ("rRun0", "rRun1", "rMag", "rTemp", "rMap", "rSignal")
    ] == ["30", "14", "bx", "absolute", "lq", "winding"]
    page.click("#rOverlay")
    page.wait_for_selector("#file0", state="attached")
    for i, k in enumerate([30, 14]):
        assert page.locator("#file" + str(i)).input_value() == TRACE[k]["file"]
    page.click('#labOptions [href^="#analysis/replay/"]')
    ready(page)
    synced(page, 46)
    page.click("#rPlay")
    page.click('.lab-tabs [href="#analysis/map"]')
    page.wait_for_selector("#mapMode")
    page.wait_for_timeout(200)
    assert not page.locator("#rWork").count()


def base_url(page):
    return page.url.split("#")[0]


def point_traces(page):
    link = "#analysis/replay/9-14-45-probeRise-mag-rise-torque-all-42-29-full~0.036,0.006"
    page.goto(base_url(page) + link)
    ready(page)
    synced(page, 45)
    assert page.locator("#rSignal").input_value() == "probeRise"
    assert "1.57829" in page.locator("#rLegend").inner_text()
    page.click("#rPointB")
    assert page.locator("#rSignal").input_value() == "probeMag"
    page.select_option("#rMag", "by")
    page.click("#rPointB")
    assert page.locator("#rSignal").input_value() == "probeBy"
    page.select_option("#rTemp", "absolute")
    page.click("#rPointT")
    assert page.locator("#rSignal").input_value() == "probeTemp"
    assert " K" in page.locator("#rLegend").inner_text()
    layout(page)
    with page.expect_download() as pending:
        page.click("#csv-rBundle")
    with pending.value.path().open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 570
    for row in rows:
        assert float(row["probe_x_mm"]) == 36 and float(row["probe_y_mm"]) == 6
        assert math.isclose(
            math.hypot(float(row["probe_bx_t"]), float(row["probe_by_t"])),
            float(row["probe_b_norm_t"]),
            abs_tol=1e-13,
        )
        assert math.isclose(
            float(row["probe_t_stator_c"]),
            25 + 1e-6 * float(row["probe_delta_t_cu_uk"]),
            rel_tol=0,
            abs_tol=2e-13,
        )
    for i, expected in enumerate([1.57829493, 1.0901444]):
        assert math.isclose(float(rows[90 + i]["probe_delta_t_cu_uk"]), expected, abs_tol=1e-7)
    with page.expect_download() as pending:
        page.click("#svg-rBundle")
    svg = ElementTree.parse(pending.value.path()).getroot()
    assert "同坐标探针" in " ".join(svg.itertext())
    assert json.loads(svg.find("{*}metadata").text)["view"]["probe"] == {
        "x": 0.036,
        "y": 0.006,
        "pinned": True,
    }
    page.click("#rUnlock")
    assert page.locator("#rSignal").input_value() == "iq"
    assert not page.locator('#rSignal option[value^="probe"]').count()
    click_at(page, "#rPlotmag0", 185, 140)
    assert page.is_disabled("#rPointB") and page.is_disabled("#rPointT")
    page.click("#rUnlock")
    page.select_option("#rMag", "mag")
    page.select_option("#rTemp", "rise")


def sweep(page, quick):
    page.select_option("#rTemp", "rise")
    options = page.locator("#rRun0 option").evaluate_all("xs=>xs.map(x=>Number(x.value))")
    if not quick:
        assert sorted(options) == list(range(52))
    for i in options[:4] if quick else options:
        page.select_option("#rRun0", str(i))
        ready(page)
        assert page.locator("#rRun0").input_value() == str(i)
        seek(page, 0)
        assert "0 µK" in page.locator("#rValtemp0").inner_text()
        seek(page, 45)
        assert TRACE[i]["controller"] in page.evaluate(
            "()=>document.querySelector('#rBundle').exportData.extraMeta.experiments[0].file"
        )
        seek(page, 284)
        layout(page)
    print("Exercised", len(options[:4] if quick else options), "run selections", flush=True)


def export(page):
    page.goto(base_url(page) + "#analysis/replay/9-14-45-iq-mag-rise-torque-all-42-29-full")
    ready(page)
    synced(page, 45)
    for idx in ("svg-rBundle", "png-rBundle", "csv-rBundle", "rFields"):
        with page.expect_download() as pending:
            page.click("#" + idx)
        tag = "-series.csv" if idx == "csv-rBundle" else "f046-2250us"
        assert tag in pending.value.suggested_filename
        path = pending.value.path()
        if idx == "svg-rBundle":
            root = ElementTree.parse(path).getroot()
            assert len(root.findall(".//{*}image")) == 4
            assert len(root.findall(".//{*}polygon")) >= 8
            s = " ".join(root.itertext())
            for token in (
                "位置 x / mm",
                "位置 y / mm",
                "时间 t / ms",
                "µK",
                "N·m",
                "i_d / A",
                "i_q / A",
                "t = 2.25 ms",
                "Hu 双指令",
                "Hu 边沿返回",
            ):
                assert token in s, token
            meta = json.loads(root.find("{*}metadata").text)
            assert meta["frame"] == 46
            assert math.isclose(meta["time_s"], 0.00225)
            assert meta["experiments"][0]["trace"] == TRACE[9]["sha256"]
        if idx == "png-rBundle":
            raw = path.read_bytes()
            assert raw.startswith(b"\x89PNG")
            assert struct.unpack(">II", raw[16:24]) == (2592, 2508)
        if idx == "csv-rBundle":
            with path.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
            assert len(rows) == 570
            assert not rows[0]["mean_copper_w"] and rows[0]["peak_copper_rise_uk"] == "0"
            assert rows[90]["algorithm"] == "hu_dual"
            assert rows[91]["algorithm"] == "hu_return_edge"
            assert rows[90]["time_s"] == rows[91]["time_s"]
            assert math.isclose(float(rows[90]["iq_a"]), 0.80201317, abs_tol=1e-8)
            assert math.isclose(float(rows[91]["iq_a"]), 0.69178155, abs_tol=1e-8)
            assert math.isclose(float(rows[-1]["time_s"]), 0.0142)
        if idx == "rFields":
            counts = {}
            with path.open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    assert None not in row and None not in row.values()
                    assert row["frame"] == "46" and math.isclose(float(row["time_s"]), 0.00225)
                    key = (row["lane"], row["kind"])
                    counts[key] = counts.get(key, 0) + 1
                    if row["kind"] == "xfemm_element":
                        assert math.isclose(
                            math.hypot(float(row["bx_t"]), float(row["by_t"])),
                            float(row["b_norm_t"]),
                            abs_tol=1e-13,
                        )
                    if row["kind"] == "working_point":
                        ref = rows[90 + (row["lane"] == "B")]
                        for name in ("id_a", "iq_a", "torque_nm", "flux_d_wb", "flux_q_wb"):
                            assert ref[name] == row[name], name
            for lane in ("A", "B"):
                assert counts[lane, "thermal_node"] == 14566
                assert counts[lane, "xfemm_element"] in (37930, 37936)
                assert counts[lane, "angular_slice"] == 9
                assert counts[lane, "working_point"] == 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--quick", action="store_true", help="Exercise four tracks during development"
    )
    args = parser.parse_args()
    errors = []
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        html = Path(temp) / "standalone.html"
        shutil.copyfile(HTML, html)
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.set_default_timeout(22000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("requestfailed", lambda r: errors.append(r.url))
        page.on(
            "request",
            lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None,
        )
        page.goto(html.as_uri() + "#analysis/replay")
        ready(page)
        playback(page, args.quick)
        print("Playback passed", flush=True)
        for check in (shape, matrix, interaction, point_traces):
            check(page)
            print(check.__name__, "passed", flush=True)
        page.goto(html.as_uri() + "#analysis/replay/strategy")
        ready(page)
        sweep(page, args.quick)
        export(page)
        print("All paired exports passed", flush=True)
        page.goto(html.as_uri() + "#analysis/replay/999-1-0")
        page.wait_for_selector(".lab-error")
        assert not page.locator("#rWork").count()
        page.click("#labOptions a")
        ready(page)
        browser.close()
    assert not errors, errors
    print("Offline linked playback verified.")


if __name__ == "__main__":
    main()
