"""Compress validated native field solutions without regridding across the air gap.

POD is used only for delivery. Every triangle in every original solution is
checked in tesla after quantisation. Sparse corrections bound the vector error
near a small number of high-gradient elements. CPU replay uses the same curl.
"""

import argparse
import base64
import json
import zlib
from collections import defaultdict

import numpy as np
from prepare_motor import HERE, require, sha, store
from replay_inputs import WORK, N
from solve_replay import query

TOLERANCE_T = 0.0001


def packed(assets, **arrays):
    raw = {
        k: base64.b64encode(zlib.compress(arr.tobytes(order="C"), 6)).decode("ascii")
        for k, arr in arrays.items()
    }
    key = sha(json.dumps(raw, sort_keys=True).encode("ascii"))[:24]
    assets[key] = raw
    return key


def geometry(key, assets):
    raw = zlib.decompress((WORK / "meshes" / key).read_bytes())
    require(sha(raw) == key, "Native mesh hash")
    lines = raw.splitlines()
    n = int(lines[0])
    xy = np.loadtxt(lines[1 : n + 1])
    cells = np.loadtxt(lines[n + 2 :], dtype=int)
    require(cells.shape == (int(lines[n + 1]), 4) and xy.shape == (n, 2), "Mesh")
    tri = cells[:, :3]
    require(tri.min() >= 0 and tri.max() < n, "Node index")
    radial = np.linalg.norm(xy, axis=1)[tri]
    moving = (cells[:, 3] < 9) | (cells[:, 3] == 34)
    require(radial[moving].max() < 0.0272 and radial[~moving].min() > 0.0275, "Sliding band")
    sides = {}
    for i, j, k, region in cells:
        for p, q in ((i, j), (j, k), (k, i)):
            pair = (min(p, q), max(p, q))
            if pair in sides:
                sides[pair] = None if sides[pair] == region else -1
            else:
                sides[pair] = region
    edges = np.array([pair for pair, region in sides.items() if region is not None])
    token = store(assets, xy=xy, tri=tri, edges=edges)
    a, b, c = xy[tri].transpose(1, 0, 2)
    u, v = b - a, c - a
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    require(abs(det).min() > 1e-16, "Zero area element")

    def curl(az):
        val = az[:, tri[:, 0]]
        p, q = az[:, tri[:, 1]] - val, az[:, tri[:, 2]] - val
        return (u[:, 0] * q - v[:, 0] * p) / det, (u[:, 1] * q - v[:, 1] * p) / det

    return token, n, len(cells), curl


def basis_for(samples, rank, assets):
    mean = samples.mean(axis=0)
    samples -= mean
    _, s, vt = np.linalg.svd(samples, full_matrices=False)
    basis = vt[: min(rank, int(np.count_nonzero(s > 1e-13)))]
    # Higher modes have very small coefficients. Absorb their int16 scale
    # into each frame coefficient, leaving the inner loop multiply-add only.
    first, rest = basis[:16], basis[16:]
    factor = np.abs(rest).max(axis=1) / 32766
    quant = np.rint(rest / factor[:, None]).astype("<i2")
    head = first.astype("<f4")
    key = packed(assets, mean=mean.astype("<f8"), modesF32=head, modesI16=quant)
    decode = np.vstack((head, quant)).astype(float)
    encode = basis.copy()
    encode[16:] *= factor[:, None]
    return key, mean, encode, decode


def assemble(assets, group, datasets, mesh, rank):
    token, n, m, curl = geometry(mesh, assets)

    def gather(rows):
        return np.stack([datasets[run][offset : offset + n] for run, _, offset in rows])

    # Only the 720 training snapshots enter the SVD. Stream the rest in
    # chronological blocks so the full run does not require a second 2 GB array.
    ids = np.linspace(0, len(group) - 1, min(len(group), 720), dtype=int)
    key, mean, encoder, decoder = basis_for(gather(group[i] for i in ids), rank, assets)
    coeff = np.empty((len(group), len(encoder)), dtype="<f4")
    patches, errors, peaks, positions = [], [], [], []
    for j in range(0, len(group), 36):
        actual = gather(group[j : j + 36])
        bx, by = curl(actual)
        mag = np.hypot(bx, by)
        peaks.extend(mag.max(axis=1))
        positions.extend(mag.argmax(axis=1))
        actual -= mean
        batch = coeff[j : j + len(actual)]
        batch[:] = actual @ encoder.T
        dx, dy = curl(actual - batch.astype(float) @ decoder)
        for x, y in zip(dx, dy, strict=True):
            ii = np.flatnonzero(x * x + y * y > TOLERANCE_T**2)
            patch = np.column_stack([ii, x[ii], y[ii]]).astype("<f4")
            patches.append(patch)
            x[ii] -= patch[:, 1]
            y[ii] -= patch[:, 2]
            errors.append(np.sqrt(np.max(x * x + y * y)))
    require(max(errors) <= TOLERANCE_T * 1.00001 and np.isfinite(peaks).all(), "Delivery error")
    total = sum(len(p) for p in patches)
    print(
        mesh[:8],
        "frames",
        len(group),
        "rank",
        len(encoder),
        "corrections",
        total,
        "max vector error / T",
        max(errors),
        "max |B| / T",
        max(peaks),
        flush=True,
    )
    details = dict(
        id=token,
        hash=mesh,
        basis=key,
        rank=len(encoder),
        n=n,
        m=m,
        max_error_t=float(max(errors)),
        max_t=float(max(peaks)),
        fixes=total,
    )
    return details, coeff, patches, peaks, positions


def collect(spec, picked):
    sources, frames, groups, datasets = {}, {}, defaultdict(list), {}
    for run in sorted(spec["runs"], key=lambda r: r["index"]):
        i = run["index"]
        if picked and i not in picked:
            continue
        base = WORK / f"run-{i:02d}"
        meta = json.loads(base.with_suffix(".json").read_bytes())
        raw = base.with_suffix(".bin").read_bytes()
        require(sha(raw) == meta["sha256"] and meta["model"] == spec["model"], "Native results")
        require(meta["trace"] == run["digest"] and len(meta["frames"]) == N, "Trace alignment")
        datasets[i] = np.memmap(base.with_suffix(".bin"), mode="r", dtype="<f8")
        offset = 0
        for j, (point, f) in enumerate(zip(run["points"], meta["frames"], strict=True)):
            require(sha(query(spec["witnesses"][0]["lua"], point)) == f["input"], "Solver input")
            count = f["n"]
            require(sha(raw[8 * offset : 8 * (offset + count)]) == f["az"], "Frame digest")
            groups[f["mesh"]].append((i, j, offset))
            offset += count
        require(8 * offset == len(raw), "Frame count")
        sources[i] = meta
        frames[i] = [None] * N
    return sources, frames, groups, datasets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runs", type=int, nargs="+", help="Build an isolated preview of completed runs"
    )
    parser.add_argument("--rank", type=int, default=224)
    args = parser.parse_args()
    spec = json.loads((WORK / "requests.json").read_bytes())
    require(sha((WORK / "motor.fem").read_bytes()) == spec["model"], "Motor model")
    require(sorted(r["index"] for r in spec["runs"]) == list(range(52)), "Motion matrix")
    if args.runs:
        require(all(0 <= i < 52 for i in args.runs), "Unknown run")
    sources, frames, groups, datasets = collect(spec, args.runs)
    solvers = {x["solver"] for x in sources.values()}
    require(len(solvers) == 1, "Use one solver build")
    assets, meshes, runs = {}, [], {}
    for i, (mesh, group) in enumerate(sorted(groups.items())):
        info, coef, patch, peaks, pos = assemble(assets, group, datasets, mesh, args.rank)
        meshes.append(info)
        for row, (run, j, _) in enumerate(group):
            frames[run][j] = (i, coef[row], patch[row], peaks[row], pos[row])
    for run, seq in frames.items():
        meta = sources[run]
        offsets, coefs, patches = [], [], []
        ci, pi = 0, 0
        for (i, c, p, peak, where), src in zip(seq, meta["frames"], strict=True):
            offsets.append(
                (i, ci, pi, len(p), peak, where, src["torque_nm"], src["br_t"], src["bt_t"])
            )
            patches.append(p.ravel())
            coefs.append(c)
            ci += len(c)
            pi += p.size
        key = packed(
            assets,
            index=np.array(offsets, "<f8"),
            coefF32=np.concatenate(coefs),
            deltaF32=np.concatenate(patches),
        )
        runs[run] = dict(data=key, trace=meta["trace"], az=meta["sha256"])
    output = dict(
        solver=solvers.pop(), model=spec["model"], meshes=meshes, runs=runs, embedded=assets
    )
    dest = (WORK if args.runs else HERE / "data") / "replay-magnetic.json"
    temp = dest.with_suffix(".json.tmp")
    temp.write_text(json.dumps(output, allow_nan=False, separators=(",", ":")), encoding="ascii")
    temp.replace(dest)
    print(dest, dest.stat().st_size, "bytes", len(runs), "runs")


if __name__ == "__main__":
    main()
