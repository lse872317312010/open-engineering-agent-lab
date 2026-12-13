"""Produce a deterministic portable source kit without vendor or user files."""

import argparse
import hashlib
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
KIT = HERE / "junction.zip"
FILES = [
    "README.md",
    "requirements.txt",
    "heat.py",
    "history.py",
    "spice.py",
    "study.py",
    "audit.py",
    "backend.py",
    "local.py",
    "test_heat.py",
    "test_local.py",
    "test_audit.py",
    "examples/bridge.csv",
    "examples/bridge.json",
    "examples/six.csv",
    "examples/six.json",
    "contract.json",
    "trace-contract.json",
    "evidence/points.json",
    "evidence/registered/review.json",
]
SHARED = [
    "LICENSE",
    "research/licenses/SciPy-1.15.3.txt",
    "research/reviews/junction-thermal.md",
    "experiments/hu_replay/README.md",
    "experiments/hu_replay/fetch_waves.py",
    "experiments/hu_replay/evidence/index.json",
    "experiments/hu_replay/evidence/review.json",
]
START = """# OEAL · 结壳温升便携包

在解压目录运行。先验证文件，再用自己的环境安装依赖。

~~~sh
sha256sum --quiet -c SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
cd experiments/hu_junction
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest -v test_heat
python study.py pulse --us 50 --watts 1
python local.py solve --csv examples/six.csv --report my.json
python local.py verify --csv examples/six.csv --report my.json
~~~

下载网页中的功率 CSV 或使用随附的两份模板。将本地生成的 my.json 导入工作台。
详见 [实验目录](experiments/hu_junction/README.md)。完整复算用该目录下的便携包命令。
取数和首次获取 ngspice 时联网。轻量包包含测试源码，test_audit 和 test_local
中读取原始归档的测试需要完整仓库。没有打包用户文件、厂商 PDF 或第三方程序。
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bundle():
    items = {path: (REPO / path).read_bytes() for path in SHARED}
    items.update({"experiments/hu_junction/" + path: (HERE / path).read_bytes() for path in FILES})
    items["README.md"] = START.encode()
    items["SHA256SUMS"] = "".join(
        f"{sha(data)}  {key}\n" for key, data in sorted(items.items())
    ).encode()
    file = io.BytesIO()
    with ZipFile(file, "w") as z:
        for k, data in sorted(items.items()):
            z.writestr(ZipInfo(k), data, compress_type=ZIP_DEFLATED)
    return items, file.getvalue()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--package", action="store_true")
    args = cli.parse_args()
    expected, raw = bundle()
    if args.package:
        with KIT.open("xb") as handle:
            handle.write(raw)
    with ZipFile(KIT) as z:
        if sorted(expected) != sorted(z.namelist()) or any(
            z.read(k) != b for k, b in expected.items()
        ):
            raise ValueError("stale portable package")
    print("Verified", len(expected), "files", sha(KIT.read_bytes()))
