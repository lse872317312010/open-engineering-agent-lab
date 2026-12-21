"""Generate the linked clock, P9 slices and P7 transient response for the workbench.

This offline preparation uses the recorded switching energy. No field from a
different run is attached to a control sample. See compress_replay.py for the
independently recomputed, native electromagnetic solutions.
"""

import base64
import json
import zlib

import numpy as np
from prepare_motor import HERE, ROOT, field_map, require, sha, store
from replay_inputs import DT, N, pack, records
from scipy.interpolate import CubicSpline
from scipy.sparse import diags, load_npz
from scipy.sparse.linalg import factorized

P7 = ROOT / "outputs/workbench-results/p7-simulation-evidence/p7-stator-thermal"
MANIFEST = "26f0e9f8fe671f1a353bd95dca84edd09d2b4797f99e16493fc759db11f7d774"
THERMAL_MESH = "4716d784698ab08993ecdb87"
GATE_FIELDS = (
    "tail_q_a",
    "recovery_s",
    "edge_recovery_s",
    "pulse_pass",
    "recovery_pass",
    "joint_pass",
    "peak_phase_a",
    "phase_review_pass",
)


def cycle_spline(grid):
    # Match CyclePlant's independent seam checks and periodic closure.
    table = np.array(grid["samples"])[:, 3:].reshape(91, 3, 3, 6)
    seam = abs(table[0] - table[-1])
    require(seam[:, :, :3].max() <= 0.00015 and seam[:, :, 3].max() <= 0.008, "Map seam")
    table[0] = table[-1] = 0.5 * (table[0] + table[-1])
    return CubicSpline(np.arange(91), table, axis=0, bc_type="periodic")


def check_map(spline, zero, z, ids):
    d, q, th = z["id_a"], z["iq_a"], z["theta_rad"]
    require(abs(d).max() <= 0.6 and abs(q).max() <= 1.5, "Outside the current grid")
    vals = spline(np.degrees(th) % 90)
    i, j = (d >= 0).astype(int), (q >= 0).astype(int)
    fd, fq = (d / 0.6 + 1 - i)[:, None], (q / 1.5 + 1 - j)[:, None]
    k = np.arange(len(th))
    low = vals[k, i, j] + fq * (vals[k, i, j + 1] - vals[k, i, j])
    high = vals[k, i + 1, j] + fq * (vals[k, i + 1, j + 1] - vals[k, i + 1, j])
    current = low + fd * (high - low)
    angle = zero + 4 * th[1:]
    c, s = np.cos(angle), np.sin(angle)
    alpha, beta = z["edge_flux_alpha_wb"][ids], z["edge_flux_beta_wb"][ids]
    actual = np.stack(
        (
            alpha * c + beta * s,
            beta * c - alpha * s,
            z["edge_torque_nm"][ids],
            z["edge_br_t"][ids],
            z["edge_bt_t"][ids],
        ),
        axis=1,
    )
    error = abs(actual - current[1:, [0, 1, 3, 4, 5]]).max(axis=0)
    require(error.max() < 2e-12, ("P9 map mismatch", error))
    return error


def thermal_model():
    raw = (P7 / "manifest.json").read_bytes()
    require(sha(raw) == MANIFEST, "P7 manifest")
    digests = json.loads(raw)
    for name in [
        "summary.json",
        "mesh-2/stiffness.npz",
        "mesh-2/volume-inputs.npz",
        "mesh-2/operators.npz",
        "mesh-2/forward-base/base/field-snapshots.npz",
    ]:
        require(sha((P7 / name).read_bytes()) == digests[name], name)
    require(json.loads((P7 / "summary.json").read_bytes())["passed"], "P7 gate")
    root = P7 / "mesh-2"
    # The node order must match exactly for both shape-function sampling and rendering.
    mesh = json.loads((HERE / "data/embedded.json").read_bytes())[THERMAL_MESH]
    with np.load(root / "forward-base/base/field-snapshots.npz", allow_pickle=False) as z:
        for key, array in (("xy", z["points"].T), ("tri", z["triangles"].T)):
            raw = zlib.decompress(base64.b64decode(mesh[key], validate=True))
            dtype = "<f8" if key == "xy" else "<u4"
            require(np.array_equal(np.frombuffer(raw, dtype), array.ravel()), f"P7 mesh {key}")
    with np.load(root / "operators.npz", allow_pickle=False) as z:
        mass, out = z["mass"], z["boundary_out"]
    stiffness = load_npz(root / "stiffness.npz")
    volumes = load_npz(root / "volume-inputs.npz")
    # P7 uses lumped heat capacities and uniform gross winding deposition.
    wind = np.asarray(volumes[:, 1:].sum(axis=1)).ravel()
    expected = volumes @ np.r_[3.5e6, np.full(24, 2.5e6)]
    require(len(mass) == 14566 and np.allclose(expected, mass, rtol=1e-11, atol=1e-14), "P7 mass")
    require(abs(stiffness @ np.ones(len(mass)) - out).max() < 1e-11, "P7 Robin boundary")
    solve = factorized((diags(mass) + DT * stiffness).tocsc())
    # A separate initial-condition response. Iron is assumed at ambient.
    # The 25 °C / winding step is projected by nodal heat capacity.
    initial = wind * 2.5e6 / mass
    return solve, mass, out, wind / wind.sum(), initial


def evolve(model, initial, joules):
    solve, mass, out, wind, _ = model
    state = np.empty((N, len(mass)))
    state[0] = initial
    for k in range(1, N):
        state[k] = solve(mass * state[k - 1] + wind * joules[k])
    stored = state @ mass
    cooling = DT * np.cumsum(state[1:] @ out)
    imbalance = abs(np.cumsum(joules[1:]) - cooling - (stored[1:] - stored[0])).max()
    return state, float(imbalance)


def matched_edges(z):
    end, t = z["edge_end_s"], z["t_s"][1:]
    require(np.all(np.diff(end) > 0) and end[0] > 0, "Invalid dwell times")
    ix = np.searchsorted(end, t)
    require(ix.min() >= 1 and ix.max() < len(end), "Uncovered tick")
    ix -= abs(end[ix - 1] - t) < abs(end[ix] - t)
    require(abs(end[ix] - t).max() < 1e-13, "Missing dwell endpoint")
    for key in ["id_a", "iq_a", "theta_rad", "speed_rad_s"]:
        require(np.array_equal(z[key][1:], z["edge_" + key][ix]), key)
    return ix


def energy(z, ix, case):
    # Dwell power is held on the interval *ending* at each switch event.
    power = z["edge_copper_w"]
    require(np.all(power >= 0), "Invalid copper power")
    sums = np.cumsum(power * np.diff(np.r_[0, z["edge_end_s"]]))
    require(abs(sums[-1] - case["copper_energy_j"]) < 1e-14, "Copper energy")
    return np.r_[0, np.diff(np.r_[0, sums[ix]])]


def compress(states, tol):
    u, s, vt = np.linalg.svd(states, full_matrices=False)
    rank = int(np.count_nonzero(s > tol))
    return u[:, :rank] * s[:rank], vt[:rank]


def main():
    assets = {}
    model = thermal_model()
    impulse, _ = evolve(model, 0, np.eye(1, N, 1).ravel())
    decay, start_error = evolve(model, model[-1], np.zeros(N))
    # Compress the *solutions*, not the operators. Verify reconstruction on
    # every node and frame against a direct sparse solve for every experiment.
    _, basis = compress(impulse, 1e-10)
    cold_coef, cold = compress(decay, 1e-10)
    cold_error = float(abs(decay - cold_coef @ cold).max())
    require(cold_error < 1e-10 and start_error < 1e-8, "Initial thermal response")
    heat = dict(
        mesh=THERMAL_MESH,
        manifest=MANIFEST,
        data=store(assets, basis=basis, cold=cold, initial=cold_coef),
        rank=len(basis),
        initial_rank=len(cold),
        initial_error_k_per_k=cold_error,
        initial_energy_error_j_per_k=start_error,
    )
    runs = []
    with pack("motion") as archive:
        grid = field_map(archive)
        curve = cycle_spline(grid)
        config = json.loads(archive.read("experiments/hu_motion/contract.json"))
        setups = config["scenarios"]
        setups["midangle"] = json.loads(archive.read("experiments/hu_motion/bias-contract.json"))[
            "holdout"
        ]
        require(config["period_s"] == DT, "Control period")
        for index, case, z in records(archive):
            setup = setups[case["scenario"]]
            gate = {name: case[name] for name in GATE_FIELDS}
            require(
                gate["joint_pass"] == (gate["pulse_pass"] and gate["recovery_pass"]),
                "Unexpected joint criterion",
            )
            ix = matched_edges(z)
            errors = check_map(curve, grid["electrical_zero_rad"], z, ix)
            joules = energy(z, ix, case)
            rise, balance = evolve(model, 0, joules)
            coeff = rise @ basis.T
            residual = float(abs(rise - coeff @ basis).max())
            require(balance < 1e-13 and residual < 1e-12, ("Heat error", balance, residual))
            initial = setup["winding_c"]
            tw = np.r_[initial, z["edge_tw_c"][ix]]
            tc = np.r_[25.0, z["edge_tc_c"][ix]]
            temp = 25 + (initial - 25) * decay + rise
            data = store(
                assets,
                tw=tw,
                tc=tc,
                energy=joules,
                coeff=coeff,
                peak=rise.max(axis=1),
                tmax=temp.max(axis=1),
                tmin=temp.min(axis=1),
            )
            runs.append(
                dict(
                    trace=case["sha256"],
                    gate=gate,
                    data=data,
                    energy_error_j=balance,
                    map_error=errors.tolist(),
                    heat_error_k=residual,
                    min_c=float(temp.min()),
                    max_c=float(temp.max()),
                    max_k=float(rise.max()),
                )
            )
            if index % 10 == 0:
                print(index, "of 52", "thermal error / K", residual, "map", errors)
        record = dict(
            n=N,
            dt=DT,
            criteria={
                k: config[k]
                for k in (
                    "recovery_band_a",
                    "recovery_deadline_s",
                    "pulse_tail_relative",
                    "phase_peak_review_a",
                    "pre_ticks",
                    "pulse_ticks",
                    "recovery_ticks",
                )
            },
            cases=runs,
            setups=setups,
            thermal=heat,
            table=grid["sha256"],
            spline=store(assets, coefficients=curve.c),
            embedded=assets,
        )
    out = HERE / "data/replay.json"
    out.write_text(json.dumps(record, separators=(",", ":"), allow_nan=False), encoding="ascii")
    print(out, out.stat().st_size, heat)


if __name__ == "__main__":
    main()
