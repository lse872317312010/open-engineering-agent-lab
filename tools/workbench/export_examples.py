"""Export the actual browser plots, their source rows and a portable chart gallery."""

import argparse
import csv
import hashlib
import io
import shutil
import struct
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

from browser_config import launch
from playwright.sync_api import sync_playwright
from verify_analysis import HTML, ROOT, export, navigate, ready, select
from verify_replay import layout as replay_layout
from verify_replay import ready as replay_ready

OUTPUT = ROOT / "outputs/workbench-analysis/examples"
PACKAGE = OUTPUT.parent / "OEAL-workbench.zip"

PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OEAL · 实验图集</title><style>
body{margin:auto;max-width:1240px;padding:22px;background:#f1f5f7;color:#18344a;
font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif}
header{padding:18px 0}h1{margin:5px 0}h2{margin:0;font-size:19px}
a{color:#006e66;text-decoration:underline;text-underline-offset:4px}
small{color:#4e6375}
article{background:white;padding:20px;border-radius:10px;border:1px solid #d6e2e8}
main{display:grid;gap:20px}img{margin:auto;width:100%;display:block;height:auto}
nav{display:flex;gap:18px;flex-wrap:wrap}section{display:flex;align-items:center;
flex-wrap:wrap;gap:12px;justify-content:space-between}
b{color:#007369;margin-right:12px}p{margin:6px 0 12px}
@media print{article{break-before:page;break-inside:avoid}nav,header{display:none}body{padding:0}}
video{display:block;width:100%;height:auto;max-height:78vh;margin:auto;background:#eef4f6}
</style><header><a href="workbench.html">打开交互工作台 ↗</a>
<h1>OEAL · 实验图集</h1>
<p>归档仿真与解析模型　·　点击查看原尺寸 SVG，PNG 为两倍尺寸。CSV 含采样或计算值。</p>
<p><a href="workbench.html#analysis/replay">进入电机联动回放 ↗</a></p>
<small>解压后直接打开。独立包包含联动回放、工作台预设和图集中用到的数据。完整专题报告、其余时序表和独立场图的其他帧需使用仓库中的本地缓存。仿真数据无法替代硬件测量。</small>
</header><main>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--videos", action="store_true", help="Include both exported replay MP4s")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    html = OUTPUT / "workbench.html"
    shutil.copyfile(HTML, html)
    files = [html]
    sections = []
    errors = []
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("requestfailed", lambda r: errors.append(r.url))
        page.goto(html.as_uri())

        def save(key, title, description, figure="labPlot", route=None):
            number = f"{len(sections) + 1:02}"
            base = number + "-" + key
            for kind in ("svg", "png", "csv"):
                raw = export(page, figure, kind)
                if kind == "svg":
                    root = ElementTree.fromstring(raw)
                    assert len(root.findall(".//{*}text")) >= 8
                    assert root.find("{*}metadata") is not None
                    size = (int(root.get("width")) * 2, int(root.get("height")) * 2)
                if kind == "png":
                    assert (
                        raw[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", raw[16:24]) == size
                    )
                if kind == "csv":
                    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
                    header = next(rows)
                    count = 0
                    for row in rows:
                        assert len(row) == len(header)
                        count += 1
                    assert count > 1
                path = OUTPUT / (base + "." + kind)
                path.write_bytes(raw)
                files.append(path)
            links = "".join(
                f'<a href="{base}.{kind}" download>{kind.upper()} ↓</a>'
                for kind in ("svg", "png", "csv")
            )
            if route:
                links = f'<a href="workbench.html#analysis/replay/{route}">打开此帧 ↗</a>' + links
            sections.append(
                f"<article><section><h2><b>{number}</b>{title}</h2>"
                f"<nav>{links}</nav></section><p>{description}</p>"
                f'<a href="{base}.svg"><img src="{base}.svg" alt="{title}"></a>'
                f"<small>数据表共 {count:,} 行</small></article>"
            )

        navigate(page, "overlay/step")
        page.check("#showDelta")
        ready(page)
        save(
            "current-step",
            "PI 与 Hu 的标称阶跃响应",
            "标称电感 0.8 mH。差值面板显示 Hu 及参考电流分别减去 PI 响应。",
        )
        page.uncheck("#showDelta")
        navigate(page, "overlay/loaded")
        for key, val in (("tStart", "0.002"), ("tEnd", "0.0036")):
            page.fill("#" + key, val)
            page.press("#" + key, "Tab")
            ready(page)
        save(
            "reverse",
            "带载反转的四种控制策略",
            "公开电机仿真，给定 0.8 A。放大指令撤回前后 2.0–3.6 ms 的控制采样。",
        )
        navigate(page, "bode/paper")
        save(
            "bode-open",
            "开环交越与相位裕量",
            "Hu 单、双指令开环解析重建。交越指标限定在本次解耦基准内。",
        )
        navigate(page, "bode/tone")
        save(
            "bode-sfra",
            "双轴注入的 q 轴跟踪频响",
            "正转 7000 r/min 下比较两档给定权重。仅标识八个相干频点，单个元素无法给出多变量裕量。",
        )
        navigate(page, "fft/tone")
        for key, val in (("fStart", "2325"), ("fEnd", "2675")):
            page.fill("#" + key, val)
            page.press("#" + key, "Tab")
            ready(page)
        save(
            "fft-tone",
            "2500 Hz 给定注入的单边峰值谱",
            "同一扫频工况，β = 1。截取 2325–2675 Hz 显示频带，"
            "图中 B 与 A 的幅值比对应上图曲线 A 的 2500 Hz 频点。",
        )
        navigate(page, "overlay/witness")
        save(
            "field-samples",
            "两次原生场解的取样位置",
            "锁轴采用场积分端点，反转采用开关沿时刻。保留两套原始时钟，竖线和标记表示取样点。",
        )
        navigate(page, "magnetic")
        save(
            "motor-field",
            "电机截面磁通密度",
            "Pyleecan SPMSM_001 模型。两次取样的时刻和机械角不同，采用相同色标并排展示。",
            "fieldPair",
        )
        navigate(page, "thermal")
        save(
            "temperature",
            "定子全阶与降阶温升",
            "环境温度 25 °C，t = 0.05 s，h = 20 W/(m²·K)。使用 µK 显示相对温升。",
            "fieldPair",
        )
        select(page, "view", "diff")
        save(
            "thermal-error",
            "定子温升的逐节点差值",
            "相同原始网格与时刻，FE 减去 ROM 33，色标以零为中心。",
            "field0",
        )
        navigate(page, "map")
        save(
            "baldor",
            "Baldor 电流平面上的 q 轴磁链",
            "567 个原始采样点，保留训练与留出划分。原始点表未提供温度。",
            "field0",
        )
        select(page, "mapMode", "motorPair")
        select(page, "mapQuantity", "torque")
        save(
            "torque",
            "两种机械角下的转矩磁图",
            "同一 SPMSM_001 模型在 0° 与 45° 的九个原始电流坐标。面片只连接相邻样本。",
            "fieldPair",
        )
        select(page, "sliceAxis", "angle")
        select(page, "sliceD", "0.6")
        select(page, "sliceQ", "1.5")
        save(
            "angle",
            "固定 d/q 电流下的转矩角度扫描",
            "0° 与 90° 采用各自的原始求解值。点表按 1° 机械角间距绘制。",
        )
        movies = []
        for key, title, route, description in (
            (
                "algorithm",
                "给定释放时的算法对比",
                "9-14-45-iq-mag-rise-torque-all-42-29-full",
                "相同初始正转工况。共用时间轴、磁通密度色标与铜耗附加温升色标。",
            ),
            (
                "condition",
                "正反转初始工况的运行对比",
                "14-30-45-speed-bx-absolute-lq-all-42-29-full",
                "Hu 边沿返回。两组初始绕组温度为 25 °C 与 65 °C，估算热场采用相同温标。",
            ),
            (
                "probe",
                "绕组区域的定点温升",
                "9-14-45-probeRise-mag-rise-torque-all-42-29-full~0.036,0.006",
                "锁定定子坐标 x = 36 mm、y = 6 mm，比较两组算法的铜耗附加温升。"
                "CSV 含该点的磁通密度模、分量、铜耗温升和估算温度。磁通密度重建误差不超过 0.1 mT。",
            ),
        ):
            page.goto(html.as_uri() + "#analysis/replay/" + route)
            replay_ready(page)
            replay_layout(page)
            save(key, title, description, "rBundle", route)
            if args.videos and key in {"algorithm", "condition"}:
                name = f"OEAL-{key}.mp4"
                shutil.copyfile(OUTPUT.parent / name, OUTPUT / name)
                files.append(OUTPUT / name)
                movies.append(
                    f"<article><section><h2>{title} · 逐帧播放</h2>"
                    f'<a href="workbench.html#analysis/replay/{route}">'
                    "打开联动工作台 ↗</a></section>"
                    f"<p>{description} 每帧 50 µs，共 285 帧。</p>"
                    f'<video controls preload="metadata" src="{name}"></video></article>'
                )
        gallery = OUTPUT / "index.html"
        gallery.write_text(PAGE + "".join([*movies, *sections]) + "</main></html>", encoding="utf8")
        files.append(gallery)
        page.goto(gallery.as_uri())
        page.wait_for_function(
            "()=>Array.from(document.images).every(im=>im.complete&&im.naturalWidth>0)"
        )
        assert page.locator("img").count() == len(sections)
        if movies:
            page.wait_for_function(
                "()=>Array.from(document.querySelectorAll('video')).every("
                "v=>v.videoWidth>0&&v.videoHeight>0&&v.duration>0)"
            )
        assert not errors, errors
        browser.close()
    digest = OUTPUT / "SHA256SUMS"
    digest.write_text(
        "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files),
        encoding="ascii",
        newline="\n",
    )
    with ZipFile(PACKAGE, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for f in [*files, digest]:
            archive.write(f, "OEAL/" + f.name)
    with ZipFile(PACKAGE) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == 3 * len(sections) + len(movies) + 3
    print(len(sections), "figures exported as SVG, PNG and CSV.", PACKAGE, PACKAGE.stat().st_size)


if __name__ == "__main__":
    main()
