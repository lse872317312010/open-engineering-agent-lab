"""Smoke-test the packaged Site through a same-origin browser, without publishing."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from browser_config import launch
from playwright.sync_api import sync_playwright
from verify_replay import ready, seek

HERE = Path(__file__).resolve().parent
SITE = HERE.parents[1] / "outputs/workbench-site"
ORIGIN = "https://workbench.test"
PAGE = ORIGIN + "/workbench.html"


def serve(route):
    url = urlsplit(route.request.url)
    if url.scheme != "https" or url.netloc != "workbench.test":
        route.abort()
        return
    if url.path == "/favicon.ico":
        route.fulfill(status=204)
        return
    file = (SITE / url.path.lstrip("/")).resolve()
    if not file.is_relative_to(SITE) or not file.is_file():
        route.fulfill(status=404)
        return
    route.fulfill(path=file)


def main():
    errors = []
    catalog = json.loads((HERE / "catalog.json").read_bytes())
    report = next(row["key"] for row in catalog if row["template"] and row["series"])
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.route("**/*", serve)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
        page.goto(PAGE + "#overview")
        page.wait_for_selector(".phase-grid article")
        assert page.locator(".phase-grid article").count() == 8
        page.click("nav [data-page=results]")
        page.wait_for_selector("#resultsTable tbody tr")
        assert page.locator("#resultsTable tbody tr").count() == len(catalog)
        assert "680" in page.locator("#subtitle").inner_text()
        page.click(f'#resultsTable a[href="#results/{report}"]')
        page.wait_for_selector("#expPlot")
        page.click("#viewReport")
        page.wait_for_selector("#reportBody iframe")
        frame = page.locator("#reportBody iframe")
        assert frame.get_attribute("sandbox") == "allow-scripts"
        assert "default-src 'none'" in frame.get_attribute("srcdoc")
        page.click("#reportDialog form button")
        page.wait_for_selector("#reportBody iframe", state="detached")
        page.click("nav [data-page=analysis]")
        ready(page)
        for index in (1, 147, 284, 0):
            seek(page, index)
        page.set_viewport_size({"width": 390, "height": 844})
        seek(page, 50)
        browser.close()
    assert not errors, errors
    print("Site overview, catalog, report sandbox and linked time controls verified.")


if __name__ == "__main__":
    main()
