"""Re-read the dual-sampling evidence without importing the capture runner."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

PLANTS = {
    "paper_500": (500, 4, 4000, 400, .64, .0055, .142),
    "paper_2000": (2000, 4, 4000, 400, .64, .0055, .142),
    "48v_forward": (7000, 10, 100000, 48, .30, .0008, .003),
    "48v_reverse": (-7000, 10, 100000, 48, .30, .0008, .003),
}
ARMS = {"clean": 0, "shift": 0, "shift_with_drop": .05}
FIELDS = ("i_start", "i_end", "i_mean", "theta_delta", "u_cmd", "u_edge", "u_terminal")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit_raw(data, events, model, path):
    rpm, pairs, rate, bus, resistance, inductance, flux = model
    n = rate // 10
    half = .5 / rate
    require(data.shape == (n, 2, 7) and np.isfinite(data).all(), "bad aperture rows")
    require(events.shape == (n, 2, 4, 4) and np.isfinite(events).all(), "bad edge rows")
    dt = events[..., 0]
    gate = events[..., 1:]
    require((dt >= 0).all() and ((gate == 0) | (gate == 1)).all(), "bad gate interval")
    require(np.max(abs(dt.sum(axis=2) - half)) < 1e-15, "capture time does not close")
    states = gate[..., 0] - (gate[..., 1] + gate[..., 2]) / 2
    states = (states + .5j * np.sqrt(3) * (gate[..., 1] - gate[..., 2])) * (2 / 3) * bus
    direct = (dt * states).sum(axis=2) / half
    x = data.reshape(-1, 7)
    require(np.array_equal(x[:-1, 1], x[1:, 0]), "missing or discontinuous current")
    starts = .02 + np.arange(2*n) * half
    omega = np.pi * rpm * pairs / 30
    z = np.exp(1j * omega * (starts + half)) - np.exp(1j * omega * starts)
    require(np.max(abs(z - x[:, 3])) < 1e-11, "incorrect angular epoch")
    max_capture = np.max(abs(direct.flatten() - x[:, 5]))
    max_path = np.max(abs(direct.flatten() - path * x[:, 2] - x[:, 6]))
    independent_kvl = resistance * x[:, 2] + (
        inductance * (x[:, 1] - x[:, 0]) + flux * z
    ) / half
    max_kvl = np.max(abs(independent_kvl - x[:, 6]))
    require(max_capture < 1e-9, "edge ledger does not match capture")
    require(max_path < 1e-9, "terminal receipt does not match independent path")
    require(max_kvl < 1e-7, "winding integral does not satisfy KVL")
    return {"edge_v": float(max_capture), "path_v": float(max_path), "kvl_v": float(max_kvl)}


def replay_fit(raw, rate, dual, dense, channel, rank):
    half = .5 / rate
    sample = raw.reshape(-1, 7) if dual else np.column_stack((
        raw[:, 0, 0], raw[:, 1, 1], raw[:, :, 2].mean(axis=1), raw[:, :, 3].sum(axis=1),
        raw[:, :, 4:].mean(axis=1),
    ))
    dt = half if dual else 2*half
    start, end, avg, angle = sample[:, :4].T
    phy = np.column_stack((avg if dense else .5*(start + end), (end-start)/dt, angle/dt))
    # Use a different QR route, and skip parameter comparison for rank-deficient designs.
    x = np.vstack((phy.real, phy.imag))
    y = np.r_[sample[:, channel].real, sample[:, channel].imag]
    q, r = np.linalg.qr(x, mode="reduced")
    if rank < 3:
        return None
    require(np.linalg.matrix_rank(r) == 3, "claimed rank not reproduced")
    return np.linalg.solve(r, q.T @ y)


def audit(root):
    summary = json.loads((root / "summary.json").read_text())
    require(tuple(summary["columns"]) == FIELDS, "unexpected columns")
    cases = summary["cases"]
    expected = set()
    reports = {}
    negative_controls = 0
    for model, amp in itertools.product(PLANTS, (0., .5)):
        clean = None
        for arm, path in ARMS.items():
            key = f"{model}_{amp}_{arm}"
            expected.add(key)
            declared = cases[key]
            file = root / f"{key}.npz"
            require(declared["raw_file"] == file.name, "raw file mismatch")
            with np.load(file, allow_pickle=False) as source:
                raw, events = source["aperture_data"], source["gate_intervals"]
            report = audit_raw(raw, events, PLANTS[model], path)
            if clean is None:
                clean = raw[:, :, 5].copy()
            move = raw[:, :, 5] - clean
            full = np.max(abs(move.mean(axis=1)))
            half_rms = np.sqrt(np.mean(abs(move)**2))
            require(full <= 1e-8 and (not amp or arm == "clean" or half_rms > .05),
                    "pulse-width shift does not meet the frozen gate")
            for dual, dense, ch in itertools.product((False, True), (False, True), (4, 5, 6)):
                name = f"{'half' if dual else 'full'}_{'dense' if dense else 'trap'}_{FIELDS[ch]}"
                entry = declared["fits"][name]
                est = replay_fit(raw, PLANTS[model][2], dual, dense, ch, entry["rank"])
                if est is not None:
                    require(np.max(abs(est - np.array(entry["fit"]))) < 1e-7,
                            f"fit differs: {key} {name}")
                if amp and dense and ch in (5, 6):
                    target = np.array(PLANTS[model][4:])
                    if ch == 5:
                        target[0] += path
                    require(est is not None and np.max(abs(est / target - 1)) <= .0005,
                            f"mechanism accuracy failed: {key} {name}")
            if model == "48v_reverse" and amp == .5 and arm == "shift_with_drop":
                for column in (0, 3, 5, 6):
                    altered = raw.copy()
                    altered[1, 1, column] += .1
                    try:
                        audit_raw(altered, events, PLANTS[model], path)
                    except ValueError:
                        negative_controls += 1
                    else:
                        raise ValueError(f"mutated aperture column {column} escaped")
            reports[key] = report | {"sha256": hashlib.sha256(file.read_bytes()).hexdigest()}
    require(set(cases) == expected, "unexpected matrix coverage")
    require(negative_controls == 4, "missing negative controls")
    require(summary["passed"] and not summary["failures"], "producer reports failures")
    return {"passed": True, "cases": reports, "negative_controls": negative_controls}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    root = parser.parse_args().output
    result = audit(root)
    (root / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Independently audited {len(result['cases'])} cases; 4 mutations rejected")


if __name__ == "__main__":
    main()
