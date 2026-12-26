"""Re-solve xFEMM at actual sampled (theta, id, iq), with restartable local cache.

Runs with standard-library Python on the solver host. Only solve requests from
replay_inputs.py with the exact pinned model and native reference inputs.
"""

import argparse
import array
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

NODES, ELEMENTS = 19715, 37930


def sha(b):
    return hashlib.sha256(b).hexdigest()


def query(template, point):
    angle, *currents = point
    if len(currents) != 3 or not all(map(math.isfinite, point)):
        raise ValueError(point)
    lines = template.splitlines(keepends=True)
    lines[1] = f'mi_modifyboundprop("bc_ag2",10,{22.5 + angle:.17g})\n'
    for i, current in enumerate(currents):
        lines[2 + i] = f'mi_modifycircprop("Circs{i}",1,{current:.17g})\n'
    return "".join(lines).encode("ascii")


def decode(raw, folder, meshes):
    lines = raw.split(b"[Solution]\n", 1)[1].splitlines()
    n = int(lines[0])
    m = int(lines[n + 1])
    nodes = [row.split(b"\t", 3) for row in lines[1 : n + 1]]
    geometry = b"\n".join(
        [
            lines[0],
            *(row[0] + b"\t" + row[1] for row in nodes),
            lines[n + 1],
            *lines[n + 2 : n + 2 + m],
        ]
    )
    mesh = sha(geometry)
    if not (meshes / mesh).exists():
        temp = folder / "mesh.tmp"
        temp.write_bytes(zlib.compress(geometry, 3))
        temp.replace(meshes / mesh)
    values = array.array("d", (float(row[2]) for row in nodes))
    if sys.byteorder != "little":
        values.byteswap()
    return mesh, values.tobytes()


def solve(folder, solver, lua, point, meshes):
    (folder / "query.lua").write_bytes(lua)
    answer = folder / "trial.ans"
    answer.unlink(missing_ok=True)
    log = subprocess.check_output(
        [solver, "--quiet", "--lua-script", "query.lua"],
        cwd=folder,
        stderr=subprocess.STDOUT,
        timeout=180,
    )
    (line,) = [line for line in log.splitlines() if line.startswith(b"OEAL ")]
    vals = [float(s) for s in line.split()[1:]]
    if (
        len(vals) != 12
        or not all(map(math.isfinite, vals))
        or vals[-1] != 1.0
        or abs(vals[9] - NODES) > 1000
        or abs(vals[10] - ELEMENTS) > 2000
        or any(abs(x - y) > 1e-12 for x, y in zip(vals[:3], point[1:], strict=True))
    ):
        raise ValueError(line)
    raw = answer.read_bytes()
    mesh, az = decode(raw, folder, meshes)
    # The reference is planar per metre. P7 uses a 50 mm stack and
    # AGE_FIELD_SCALE=100 for the xFEMM sliding-band harmonics.
    meta = dict(
        mesh=mesh,
        n=int(vals[9]),
        m=int(vals[10]),
        solution=sha(raw),
        az=sha(az),
        torque_nm=0.05 * vals[6],
        br_t=100 * vals[7],
        bt_t=100 * vals[8],
        flux_abc_wb=[0.05 * v for v in vals[3:6]],
    )
    return mesh, meta, az


def initialize(scratch, cache, solver, model, meshes, template):
    global workspace, records, binary, geometries, script
    workspace = scratch / str(os.getpid())
    workspace.mkdir(exist_ok=True)
    (workspace / "motor.fem").write_bytes(model)
    records, binary, geometries, script = cache, solver, meshes, template


def run_frame(point):
    lua = query(script, point)
    key = sha(lua)
    dest = records / key
    if not dest.exists():
        _, meta, az = solve(workspace, binary, lua, point, geometries)
        temp = workspace / "frame.tmp"
        temp.write_bytes(json.dumps(meta).encode("ascii") + b"\n" + az)
        temp.replace(dest)
    return key


def run(args, scratch):
    data, solver = args.data, args.solver.resolve()
    spec = json.loads((data / "requests.json").read_bytes())
    model = (data / "motor.fem").read_bytes()
    if sha(model) != spec["model"]:
        raise ValueError("Model hash mismatch")
    binary_hash = sha(solver.read_bytes())
    (scratch / "motor.fem").write_bytes(model)
    mesh = None
    meshes = args.scratch / "meshes"
    meshes.mkdir(exist_ok=True)
    (data / "meshes").mkdir(exist_ok=True)
    seen = set()
    for w in spec["witnesses"]:
        lua = w["lua"].encode("ascii")
        checked, meta, _ = solve(scratch, solver, lua, w["point"], meshes)
        if meta["solution"] != w["solution"] or (mesh and mesh != checked):
            raise ValueError(f"Native reference mismatch: {meta}")
        mesh = checked
        print("matched", meta["solution"], flush=True)
    template = spec["witnesses"][0]["lua"]
    cache = args.scratch / sha(("v2" + binary_hash + spec["model"] + template).encode())
    cache.mkdir(exist_ok=True)
    runs = spec["runs"]
    total = sum(len(r["points"]) for r in runs)
    done, start = 0, time.monotonic()
    print(f"Solving {total} frames with {args.jobs} workers. Solver {binary_hash}.", flush=True)
    with ProcessPoolExecutor(
        max_workers=args.jobs,
        initializer=initialize,
        initargs=(scratch, cache, solver, model, meshes, template),
    ) as pool:
        for run in runs:
            base = data / f"run-{run['index']:02d}"
            frames = []
            digest = hashlib.sha256()
            with base.with_suffix(".tmp").open("wb") as fd:
                for key in pool.map(run_frame, run["points"]):
                    header, az = (cache / key).read_bytes().split(b"\n", 1)
                    info = json.loads(header)
                    if len(az) != 8 * info["n"] or sha(az) != info["az"]:
                        raise ValueError(key)
                    geometry = info["mesh"]
                    if geometry not in seen:
                        packed = (meshes / geometry).read_bytes()
                        if sha(zlib.decompress(packed)) != geometry:
                            raise ValueError(geometry)
                        (data / "meshes" / geometry).write_bytes(packed)
                        seen.add(geometry)
                    frames.append(dict(input=key, **info))
                    digest.update(az)
                    fd.write(az)
                    done += 1
                    if done % 100 == 0:
                        print(
                            f"{done}/{total} ({time.monotonic() - start:.0f} s), "
                            f"{len(seen)} meshes",
                            flush=True,
                        )
            base.with_suffix(".tmp").replace(base.with_suffix(".bin"))
            manifest = dict(
                solver=binary_hash,
                model=spec["model"],
                mesh=mesh,
                trace=run["digest"],
                sha256=digest.hexdigest(),
                frames=frames,
            )
            base.with_suffix(".json").write_text(json.dumps(manifest), encoding="ascii")
            print(
                f"Finished {base.name} · {done}/{total} ({time.monotonic() - start:.0f} s)",
                flush=True,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    args.scratch.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.scratch) as local:
        run(args, Path(local))


if __name__ == "__main__":
    main()
