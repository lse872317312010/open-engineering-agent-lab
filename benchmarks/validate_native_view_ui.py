"""Focused browser check of one generated native FOC view (not V1 acceptance)."""

import argparse
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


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
    with sync_playwright() as p:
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
            page.select_option("#native-signal", absent["id"])
            assert "未记录" in page.locator("#native-value").inner_text()
            assert page.locator("#native-chart polyline").count() == 0
            page.locator("#native-row").evaluate(
                "(el, i) => {el.value=i;el.dispatchEvent(new Event('input'))}", n - 1
            )
            assert "无新 PI 执行" in page.locator("#native-row-meta").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            assert not errors, errors
            assert not any(x.startswith(("http://", "https://")) for x in requests), requests
            page.close()
        browser.close()
    print("native FOC desktop/mobile negative B1, hierarchy, row and omissions verified")


if __name__ == "__main__":
    main()
