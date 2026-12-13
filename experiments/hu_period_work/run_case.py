"""One local case from a pinned FEM input to audited curves and an offline interactive report."""

import argparse
import base64
import json
import tempfile
from pathlib import Path

from export_period import local_view
from native_store import read_request
from period_records import solution_bytes
from period_scope import ENGINE, HERE, anchor, dump, pinned, plan, read, require, sha
from review_period import curve_csv, reconstruct, review, show
from scan_period import metadata, run

PAGE = HERE / "workbench.html"
PAGE_SHA = "0e499b458cfa49295c0bfa449e095f17352ab072444d53bd6e8a86c35e21d606"
ATTACH = '<script id="local-data" type="application/json"></script>'


def attachment(folder, view):
    data = read(folder / "manifest.json")
    retained = [r for r in data["rows"] if "answer_gz" in r]
    selected = [r for r in retained if anchor(r["index"])]
    if retained:
        for i in (0, len(retained) - 1, len(retained) // 2):
            if len(selected) < 3 and retained[i] not in selected:
                selected.append(retained[i])
        selected.sort(key=lambda r: r["index"])
    require(len(selected) <= 3, "embedded field count")
    files = {}
    for r in selected:
        p = folder / "answers" / (r["key"] + ".ans.gz")
        solution_bytes(p, r)
        files[r["key"]] = base64.b64encode(p.read_bytes()).decode("ascii")
    obj = json.dumps(
        dict(view=json.loads(view), answers=files), allow_nan=False, separators=(",", ":")
    )
    require("<" not in obj and ">" not in obj, "unexpected markup in local data")
    return obj


def render(content, local):
    require(content.count(ATTACH) == 1, "wrong offline template")
    return content.replace(ATTACH, ATTACH.replace("</script>", local + "</script>")).encode("utf-8")


def preserve(path, data):
    """Write once, or resume an interrupted set of byte-identical deliverables."""
    if path.exists():
        require(path.read_bytes() == data, "output differs " + path.name)
        return
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        ready = Path(tmp) / "complete"
        ready.write_bytes(data)
        path.hardlink_to(ready)


def reviewed_case(raw, local, solver):
    """Recover a missing companion file without replacing the surviving file."""
    if all((raw / name).exists() for name in ("curves.csv", "report.json")):
        return review(raw, local, solver, check=True)[0]
    report, rows = reconstruct(raw, local, solver)
    pairs = [(raw / "curves.csv", curve_csv(rows, local)), (raw / "report.json", dump(report))]
    # Reject a changed companion before adding the missing one.
    for path, data in sorted(pairs, key=lambda pair: not pair[0].exists()):
        preserve(path, data)
    return report


def execute(out, solver, local, *, jobs=1, resume=False, keep=False, other=False):
    pinned(PAGE, PAGE_SHA)
    plan(local)
    backend = sha(solver)
    require(
        other or backend == ENGINE["solver_sha256"],
        "different solver, explicitly use --other-build",
    )
    if not resume:
        out.mkdir(parents=True)
    require(out.is_dir(), "missing case for --resume")
    preserve(out / "request.json", dump(local))
    raw = out / "raw"
    if (raw / "manifest.json").exists():
        h = read(raw / "manifest.json")
        require(
            resume and all(h[k] == v for k, v in metadata(local, solver, keep).items()),
            "wrong scan",
        )
    else:
        run(raw, solver, jobs, local, keep, resume=(resume and raw.exists()), other_build=other)
    # Never trust the producer summary. Re-read native FEM, Lua and logs and
    # reconstruct the energy checks before serializing any browser data.
    report = reviewed_case(raw, local, solver if backend == ENGINE["solver_sha256"] else None)
    require(report["solver_sha256"] == backend == sha(solver), "solver changed during case")
    view = local_view(raw, local)
    preserve(out / "period-view.json", view)
    html = render(PAGE.read_text(encoding="utf-8"), attachment(raw, view))
    preserve(out / "report.html", html)
    deliverables = [
        "request.json",
        "raw/manifest.json",
        "raw/report.json",
        "raw/curves.csv",
        "period-view.json",
        "report.html",
    ]
    preserve(out / "SHA256SUMS", "".join(f"{sha(out / n)}  {n}\n" for n in deliverables).encode())
    show(report)
    print("Open", (out / "report.html").resolve())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--input", type=Path, default=HERE / "request.json")
    p.add_argument("--solver", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--other-build", action="store_true")
    p.add_argument("--keep-all-answers", action="store_true")
    a = p.parse_args()
    execute(
        a.output.resolve(),
        a.solver.resolve(strict=True),
        read_request(a.input),
        jobs=a.jobs,
        resume=a.resume,
        keep=a.keep_all_answers,
        other=a.other_build,
    )
