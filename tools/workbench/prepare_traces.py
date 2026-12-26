"""Classify archive clocks and embed the signals used by built-in overlay presets."""

import base64
import csv
import hashlib
import io
import json
import zlib
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "outputs/workbench-results"


def presets(catalog):
    entries = {e["key"]: e for e in catalog}
    ledger = entries["current-loop"]
    ordered = sorted(ledger["metrics"], key=lambda path: ledger["metrics"][path]["passed"])
    return {
        "tune": ["B1 · 初始与修复", [["current-loop", p, "iq_a"] for p in ordered]],
        "host": [
            "FMPy 与 Simulink · 对齐及延迟",
            [
                ["host-pulses", f"shared/{name}.csv", "iq_a"]
                for name in ["fmpy", "simulink", "fmpy-delayed", "simulink-delayed"]
            ],
        ],
        "delay": [
            "执行延迟 · P1",
            [
                ["p1-evidence", f"p1/{key}.csv", "iq_a"]
                for key in ("nominal", "one-cycle-delay", "parameter-mismatch")
            ],
        ],
        "thermal": [
            "环境温度 · 六节点热网络",
            [["msl-thermal", f"ambient-{t}-step-1.csv", "winding_c"] for t in (-10, 25)],
        ],
        "drive": [
            "电阻反馈与冻结 · 多速率",
            [
                ["p7-multirate", f"{key}/control.csv", "iq_a"]
                for key in ("feedback", "frozen-resistance")
            ],
        ],
        "ripple": [
            "旋转电机 · 正反转转矩",
            [["p7-rotation", f"{key}.csv", "torque_nm"] for key in ("forward", "reverse")],
        ],
        "rom": [
            "电热反馈 · FE 与 ROM",
            [
                [
                    "p7-simulation-evidence",
                    f"p7-temperature-feedback/forward-25C-{key}-control.csv",
                    "iq_a",
                ]
                for key in ("fe", "rom")
            ],
        ],
    }


def classify(t):
    dt = np.diff(t)
    if len(t) < 2 or not np.isfinite(t).all() or (dt < 0).any():
        raise ValueError("Invalid time axis")
    if (dt == 0).any():
        return "duplicate"
    if np.max(np.abs(dt / dt.mean() - 1)) > 1e-6:
        return "variable"
    return "uniform"


def main():
    catalog = json.loads((HERE / "catalog.json").read_text("utf8"))
    menu = presets(catalog)
    wanted = {
        group + "/" + file: column
        for _, records in menu.values()
        for group, file, column in records
    }
    embedded = {}
    clocks = {}
    for item in catalog:
        for path, head in item["series"]:
            if "time_s" not in head or "node_id" in head:
                continue
            key = item["key"] + "/" + path
            wrapper = (RESULTS / (key + ".js")).read_text("utf8")
            rows = json.loads(wrapper.removeprefix("document.currentScript.rows = ").rstrip(";\n"))
            stream = io.StringIO(rows)
            first = stream.readline().removeprefix("# ")
            if next(csv.reader([first])) != head:
                raise ValueError(key)
            cols = ["time_s"] + ([wanted[key]] if key in wanted else [])
            data = np.loadtxt(
                stream, delimiter=",", usecols=[head.index(c) for c in cols], ndmin=2
            ).T
            if not np.isfinite(data).all():
                raise ValueError(key)
            record = {"n": len(data[0]), "kind": classify(data[0])}
            if key in wanted:
                binary = data.astype("<f8").tobytes(order="C")
                token = hashlib.sha256(binary).hexdigest()[:24]
                embedded[token] = {
                    "values": base64.b64encode(zlib.compress(binary, 9)).decode("ascii")
                }
                record.update(field=wanted[key], data=token)
            clocks[key] = record
    if not set(wanted).issubset(clocks):
        raise ValueError("Missing preset signals")
    output = HERE / "data/traces.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(
        json.dumps(
            {"presets": menu, "clocks": clocks, "embedded": embedded},
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "utf8",
    )
    print(
        Counter(r["kind"] for r in clocks.values()),
        len(wanted),
        "preset curves",
        output.stat().st_size,
        "bytes",
    )


if __name__ == "__main__":
    main()
