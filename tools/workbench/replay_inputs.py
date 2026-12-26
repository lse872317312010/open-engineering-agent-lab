"""Extract the 52 synchronised controller records from pinned PR 118 evidence."""

import io
import json
import math
import subprocess
from zipfile import ZipFile

import numpy as np
from prepare_motor import PACKS, REVISION, ROOT, field_map, require, sha

from oeal.transforms import inverse_clarke, inverse_park

WORK = ROOT / "outputs" / "workbench-analysis" / "replay"
N = 285
DT = 50e-6
ORDER = (9, 14, 30, 51, 12, 35, 25, 39, 50, 49, 8, 15, 17, 22)


def pack(name):
    path, checksum = PACKS[name]
    content = subprocess.check_output(["git", "show", REVISION + ":" + path], cwd=ROOT)
    require(sha(content) == checksum, path)
    return ZipFile(io.BytesIO(content))


def records(archive):
    cases = json.loads(archive.read("expected/report.json"))["cases"]
    require(len(cases) == 52, "Unexpected motion matrix")
    for i, case in enumerate(cases):
        raw = archive.read("expected/" + case["trace"])
        require(sha(raw) == case["sha256"], case["trace"])
        with np.load(io.BytesIO(raw), allow_pickle=False) as trace:
            require(np.allclose(trace["t_s"], np.arange(N) * DT, rtol=0, atol=1e-15), "Clock")
            yield i, case, trace


def phases(zero, theta, d, q):
    return inverse_clarke(*inverse_park(d, q, zero + 4 * theta))


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    runs, witnesses = {}, []
    with pack("motion") as archive:
        grid = field_map(archive)
        zero = grid["electrical_zero_rad"]
        model = archive.read("native/motor.fem")
        require(sha(model) == grid["model_sha256"], "Motor model")
        (WORK / "motor.fem").write_bytes(model)
        for i, case, trace in records(archive):
            samples = zip(trace["theta_rad"], trace["id_a"], trace["iq_a"], strict=True)
            points = [[math.degrees(th), *phases(zero, th, d, q)] for th, d, q in samples]
            runs[i] = dict(index=i, digest=case["sha256"], points=points)
    for kind in PACKS:
        with pack(kind) as archive:
            witness = json.loads(archive.read("native/field-point.json"))
            require(archive.read("native/motor.fem") == model, kind)
            request = witness["request"]
            currents = phases(
                zero, math.radians(request["angle_deg"]), request["id_a"], request["iq_a"]
            )
            require(
                np.allclose(currents, witness["phase_currents_a"], rtol=0, atol=1e-14),
                "Phase convention",
            )
            witnesses.append(
                dict(
                    point=[request["angle_deg"], *witness["phase_currents_a"]],
                    lua=archive.read("native/query.lua").decode("ascii"),
                    solution=sha(archive.read("native/trial.ans")),
                )
            )
    order = [*ORDER, *(i for i in runs if i not in ORDER)]
    spec = dict(model=sha(model), witnesses=witnesses, runs=[runs[i] for i in order])
    (WORK / "requests.json").write_text(json.dumps(spec, allow_nan=False), encoding="ascii")
    print(
        len(runs),
        "runs,",
        len({tuple(p) for r in runs.values() for p in r["points"]}),
        "unique inputs",
    )


if __name__ == "__main__":
    main()
