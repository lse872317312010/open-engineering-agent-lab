"""Prepare same-origin, content-addressed versions of the OEAL analysis and replay.

Run: python tools/workbench/site/build.py
The input is the audited output of tools/build_workbench.py. No network, git
operations, API credentials, or absolute source paths in the generated app.
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import re
import zlib
from hashlib import sha256
from pathlib import Path

from report_page import report_bytes

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "outputs/workbench-site"
ASSETS = OUT / "assets"
LINKED = ASSETS / "linked"
DANGEROUS = re.compile(
    rb"(?i)([a-z]:[\\/]|/(?:home|Users)/|@gmail\.|ghp_|github_pat_|ssh-rsa|PRIVATE KEY|<script)"
)
WRITTEN: set[Path] = set()


def pack_json(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def save_blob(raw: bytes) -> dict:
    digest = sha256(raw).hexdigest()
    path = LINKED / (digest + ".bin")
    if path not in WRITTEN:
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
        WRITTEN.add(path)
    return dict(sha=digest, size=len(raw))


def pack_text(raw: bytes):
    encoded = zlib.compress(raw, 7)
    size = 5 * 1024 * 1024
    blocks = [save_blob(encoded[i : i + size]) for i in range(0, len(encoded), size)]
    return blocks[0] if len(blocks) == 1 else blocks


def pack_arrays(values):
    """Keep the existing deflated typed arrays byte-for-byte, no recomputation."""
    chunks = []
    columns = []
    for key, value in values.items():
        raw = base64.b64decode(value, validate=True)
        count = len(zlib.decompress(raw))
        width = (
            2 if key.endswith("I16") else 4 if key.endswith("F32") or key in ("tri", "edges") else 8
        )
        assert count % width == 0
        chunks.append(raw)
        columns.append([key, len(raw)])
    return {**save_blob(b"".join(chunks)), "columns": columns}


def prepare_data(d, source: Path, csv_limit: int):
    for key in ["guide", "prs", "branches", "closed"]:
        d.pop(key)
    assert len(d["replay"]["cases"]) == len(d["induction"]["runs"]) == 52
    assert d["replay"]["n"] == 285 and d["replay"]["dt"] == 0.00005
    assert sum(1 for e in d["catalog"] if e["template"]) == 41
    assert len(d["catalog"]) == 54
    assert sum(len(e["series"]) for e in d["catalog"]) == 681
    embedded = d["embedded"]
    fields = []
    for f in d["science"]["fields"]:
        if f["mesh"] not in embedded:
            continue
        if all(a in embedded for a in f["arrays"].values()):
            fields.append(f)
        elif f["times"]:
            last = len(f["times"]) - 1
            combined = {key: a + "/" + str(last) for key, a in f["arrays"].items()}
            if all(a in embedded for a in combined.values()):
                # An archived terminal snapshot is one actual instant, never an interpolated series.
                fields.append(
                    {
                        **f,
                        "arrays": combined,
                        "times": [f["times"][last]],
                        "label": f["label"] + " · 末帧",
                    }
                )
    d["science"]["fields"] = fields
    assert any(f["family"] == "stator" and f["model"] == "FE" for f in fields)
    d["embedded"] = {key: pack_arrays(arrays) for key, arrays in embedded.items()}

    clocks = d["traces"]["clocks"]
    root = source / "outputs/workbench-results"
    for e in d["catalog"]:
        key = e["key"]
        base = (root / key).resolve()
        assert base.is_relative_to(root.resolve())
        page = e.pop("html", None)
        if e["template"]:
            e["report"] = pack_text(report_bytes(base, page))
        e["totalCSV"] = len(e["series"])
        e["fileCount"] = len(e.pop("files"))
        e["csv"] = {}
        e["formats"] = {}
        records = []
        for path, header in e["series"]:
            f = (base / path).resolve()
            assert f.is_relative_to(base) and f.suffix == ".csv"
            records.append((f.stat().st_size, f, path, header))
        smallest = min(records)[1] if records else None
        for size, f, path, header in records:
            preset = clocks.get(key + "/" + path, {}).get("data") in embedded
            if csv_limit and size > csv_limit and not preset and f != smallest:
                continue
            raw = f.read_bytes()
            if DANGEROUS.search(raw):
                raise ValueError("Inspect data before publication: " + key + "/" + path)
            first = raw.split(b"\n", 1)[0].decode("utf-8-sig").strip().removeprefix("# ")
            columns = next(csv.reader([first]))
            if columns != header:
                if ["sample_index", *columns] == header:
                    e["formats"][path] = "indexed"
                elif (
                    key == "p1-evidence" and len(header) == len(columns) and float(columns[0]) == 0
                ):
                    e["formats"][path] = "headerless"
                else:
                    raise ValueError("Invalid CSV columns: " + key + "/" + path)
            e["csv"][path] = pack_text(raw)
        e["series"] = [[path, head] for path, head in e["series"] if path in e["csv"]]
        e["files"] = list(e["csv"])
    sources = {e["key"]: e["csv"] for e in d["catalog"]}
    for _, rows in d["traces"]["presets"].values():
        for key, fname, _ in rows:
            assert fname in sources[key]
    d["traces"]["clocks"] = {
        k: v for k, v in clocks.items() if k.split("/", 1)[1] in sources[k.split("/", 1)[0]]
    }
    raw = pack_json(d).encode()
    # Source links are ordinary repository-relative paths, never local disk or token URLs.
    if re.search(
        rb"(?i)([a-z]:\\\\|/(?:home|Users)/|@gmail\.|ghp_|github_pat_|ssh-rsa|PRIVATE KEY|<script)",
        raw,
    ):
        raise ValueError("Review the public manifest before publishing")
    print(
        "Embedded arrays",
        len(embedded),
        "fields",
        len(fields),
        "tables",
        sum(len(v) for v in sources.values()),
    )
    return pack_text(raw)


def cut(s, start, stop, replacement=""):
    a = s.index(start)
    b = s.index(stop, a + 1)
    return s[:a] + replacement + s[b:]


def change(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected workbench source: " + old[:60])
    return s.replace(old, new)


def script_body(s):
    # The Site publishes the analysis workspace. Branch review notes stay in the local tool.
    s = s[s.index("const $=") : s.rindex("function route(){")]
    s = cut(s, ", prs=D.prs", "const tag=", "\n")
    s = cut(s, "const titles=", "const modules=")
    s = cut(s, "const hints=", "function chart(){")
    s = cut(
        s,
        "const basePath =",
        "const related =",
        """
const csvText = (e, file) => OEALData.readText(e.csv[file])
const csvData = (e, file, text) =>
  OEALData.normalizeCSV(e.formats[file], e.series.find(r => r[0] === file)[1], text)
""",
    )
    s = change(s, "'可绘表 / 文件'", "'在线可绘表 / 归档表'")
    s = change(
        s,
        "e.series.filter(isChart).length + ' / ' + e.files.length",
        "e.series.filter(isChart).length + ' / ' + e.totalCSV",
    )
    s = cut(
        s,
        "  const docs = e.files",
        "  const gates =",
        """
  const report = (e.report
    ? '<button id="viewReport" class="report-open">查看专题报告</button>' : '') + (s.commit
    ? '<a class="button" target="_blank" rel="noopener" href="' +
      repo + 'tree/' + s.commit + '">查看来源版本 ↗</a>'
    : '')
""",
    )
    s = cut(
        s,
        """        '<a target="_blank" href="'""",
        "    )\n    .join(' ')",
        """
        tag(file + ' · ' + (gates[field] || '') + (ok ? '通过' : '未通过'), ok ? 'green' : 'red'),
""",
    )
    s = change(s, "e.files.length +\n    ' 个文件　·　'", "e.fileCount +\n    ' 个归档文件　·　'")
    s = change(s, " 张可绘数据表　·　", " 张在线可绘数据表　·　")
    s = change(
        s,
        "报告保留发布时的格式和结论，统一图表使用选定工件中的数据。",
        "在线图表使用归档中的原始记录。专题报告保留原有结论和图形，附件与工具包保存在本地归档。",
    )
    s = cut(
        s,
        """      : '<article><h2>结构化记录""",
        "  $('content').firstElementChild",
        """
      : '<article><h2>结构化记录</h2><p>此来源的可核对记录见上方指标与验证结果。</p></article>')
""",
    )
    s = change(
        s,
        '<a id="downloadTable" download>下载原始 CSV ↓</a>',
        '<button type="button" id="downloadTable" disabled>下载原始 CSV ↓</button>',
    )
    s = change(
        s,
        "  if (series.length) explore(e, series)",
        """  if (e.report) $('viewReport').onclick = () => showArchive(e)
  if (series.length) explore(e, series)""",
    )
    s = cut(
        s,
        "    $('downloadTable').href",
        "        if (!rows.length)",
        r"""
    const button = $('downloadTable')
    button.disabled = true
    view.textContent = '正在载入并校验数据…'
    const active = () => $('view') === view && series[+$('dataset').value][0] === file
    csvText(e, file).then(text => {
      if (!active()) return
      try {
        button.disabled = false
        button.onclick = () => downloadText(file.split('/').pop(), text, 'text/csv;charset=utf-8')
        const rows = csvData(e, file, text).trimEnd().split(/\r?\n/).slice(1)
""",
    )
    s = change(
        s,
        "    }\n    document.head.append(script)",
        """    }).catch(error => {
      if (!active()) return
      view.textContent = error.message
      const again = document.createElement('button')
      again.textContent = '重新加载'
      again.onclick = load
      view.append(again)
    })""",
    )
    s = cut(s, "  function getScript(", "  function modeLinks(")
    s = change(
        s,
        "getScript(asset(group.e, path) + '.js', 'rows')",
        "csvText(group.e, path).then(text => csvData(group.e, path, text))",
    )
    s = cut(
        s,
        "    const packed = embeddedField(id)",
        "    fieldStore.set(id, promise)",
        """
    const promise = OEALData.arrays(D.embedded[id])
""",
    )
    s = change(
        s,
        "    promise.catch(() => fieldStore.delete(id))",
        "    promise.catch(() => { if (fieldStore.get(id) === promise) fieldStore.delete(id) })",
    )
    s = change(
        s,
        "    $('heading').textContent = '实验对比与分析'",
        "    $('heading').textContent = mode === 'replay' ? '电机联动回放' : '实验对比与分析'",
    )
    s = change(
        s,
        "      '离线仿真与归档数据　·　' + sections.find((s) => s[0] === mode)[1]"
        " + '　·　来源、工况及单位随图导出'",
        """      mode === 'replay'
      ? 'SPMSM_001　·　52 组带载仿真　·　每组 285 帧　·　采样间隔 50 µs'
      : '仿真与归档数据　·　' + sections.find((s) => s[0] === mode)[1]
        + '　·　来源、工况及单位随图导出'""",
    )
    s = change(s, "离线重建的矢量误差", "压缩重建的矢量误差")
    assert "../outputs" not in s and "getScript(" not in s and "asset(e," not in s
    return s


def write_text(path, content):
    path.write_text(content, encoding="utf-8", newline="\n")


def build(source: Path, csv_limit: int):
    WRITTEN.clear()
    LINKED.mkdir(exist_ok=True, parents=True)
    html = (source / "reports/workbench.html").read_text("utf8")
    prefix, rest = html.split("const D=", 1)
    d, offset = json.JSONDecoder().raw_decode(rest)
    script = script_body(rest[offset:])
    index = prepare_data(d, source, csv_limit)
    write_text(
        ASSETS / "linked-analysis.css",
        prefix.split("<style>", 1)[1].split("</style>", 1)[0]
        + (HERE / "site.css").read_text("utf8"),
    )
    combined = (
        (HERE / "loader.js").read_text("utf8")
        + "\n\nfunction mountLab(D) {\n"
        + script
        + "\n"
        + (HERE / "route.js").read_text("utf8")
        + "\n}\n"
        + "const manifest = "
        + pack_json(index)
        + """
function initializeOEAL() {
  const start = document.getElementById('startup')
  const retry = document.getElementById('retry')
  retry.hidden = true
  start.textContent = '正在载入实验目录…'
  OEALData.readText(manifest).then(JSON.parse).then(mountLab).catch(err => {
    start.textContent = err.message
    retry.hidden = false
    retry.onclick = initializeOEAL
  })
}
initializeOEAL()
"""
    )
    write_text(ASSETS / "linked-analysis.js", combined)
    page = (HERE / "page.html").read_text("utf8")
    cssid = sha256((ASSETS / "linked-analysis.css").read_bytes()).hexdigest()[:14]
    jsid = sha256(combined.encode()).hexdigest()[:14]
    write_text(OUT / "workbench.html", page.replace("CSSID", cssid).replace("JSID", jsid))
    print("Catalog", index, "files", len(WRITTEN), "bytes", sum(p.stat().st_size for p in WRITTEN))
    stale = [p.name for p in LINKED.glob("*.bin") if p not in WRITTEN]
    if stale:
        raise ValueError("Stale data blocks in workbench-site: " + str(stale[:4]))
    paths = [
        OUT / "workbench.html",
        ASSETS / "linked-analysis.js",
        ASSETS / "linked-analysis.css",
        *WRITTEN,
    ]
    checksums = []
    for file in sorted(paths):
        digest = sha256(file.read_bytes()).hexdigest()
        if file.parent == LINKED and file.stem != digest:
            raise ValueError("Corrupt Site data block: " + file.name)
        checksums.append(f"{digest}  {file.relative_to(OUT).as_posix()}\n")
    write_text(OUT / "SHA256SUMS", "".join(checksums))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path, nargs="?", default=ROOT)
    cli.add_argument(
        "--csv-limit",
        type=int,
        default=0,
        help="Keep all analysis presets and at least one table per experiment. 0 = all.",
    )
    args = cli.parse_args()
    build(args.source.resolve(), args.csv_limit)
