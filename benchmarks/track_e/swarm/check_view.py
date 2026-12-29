"""Offline, optional Chromium regression for the E reports. No remote page is requested."""
import argparse
import csv
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright
from projection import require, sha

# Test the visible controls and cursor text, using actual CSV values read separately in Python.
INTERACT = r"""async ({slug, name, probes, outcome}) => {
    const one = s => document.querySelector(s);
    const wait = async () => {
        for(let i=0;i<4000 && document.body.dataset.state==="loading";i++){
            await new Promise(r=>setTimeout(r,5));
        }
        if(document.body.dataset.state!=="ready")
            throw Error("not ready: "+one("#alert").textContent);
    };
    const check = (ok,note) => {if(!ok) throw Error(name+" "+note)};
    const change = async (el,val) => {
        el.value=val;el.dispatchEvent(new Event("change"));await wait();
    };
    const button = layer => one("nav [data-layer="+layer+"]");
    const fits = () => document.documentElement.scrollWidth<=window.innerWidth;
    const click = el => el.dispatchEvent(new MouseEvent("click",{bubbles:true}));
    await change(one("#run"),name);
    check(one("#run").value===name && fits(),"case or layout");
    const identity=JSON.parse(one("#identity").textContent);
    check(identity.id===name,"cross-case identity");
    const scores=JSON.parse(one("#details").textContent).comparison;
    check(scores.reference!==name && !!one("#compareMetrics tbody tr"),"self-comparison");
    if(name==="pi_100")check(scores.comparator.rms_ref_speed_error_rad_s<.5,"wrong paired score");
    if(name==="fig6_100")check(scores.comparator.rms_ref_speed_error_rad_s>3.04
                              && !scores.full_horizon,"wrong prefix score");
    const count=one("#signal").options.length;
    const active=[...one("#signal").options].map(x=>x.value);
    check(active.every(x=>x.startsWith(name+".")||x.startsWith(name+"_inner.")),"mixed clocks");
    if(name.endsWith("_cta")){
        check(!one("#inactive").hidden && active.every(x=>!x.includes("_hat_")),
              "bypassed observer");
        check(!one("#blocks [data-node=observer]"),"inactive node");
    }
    if(name.startsWith("pi_"))check(!one("#blocks [data-node=eso]"),"PI branch ESO");
    if(outcome==="observer_guard"){
        check(one("#paired").textContent.includes("45")&&one("#paired").textContent.includes("882"),
              "unguarded extrapolation");
    }
    for(const {id,values,n} of probes){
        await change(one("#signal"),id);
        check(+one("#cursor").max===n-1,"wrong time grid "+id);
        check(one("#chartHeading").textContent.includes(id.split(".")[1]),"heading");
        for(const [i,t,v] of values){
            await change(one("#index"),i);
            const r=[...document.querySelectorAll("#reading b")].map(x=>x.textContent);
            check(r[0]===t && r[1]===v && +one("#cursor").value===i,"inexact raw row "+id+" "+i);
        }
        one("#back").click();
        check(+one("#index").value===n-2,"previous index");
        one("#forward").click();one("#zoom").click();one("#reset").click();
        check(+one("#index").value===n-1,"last index");
    }
    const sel=one("#signal").value;
    button("graph").click();
    check(!one("#graph").hidden && fits(),"graph navigation");
    check(one("#port .active").dataset.sig===sel,"port not selected");
    const wires=one("#slice").querySelectorAll("g[data-sig]");
    check(wires.length===one("#wire").querySelectorAll("tbody tr").length,"edge coverage");
    if(wires.length){
        const to=wires[0].dataset.sig;
        click(wires[0]);await wait();
        check(one("#signal").value===to,"select directed edge");
    }
    const g=one("#blocks button.tag");
    if(g){
        g.click();check(one("#blocks").children.length===1,"drill-down");
        one("#crumb button").click();check(one("#blocks").children.length>1,"return");
    }
    const pi={zhang:"pi",wang:"foc",liu:"pi",kahsay:"current"}[slug];
    one("#blocks [data-node="+pi+"]").click();await wait();
    button("settings").click();
    check(!one("#settings").hidden && fits(),"settings navigation");
    check(one("#atoms").querySelectorAll("button").length===6,"PI detail missing");
    one("#atoms button").click();
    check(one("#code details[open] pre").textContent.includes("def radial_limit"),"code location");
    check(one("#inputs pre").textContent.length>300,"empty inputs");
    const focused=one("#signal").value;
    button("trial").click();
    check(!one("#trial").hidden && one("#signal").value===focused && fits(),"selection lost");
    if(one("#compare").disabled===false){
        one("#compare").click();await wait();one("#compare").click();await wait();
    }
    return {name,signals:count,raw_checks:probes.length*3,streams:probes.length,
            port_edges:wires.length};
}"""


def probe(root, path):
    with (root/path).open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header, rows = next(reader), list(reader)
    names = ["load_speed_rad_s", "motor_actual_rad_s", "position_error_rad", "iq_a"]
    name = next(x for x in names if x in header)
    col = header.index(name)
    n = len(rows)
    values = [[i, rows[i][0], rows[i][col]] for i in (0, n//2, n-1)]
    return dict(id=Path(path).stem+"."+name, values=values, n=n)


def check_file(browser, root, row, width, screenshots):
    source = root/row["report"]
    require(sha(source) == row["report_sha256"], "HTML changed")
    slug = row["name"]
    page = browser.new_page(viewport=dict(width=width, height=940), offline=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: errors.append(req.url)
            if req.url.startswith(("http:", "https:")) else None)
    page.set_default_timeout(120000)
    page.set_content(source.read_text(encoding="utf-8"), timeout=180000)
    page.wait_for_function("document.body.dataset.state==='ready'")
    require(page.locator("#run option").count() == row["case_count"], "case count")
    if screenshots:
        for layer in ("trial", "graph", "settings"):
            page.locator(f'nav [data-layer="{layer}"]').click()
            if layer == "trial":
                page.screenshot(path=screenshots/f"{slug}-{width}.png")
            else:
                page.locator("#"+layer).screenshot(path=screenshots/f"{slug}-{layer}-{width}.png")
        page.locator('nav [data-layer="trial"]').click()
    tests = []
    for name, case in row["runs"].items():
        probes = [probe(root, r["path"]) for r in case["raw"] if r["path"].endswith(".csv")]
        stats = page.evaluate(INTERACT, dict(slug=slug, name=name, probes=probes,
                                             outcome=case["limit_outcome"]))
        require(not errors, str(errors))
        inputs = page.locator("#downloads a").first.get_attribute("href")
        require(inputs == slug+"-inputs.json" and sha(source.parent/inputs) == row["inputs_sha256"],
                "input link mismatch")
        ledger = page.locator("#downloads a").nth(1).get_attribute("href")
        require(ledger == "../"+case["ledger"] and (root/case["ledger"]).is_file(),
                "ledger link mismatch")
        if slug == "kahsay":
            npz = page.locator("#downloads a").last.get_attribute("href")
            require(npz == "../"+case["raw"][1]["path"], "NPZ link mismatch")
        tests.append(stats)
    downloads = {}
    if width > 700:
        case = row["runs"][list(row["runs"])[-1]]
        expected = {Path(f["path"]).stem: f["sha256"] for f in case["raw"]
                    if f["path"].endswith(".csv")}
        expected["original"] = row["result_sha256"]
        for key, digest in expected.items():
            with page.expect_download() as task:
                page.locator(f'#downloads button[data-download="{key}"]').click()
            download = task.value
            require(sha(download.path()) == digest, "download differs from original")
            downloads[download.suggested_filename] = digest
    page.close()
    require(not errors, str(errors))
    return dict(paper=slug, width=width, sha256=sha(source), runs=tests, downloads=downloads,
                errors=errors)


def main(output, reports, screenshots, paper):
    index = json.loads((reports/"results.json").read_bytes())
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"), headless=True)
        result = dict(chromium=browser.version, tests=[])
        for row in index["papers"].values():
            if paper and row["name"] != paper:
                continue
            require(row["report"] == "reports/"+row["name"]+".html", "wrong report path")
            for width in (1366, 390):
                print(row["name"], width, flush=True)
                result["tests"].append(check_file(browser, reports.parent, row, width, screenshots))
        browser.close()
    require(result["tests"], "nothing selected")
    with output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--reports", type=Path, required=True)
    ap.add_argument("--screenshots", type=Path)
    ap.add_argument("--paper")
    args = ap.parse_args()
    main(args.output, args.reports, args.screenshots, args.paper)
