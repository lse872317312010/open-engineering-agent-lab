"""Encode exact linked workbench frames into a local MP4 with Playwright and FFmpeg."""

import argparse
import base64
import shutil
import subprocess
from pathlib import Path

from browser_config import launch
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs/workbench-analysis"
VIEWS = {
    "algorithm": "9-14-0-iq-mag-rise-torque-all-42-29-full",
    "condition": "14-30-0-speed-bx-absolute-lq-all-42-29-full",
}

# No screen recording, frame dropping, morphing or interpolation. Ask the
# workbench's normal SVG exporter to render each controller sample in turn.
FRAME = """async k => {
  const slider = document.querySelector('#rTime')
  slider.value = k
  slider.dispatchEvent(new Event('input'))
  const panels = document.querySelectorAll('#rWavePlot, .r-panel')
  if (panels.length !== 7 || [...panels].some(p=>+p.dataset.frame !== k))
    throw Error('Stale panel at '+k)
  const plot=document.querySelector('#rBundle').exportData.snapshot()
  if (plot.nodeName !== 'svg') throw Error(plot.textContent)
  const uri=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(plot)],
                                         {type:'image/svg+xml'}))
  try {
    const img=new Image()
    img.src=uri
    await img.decode()
    const canvas=document.createElement('canvas')
    canvas.width=img.naturalWidth
    canvas.height=img.naturalHeight
    canvas.getContext('2d').drawImage(img,0,0)
    return canvas.toDataURL('image/png').split(',')[1]
  } finally {URL.revokeObjectURL(uri)}
}"""


def encoder():
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    from imageio_ffmpeg import get_ffmpeg_exe

    return get_ffmpeg_exe()


def write_movie(page, name, fps):
    executable = encoder()
    dest = OUTPUT / f"OEAL-{name}.mp4"
    temp = dest.with_suffix(".part.mp4")
    page.goto((ROOT / "reports/workbench.html").as_uri() + "#analysis/replay/" + VIEWS[name])
    page.wait_for_selector("#rBundle")
    total = int(page.locator("#rTime").get_attribute("max")) + 1
    assert total == 285
    args = [
        executable,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-framerate",
        str(fps),
        "-vcodec",
        "png",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-threads",
        "3",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=OEAL SPMSM_001 · " + name + " · 50 us per frame",
        str(temp),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as pipe:
        for k in range(total):
            raw = base64.b64decode(page.evaluate(FRAME, k), validate=True)
            if k == 45:
                (OUTPUT / f"OEAL-{name}.png").write_bytes(raw)
            pipe.stdin.write(raw)
            if k % 50 == 0:
                print(name, k + 1, "/", total, flush=True)
        pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("Movie encoding failed")
    progress = subprocess.check_output(
        [
            executable,
            "-loglevel",
            "error",
            "-xerror",
            "-i",
            str(temp),
            "-progress",
            "pipe:1",
            "-f",
            "null",
            "-",
        ]
    )
    assert int(progress.rsplit(b"frame=", 1)[1].splitlines()[0]) == total
    temp.replace(dest)
    print(dest, dest.stat().st_size, "bytes", total, "frames", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view", choices=VIEWS, help="Default: export both comparisons")
    parser.add_argument("--fps", type=int, default=12, choices=[5, 12, 24, 30])
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        for name in [args.view] if args.view else VIEWS:
            write_movie(page, name, args.fps)
        browser.close()


if __name__ == "__main__":
    main()
