"""Portable pair reader with an exact two-wave example; no simulator or vendor files."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1]
KIT = ROOT / "terminal-pair.zip"
PROJECT = [
    "LICENSE",
    "research/licenses/SciPy-1.15.3.txt",
    "research/reviews/device-anchors.md",
    "research/reviews/junction-thermal.md",
    "experiments/hu_replay/fetch_waves.py",
    "experiments/hu_junction/README.md",
    "experiments/hu_junction/contract.json",
    "experiments/hu_junction/spice.py",
    "experiments/hu_junction/heat.py",
    "experiments/hu_junction/backend.py",
]
FILES = [
    "README.md",
    "requirements.txt",
    "acquisition.py",
    "archive.py",
    "bias.py",
    "characteristics.py",
    "dwell.py",
    "dwell_review.py",
    "fet_study.py",
    "fixture.py",
    "measure.py",
    "pair.py",
    "partition.py",
    "solve.py",
    "sweep.py",
    "test_fet.py",
    "test_dwell.py",
    "test_pair.py",
    "conditioning.json",
    "contract.json",
    "dialect.json",
    "dwell.json",
    "pair.json",
    "readout.json",
    "sweep.json",
    "threshold.json",
    "evidence/partition-refused.json",
    "evidence/preflight.json",
    "evidence/probes.json",
    "evidence/rejected.json",
    "evidence/review.json",
    "evidence/hold.json",
    "evidence/cells.csv",
    "evidence/hold-400.csv",
    "evidence/hold-800.csv",
    "evidence/partition/partition.json",
    "evidence/sweep/sweep.json",
    "evidence/dwell/dwell.json",
    "evidence/native/capture.json",
    "evidence/native/backend.json",
    "evidence/native/anchors.json",
    "evidence/native/r0.json",
    "evidence/native/r0/m0050_v150_r10_t5_50ps.npz",
    "evidence/native/r0/m0050_v150_r10_t5_12.5ps.npz",
]
START = """# 单管实验复算包

在解压目录使用 Python 3.12。安装依赖后，内置样例可以断网复核。

~~~sh
sha256sum --quiet -c SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r experiments/hu_fet/requirements.txt
sh starter.sh
~~~

脚本只使用内置的 50 mA、15 V、10 Ω、5 ns 两档记录。把新生成的 example.json
导入器件工作台。应当看到关断交点不完整、基线漂移、扣除基线后差额为负。
这些诊断必须保留。每次复算请使用一个新的输出名。

[说明与命令](experiments/hu_fet/README.md)包含自有成对 CSV 的完整输入约定。
其他工况用 pair.py export --fetch 按需取回已固定散列的两份 NPZ。
轻量包没有其余 160 份原始数据。完整离线数据测试需检出对应分支。
要从零运行全部电路，可在本包使用说明中的 fresh 命令。首次获取求解器和 TI
模型时需联网，或自行指定已核对版本的本地文件。未包含厂商模型或二进制。

[打开交互页面](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-device-anchors#experiment)
"""
RUN = """#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$(dirname "$0")/experiments/hu_fet"
key=m0050_v150_r10_t5
python -m unittest test_fet test_dwell
python pair.py export --key "$key" --out ../../example
for command in read verify
do
    python pair.py "$command" --key "$key" --coarse ../../example/coarse.csv \
        --fine ../../example/fine.csv --report ../../example.json
done
"""


def contents():
    items = {path: (BASE / path).read_bytes() for path in PROJECT}
    items.update({"experiments/hu_fet/" + path: (ROOT / path).read_bytes() for path in FILES})
    items.update({"START.md": START.encode(), "starter.sh": RUN.encode()})
    items["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(items.items())
    ).encode()
    return items


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--package", action="store_true")
    args = cli.parse_args()
    files = contents()
    if args.package:
        with ZipFile(KIT, "x") as archive:
            for key, value in sorted(files.items()):
                archive.writestr(ZipInfo(key), value, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(KIT) as archive:
        if sorted(archive.namelist()) != sorted(files) or any(
            archive.read(key) != value for key, value in files.items()
        ):
            raise ValueError("stale portable reader")
    print("verified", len(files), hashlib.sha256(KIT.read_bytes()).hexdigest())
