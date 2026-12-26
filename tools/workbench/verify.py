"""Exercise the built, local workbench with Playwright and Microsoft Edge."""

import json
from pathlib import Path
from xml.etree import ElementTree

from browser_config import launch
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
URL = (ROOT / "reports/workbench.html").as_uri()
RESULTS = ROOT / "outputs/workbench-results"

SWEEP = """async () => {
  const invalid = [];
  const count = $('dataset').options.length;
  for (let i=0; i<count; i++) {
    if (i) {
      $('dataset').value = i;
      $('dataset').onchange();
    }
    const start = performance.now();
    while ($('view').textContent.startsWith('正在读取')) {
      if (performance.now() - start > 30000) throw Error('load timeout');
      await new Promise(resolve => setTimeout(resolve, 5));
    }
    const plot = $('expPlot');
    if (!plot || [...plot.querySelectorAll('text')].some(t => {
      const r = t.getBBox();
      return r.x < 0 || r.x+r.width > 1140 || r.y < 0 || r.y+r.height > 592;
    }) || plot.querySelector('path[d*="NaN"], path[d*="Infinity"]')) {
      invalid.push($('dataset').selectedOptions[0].textContent);
    }
  }
  return {invalid,count};
}"""


def main():
    catalog = json.loads((HERE / "catalog.json").read_text("utf8"))
    assert len({e["key"] for e in catalog}) == len(catalog)
    assert sum(entry["template"] for entry in catalog) == 41
    errors = []
    charts = 0
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(URL + "#overview")
        for i in range(8):
            page.locator(".flow button").nth(i).click()
            assert page.locator("#detail .result-link").count()
        page.goto(URL + "#results")
        page.wait_for_selector("#resultsTable")
        assert page.locator("#resultsTable tbody tr").count() == len(catalog)
        page.select_option("#scope", index=1)
        assert page.locator("#resultsTable tbody tr").count() == 41
        for entry in catalog:
            key = entry["key"]
            for file in entry["files"]:
                assert (RESULTS / key / file).is_file(), (key, file)
            if entry["template"]:
                original = browser.new_page()
                original.on("pageerror", lambda err: errors.append(str(err)))
                original.goto((RESULTS / key / entry["html"]).as_uri())
                original.wait_for_load_state("load")
                assert len(original.inner_text("body")) > 80, key
                original.close()
            page.goto(URL + "#results/" + key)
            page.wait_for_function(
                'key => document.getElementById("subtitle").textContent.startsWith(key+"　")',
                arg=key,
            )
            if not entry["series"]:
                assert page.locator("#rawFiles").count()
                continue
            result = page.evaluate(SWEEP)
            assert not result["invalid"], (key, result)
            charts += result["count"]
            if key == "current-loop":
                for control in ("savePlot", "saveRows"):
                    with page.expect_download() as download:
                        page.click("#" + control)
                    path = download.value.path()
                    if control == "savePlot":
                        ElementTree.parse(path)
                    else:
                        assert "source_row" in path.read_text("utf-8-sig")
        browser.close()
    assert not errors, errors
    assert charts == 680, charts
    print(f"Verified 41 reports, {len(catalog)} entries, {charts} charts and both exports.")


if __name__ == "__main__":
    main()
