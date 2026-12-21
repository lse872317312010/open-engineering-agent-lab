"""Convert archived reports to an isolated, self-contained read-only view."""

import base64
import json
import re
from pathlib import Path

GUARD = r"""<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none';
form-action 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline';
img-src data: blob:; font-src data:">
<style>
a[href]:not([href^="#"]){cursor:default!important;text-decoration:none!important}
a[href]:not([href^="#"]):not(:has(img)){opacity:.7}
body{overflow-wrap:anywhere}
</style><script>
(function(){
  const disable = function(e) {
    const a = e.target.closest && e.target.closest('a');
    if (!a || (a.getAttribute('href') || '').startsWith('#')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  };
  document.addEventListener('click',disable,true);
  document.addEventListener('auxclick',disable,true);
  document.addEventListener('DOMContentLoaded', function(){
    document.querySelectorAll('a:not([href^="#"])').forEach(function(el) {
      el.removeAttribute('href');
      el.setAttribute('aria-disabled','true');
      el.setAttribute('title','归档附件。请在工作台的实验详情中查看在线数据表。');
      if(!el.querySelector('img') && !el.id) el.hidden=true;
    });
  });
})();
</script>"""


def image_uri(f, parent):
    if not f.resolve().is_relative_to(parent.resolve()):
        raise ValueError(f)
    mime = {".png": "image/png", ".svg": "image/svg+xml"}[f.suffix]
    return "data:" + mime + ";base64," + base64.b64encode(f.read_bytes()).decode("ascii")


def report_bytes(folder: Path, name: str):
    f = folder / name
    assert f.resolve().is_relative_to(folder.resolve())
    text = f.read_text("utf-8-sig")
    text = text.replace(
        "/home/runner/work/open-engineering-agent-lab/open-engineering-agent-lab/", "./"
    )
    text = text.replace("/home/runner/work/", "./").replace("/home/runner/", "./")
    if re.search(
        r"(?i)([a-z]:\\\\|/Users/|/home/|@gmail\.|ghp_|github_pat_|ssh-rsa|PRIVATE KEY|file://|localhost|127\.0\.0\.1)",
        text,
    ):
        raise ValueError("Review report " + folder.name)
    extra = ""
    if """src="plots/'+n+'.png""" in text:
        images = {p.stem: image_uri(p, folder) for p in (f.parent / "plots").glob("*.png")}
        assert images
        extra = (
            "<script>const oealImages=" + json.dumps(images, separators=(",", ":")) + "</script>"
        )
        text = text.replace("""src="plots/'+n+'.png""", """src="'+oealImages[n]+'""")
    text = (
        re.sub(
            r'(?i)<img\b[^>]*?src="refined/ur5e-model\.png"[^>]*>',
            "<p>这份归档未附 UR5e 模型图片。模型图可在「P6 · 开放模型」报告中查看。</p>",
            text,
        )
        if folder.name == "p6-dashboard"
        else text
    )

    def embed(match):
        data = image_uri(f.parent / match[1], folder)
        return 'src="' + data + '"'

    text = re.sub(r"""(?i)\bsrc=["']([a-z0-9._/-]+\.(?:png|svg))["']""", embed, text)
    if re.search(r"""(?i)\bsrc=["'](?!data:|['"]\+oealImages|blob:)""", text):
        raise ValueError("Unresolved image in " + folder.name)
    if re.search(r"(?i)<head(?:\s[^>]*)?>", text):
        text = re.sub(r"(?i)<head(?:\s[^>]*)?>", lambda m: m[0] + GUARD + extra, text, count=1)
    else:
        m = re.match(r"(?i)\s*<!doctype html>\s*(?:<html[^>]*>)?", text)
        loc = m.end() if m else 0
        text = text[:loc] + GUARD + extra + text[loc:]
    return text.encode("utf8")
