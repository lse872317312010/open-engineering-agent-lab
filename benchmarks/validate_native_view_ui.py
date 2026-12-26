"""Focused browser check of one generated native FOC view (not V1 acceptance)."""

import argparse
import copy
import hashlib
import json
import math
import re
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright


def set_row(page, index):
    page.locator("#native-row").evaluate(
        "(el, i) => {el.value=i;el.dispatchEvent(new Event('input'))}", index
    )


def assert_event_selection(page, samples, index, command_us, applied_us, *, logged):
    assert page.locator("#native-path button").last.get_attribute("data-node") == "dq_limit"
    details = page.locator("details:has(#native-evidence)")
    if not details.evaluate("el => el.open"):
        details.locator("summary").click()
    assert page.locator("#native-evidence").is_visible()
    evidence = json.loads(page.locator("#native-evidence").inner_text())
    assert evidence["row"] == index
    assert evidence["columns"] == samples["columns"]
    assert evidence["values"] == samples["rows"][index]
    timing = page.locator("#native-limiter-timing")
    assert timing.is_visible()
    assert math.isclose(float(timing.get_attribute("data-command-time-us")), command_us)
    assert math.isclose(float(timing.get_attribute("data-application-time-us")), applied_us)
    assert timing.get_attribute("data-application-logged") == str(logged).lower()
    assert "非实测 PWM 边沿" in timing.inner_text()


def write_sparse_ui_fixture(root, destination, view, *, delay=25e-6):
    """A synthetic renderer-only fixture, never a run/trace or scientific gate."""
    fixture = copy.deepcopy(view)
    samples = fixture["samples"]
    time_col = samples["columns"].index("time_s")
    flag_col = samples["columns"].index("voltage_limited")
    timestep = samples["rows"][1][time_col]
    assert math.isclose(timestep, 50e-6)
    start = samples["rows"][0][:]
    count = 2001
    samples["rows"] = []
    samples["row_meta"] = []
    for index in range(count):
        row = start[:]
        row[time_col] = index * timestep
        row[flag_col] = int(index in (1, count - 2, count - 1))
        samples["rows"].append(row)
        endpoint = index == count - 1
        meta = dict(
            kind="endpoint" if endpoint else "control_tick",
            command_epoch=index - 1 if endpoint else index,
            command_is_new=not endpoint,
            plant_epoch=index,
            voltage_angle_epoch=index,
            applied_epoch=index - 1 if index else None,
            voltage_kind="reexpressed_endpoint" if endpoint else (
                "at_tick" if index else "initial_hold"
            ),
        )
        samples["row_meta"].append(meta)
    hold = next(node for node in fixture["nodes"] if node["id"] == "hold")
    next(param for param in hold["parameters"] if param["name"] == "delay")["value"] = delay
    fixture["provenance"] = {
        "source_revision": "SYNTHETIC UI ONLY — no run evidence",
        "producer": "synthetic sparse limiter fixture",
    }
    html = (root / "index.html").read_text(encoding="utf-8")
    payload = json.dumps({"native_model": fixture}, ensure_ascii=False, allow_nan=False)
    payload = payload.replace("</", "<\\/")
    html, replacements = re.subn(
        r'(<script type="application/json" id="report-data">).*?(</script>)',
        lambda match: match[1] + payload + match[2],
        html,
        flags=re.DOTALL,
    )
    assert replacements == 1, "expected one inline report-data payload"
    destination.write_text(html, encoding="utf-8")
    return samples


def check_sparse_events(page, path, samples):
    page.goto(path.as_uri())
    page.select_option("#native-signal", "voltage_limited")
    assert page.locator("#native-row").input_value() == "0"
    # No generic linear interpolation of a command bit. All transitions remain
    # visible/clickable even though the analog chart would choose every third row.
    assert page.locator("#native-chart polyline").count() == 0
    markers = page.locator("#native-chart [data-limiter-event='true']")
    assert markers.count() == 3
    assert markers.evaluate_all(
        "es => es.map(e => [Number(e.dataset.eventRow), Number(e.dataset.eventValue)])"
    ) == [[1, 1], [2, 0], [1999, 1]]
    first = page.locator("#native-chart [data-event-row='1'][data-event-value='1']")
    assert first.is_visible()
    first.click()
    assert_event_selection(page, samples, 1, 50, 75, logged=False)
    assert page.locator("#native-value").inner_text() == "1 1"
    # A synthetic 25 us delay places model application between raw rows.
    assert all(not math.isclose(row[0] * 1e6, 75) for row in samples["rows"])
    assert page.locator("#native-event-select").is_visible()
    page.select_option("#native-event-select", "2")
    assert_event_selection(page, samples, 2, 100, 125, logged=False)
    assert page.locator("#native-value").inner_text() == "0 1"
    set_row(page, 2000)
    assert "无新 PI 执行" in page.locator("#native-row-meta").inner_text()
    assert page.locator("#native-value").inner_text() == "1 1"
    assert page.locator("#native-chart [data-event-row='2000']").count() == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--chromium-executable", type=Path)
    args = parser.parse_args()
    root = args.report.resolve()
    view = json.loads((root / "data.json").read_text())["native_model"]
    assert view["gate"]["passed"] is False, "use a preserved negative B1 fixture"
    data = view["samples"]
    n = len(data["rows"])
    for name, file in (("config", "config.json"), ("trace", "trace.csv"),
                       ("summary", "summary.json")):
        assert hashlib.sha256((root / "native" / file).read_bytes()).hexdigest() == (
            view["provenance"][name + "_sha256"]
        )
    assert data["row_meta"][1]["command_epoch"] == 1
    assert data["row_meta"][1]["applied_epoch"] == 0
    signal = next(s for s in view["signals"] if s["column"] == "vq_v")
    absent = next(s for s in view["signals"] if s["status"] == "unrecorded")
    with (
        tempfile.TemporaryDirectory(prefix="oeal-limiter-ui-") as temporary,
        sync_playwright() as p,
    ):
        sparse_path = Path(temporary) / "synthetic-sparse-limiter.html"
        sparse_samples = write_sparse_ui_fixture(root, sparse_path, view)
        near_path = Path(temporary) / "synthetic-near-full-delay.html"
        near_samples = write_sparse_ui_fixture(
            root, near_path, view, delay=math.nextafter(50e-6, 0.0)
        )
        launch = ({"executable_path": str(args.chromium_executable)}
                  if args.chromium_executable else {"channel": "chrome"})
        browser = p.chromium.launch(**launch)
        for viewport in ({"width": 1400, "height": 900}, {"width": 390, "height": 844}):
            page = browser.new_page(viewport=viewport)
            errors, requests = [], []
            page.on("pageerror", lambda exc, errors=errors: errors.append(str(exc)))
            page.on("request", lambda req, requests=requests: requests.append(req.url))
            page.goto((root / "index.html").as_uri())
            assert page.locator("#native-model").is_visible()
            assert not page.locator("#explorer").is_visible()
            assert page.locator("#native-gate").inner_text() == "B1 未通过"
            page.locator("#native-map [data-node='controller']").click()
            page.locator("#native-map [data-node='q_pi']").click()
            assert "q_pi" in page.locator("#native-path button").evaluate_all(
                "buttons => buttons.map(b => b.dataset.node)"
            )
            assert "Kp_q" in page.locator("#native-params").inner_text()
            assert "V/A" in page.locator("#native-params").inner_text()
            assert view["provenance"]["source_revision"] in (
                page.locator("#native-source").inner_text()
            )
            page.select_option("#native-signal", signal["id"])
            page.locator("#native-row").evaluate(
                "(el, i) => {el.value=i;el.dispatchEvent(new Event('input'))}", 1
            )
            assert "指令 epoch: 1；生效 epoch: 0" in page.locator(
                "#native-row-meta"
            ).inner_text()
            expected = str(data["rows"][1][data["columns"].index(signal["column"])])
            actual = page.locator("#native-value").inner_text().split()[0]
            assert float(actual) == float(expected)
            page.locator("#native-chart").click()
            assert page.locator("#native-path button").last.get_attribute("data-node") == (
                signal.get("node_id") or next(x["id"] for x in view["nodes"]
                                             if signal["id"] in x["signals"])
            )
            page.select_option("#native-signal", "voltage_limited")
            page.locator("#native-row").evaluate(
                "(el, i) => {el.value=i;el.dispatchEvent(new Event('input'))}", 1
            )
            assert page.locator("#native-value").inner_text() == "1 1"
            assert page.locator("#native-path button").last.get_attribute("data-node") == "dq_limit"
            assert page.locator("#native-chart polyline").count() == 0
            assert data["row_meta"][2]["applied_epoch"] == 1
            assert data["rows"][1][data["columns"].index("vq_v")] == 0
            assert data["rows"][2][data["columns"].index("vq_v")] != 0
            first = page.locator("#native-chart [data-event-row='1'][data-event-value='1']")
            set_row(page, 0)
            assert first.is_visible()
            first.click()
            assert_event_selection(page, data, 1, 50, 100, logged=True)
            assert page.locator(f"#native-chart [data-event-row='{n - 1}']").count() == 0
            page.select_option("#native-signal", absent["id"])
            assert "未记录" in page.locator("#native-value").inner_text()
            assert page.locator("#native-chart polyline").count() == 0
            page.locator("#native-row").evaluate(
                "(el, i) => {el.value=i;el.dispatchEvent(new Event('input'))}", n - 1
            )
            assert "无新 PI 执行" in page.locator("#native-row-meta").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            check_sparse_events(page, sparse_path, sparse_samples)
            page.goto(near_path.as_uri())
            page.select_option("#native-signal", "voltage_limited")
            page.locator("#native-chart [data-event-row='1']").click()
            # Display rounding may equal the next tick; a fractional application
            # is still not a directly recorded event.
            assert_event_selection(page, near_samples, 1, 50, 100, logged=False)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            assert not errors, errors
            assert not any(x.startswith(("http://", "https://")) for x in requests), requests
            page.close()
        browser.close()
    print("native FOC desktop/mobile negative B1, hierarchy, limiter events, timing verified")


if __name__ == "__main__":
    main()
