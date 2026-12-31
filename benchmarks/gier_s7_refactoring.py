"""Gier companion S7 map refactoring: static source fidelity, not optimizer validation."""

import argparse
import hashlib
import io
import json
import math
import os
import secrets
import stat
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import gier_s8_s9_static_power as prior
from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (1468197, "b800aeefe0da281cc63fd9a284a44c21ccd2e43e393571c32f98d99a4c42e7f7")
DOI = "10.3390/en17236096"
COMPANION = "10.3390/en17194796"
MAPS = {
    "Id": ("d-axis current [A]", "Id_Peak", "A"),
    "Iq": ("q-axis current [A]", "Iq_Peak", "A"),
    "Efficiency": ("efficiency [%]", "Efficiency", "%"),
    "Total": ("total losses [W]", "Total_Loss", "W"),
    "CopperAC": ("copper losses AC [W]", "Stator_Copper_Loss_AC", "W"),
    "CopperDC": ("copper losses DC [W]", "Stator_Copper_Loss_DC", "W"),
    "Copper": ("copper losses total (AC+DC) [W]", "Stator_Copper_Loss", "W"),
    "IronStator": ("iron losses - stator [W]", "Iron_Loss_Stator", "W"),
    "IronRotor": ("iron losses - rotor [W]", "Iron_Loss_Rotor", "W"),
    "Magnet": ("magnet losses [W]", "Magnet_Loss", "W"),
}
PINS = {
    "benchmarks/gier_s8_s9_static_power.py":
        "95e01554dee31dabcc8c72ef62bc27c2cbadd74e1dfc018e60a6c94af34ec7e8",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(companion):
    for rel, digest in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed code identity differs")
    raw = prior.exact(companion, prior.ZIP)
    import openpyxl
    from scipy.io import loadmat

    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        b, b9 = z.read("File S7.xlsx"), z.read("File S9.mat")
    if (len(b), sha(b)) != SOURCE or (len(b9), sha(b9)) != prior.S9:
        raise ValueError("member identity differs")
    m = loadmat(io.BytesIO(b9), verify_compressed_data_integrity=True)
    units = {prior.scalar_unit(k): prior.scalar_unit(v) for k, v in m["Units"]}
    w = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
    n = np.arange(171, dtype=float) * 100
    t = np.r_[np.arange(86, dtype=float) * 2, 170.8]
    if set(w.sheetnames) != {"TrqMax", *MAPS}:
        raise ValueError("source workbook sheet inventory differs")
    rows = list(w["TrqMax"].values)
    if rows[2][1:3] != ("n [rpm]", "Tmax [Nm]") or len(rows) != 174:
        raise ValueError("source torque envelope headers/shape differ")
    if not np.array_equal(n, np.array([row[1] for row in rows[3:]], float)):
        raise ValueError("source speed axis differs")
    tm = np.array([row[2] for row in rows[3:]], float)
    g = {}
    for k, (label, name, unit) in MAPS.items():
        rows = list(w[k].values)
        if (
            len(rows) != 175
            or rows[1][1] != label
            or rows[2][3] != "torque [Nm]"
            or rows[4][1] != "speed [rpm]"
            or units[name] != unit
        ):
            raise ValueError("source headers or units differ")
        if not (
            np.array_equal(t, np.array(rows[3][3:90], float))
            and np.array_equal(n, np.array([row[2] for row in rows[4:]], float))
        ):
            raise ValueError("source grid axis differs")
        cells = [row[3:90] for row in rows[4:]]
        if any(len(row) != 87 or any(x is None for x in row) for row in cells):
            raise ValueError("source missing cells differ")
        g[k] = np.array(cells, float)
        if np.isinf(g[k]).any() or not np.isfinite(m[name]).all() or m[name].shape != (171, 50):
            raise ValueError("invalid or missing raw domain")
    if not np.array_equal(m["Speed"], np.broadcast_to(n[:, None], (171, 50))):
        raise ValueError("raw speed grid differs")
    if not np.isfinite(m["Shaft_Torque"]).all() or m["Shaft_Torque"].shape != (171, 50):
        raise ValueError("invalid raw torque domain")
    return n, t, tm, g, m


def crossing(x, q):
    """Return all physical adjacent segment witnesses, never sort or extrapolate."""
    if not math.isfinite(q) or not np.isfinite(x).all():
        raise ValueError("finite target and input required")
    return np.flatnonzero(((x[:-1] <= q) & (x[1:] >= q)) | ((x[:-1] >= q) & (x[1:] <= q)))


def metric(values):
    v = np.asarray(values, float)
    if not len(v) or not np.all(np.isfinite(v)):
        raise ValueError("empty or nonfinite metric")
    return dict(
        count=int(v.size), rms=float(np.sqrt(np.mean(v * v))), max_abs=float(np.max(np.abs(v)))
    )


def compare(n, t, tm, g, m):
    mask = t[None, :] <= tm[:, None]
    if any(not np.array_equal(np.isfinite(v), mask) for v in g.values()):
        raise ValueError("finite domain and stored torque envelope differ")
    raw_t = m["Shaft_Torque"]
    e = {k: [] for k in MAPS}
    counts = dict(no_crossing=0, multi_crossing=0, unique_nondegenerate=0, flat=0)
    multi_points = []
    for i, j in np.argwhere(mask):
        seg = crossing(raw_t[i], t[j])
        if len(seg) != 1:
            counts["multi_crossing" if len(seg) else "no_crossing"] += 1
            if len(seg) > 1:
                multi_points.append((float(n[i]), float(t[j])))
            continue
        k0 = seg[0]
        den = raw_t[i, k0 + 1] - raw_t[i, k0]
        if den == 0:
            counts["flat"] += 1
            continue
        counts["unique_nondegenerate"] += 1
        f = (t[j] - raw_t[i, k0]) / den
        for name, (_, raw_name, _) in MAPS.items():
            u = m[raw_name][i, k0]
            v = m[raw_name][i, k0 + 1]
            e[name].append(float(g[name][i, j] - (u + (v - u) * f)))
    p = n[:, None] * math.tau / 60 * t[None, :]
    den = p + g["Total"]
    valid = mask & (p > 0) & (den > 0)
    undefined = mask & (den == 0)
    zero_power = mask & (p == 0)
    residual = np.full(p.shape, np.nan)
    residual[valid] = g["Efficiency"][valid] - 100 * p[valid] / den[valid]
    i, j = np.unravel_index(np.nanargmax(abs(residual)), residual.shape)
    bracket = crossing(raw_t[i], t[j])
    if len(bracket) != 1:
        raise ValueError("worst witness not uniquely supported")
    k = bracket[0]
    torque_pair = raw_t[i, k : k + 2]
    alpha = float((t[j] - torque_pair[0]) / (torque_pair[1] - torque_pair[0]))
    loss_pair = m["Total_Loss"][i, k : k + 2]
    eta_pair = m["Efficiency"][i, k : k + 2]
    witness = dict(
        torque_bracket_Nm=torque_pair.tolist(),
        alpha=alpha,
        raw_efficiency_percent=eta_pair.tolist(),
        raw_loss_W=loss_pair.tolist(),
        interpolated_efficiency_percent=float(np.dot([1 - alpha, alpha], eta_pair)),
        interpolated_loss_W=float(np.dot([1 - alpha, alpha], loss_pair)),
    )
    rem = g["Total"] - g["Copper"] - g["IronStator"] - g["IronRotor"] - g["Magnet"]
    return dict(
        source_speed_rows=len(n),
        source_torque_columns=len(t),
        maps=len(MAPS),
        finite_cells_per_map=int(mask.sum()),
        missing_cells_per_map=int((~mask).sum()),
        source_domain_exact=True,
        raw_nonmonotonic_rows=int(np.any(np.diff(raw_t, axis=1) < 0, axis=1).sum()),
        raw_backwards_segments=int((np.diff(raw_t, axis=1) < 0).sum()),
        raw_row_max_torque_residual_Nm=metric(tm - raw_t.max(axis=1)),
        crossing_counts=counts,
        multiple_segments_zero_torque_only=all(q == 0 for _, q in multi_points),
        multiple_segments_speed_range_rpm=[
            min(n for n, _ in multi_points),
            max(n for n, _ in multi_points),
        ],
        raw_flat_zero_segments=int(((raw_t[:, :-1] == 0) & (raw_t[:, 1:] == 0)).sum()),
        adjacent_linear_residual={k: metric(v) for k, v in e.items()},
        source_headlines=dict(
            max_torque_Nm=float(tm.max()),
            max_envelope_shaft_power_W=float((tm * n * math.tau / 60).max()),
            max_efficiency_percent=float(np.nanmax(g["Efficiency"])),
            max_loss_W=float(np.nanmax(g["Total"])),
        ),
        efficiency_independent_ratio=dict(
            positive_power=metric(residual[valid]),
            above_pp={str(k): int((abs(residual[valid]) > k).sum()) for k in (1, 5, 10)},
            zero_power_count=int(zero_power.sum()),
            zero_power_nonzero_source_efficiency_count=int(
                (zero_power & (g["Efficiency"] != 0)).sum()
            ),
            denominator_zero_count=int(undefined.sum()),
            nonpositive_nonzero_denominator_count=int((mask & (den < 0)).sum()),
            worst_bracket=witness,
            worst=dict(
                speed_rpm=float(n[i]),
                torque_Nm=float(t[j]),
                loss_W=float(g["Total"][i, j]),
                source_percent=float(g["Efficiency"][i, j]),
                ratio_percent=float(100 * p[i, j] / den[i, j]),
                signed_residual_pp=float(residual[i, j]),
            ),
        ),
        copper_AC_DC_sum_residual_W=metric((g["Copper"] - g["CopperAC"] - g["CopperDC"])[mask]),
        other_unseparated_loss_remainder_W=dict(
            min=float(np.nanmin(rem)), max=float(np.nanmax(rem))
        ),
        raw_sheet_and_refactored_same_simulation_not_independent=True,
        source_optimizer_recovered=False,
        author_interpolation_policy_verified=False,
        dynamic_or_hardware_acceptance=False,
        original_optimization_acceptance=False,
    )


def replay(companion):
    return dict(
        doi=DOI,
        companion_doi=COMPANION,
        source_vor_indexed_only=True,
        source_pins={"companion_zip": prior.ZIP, "s7": SOURCE, "s9": prior.S9},
        runtime_pins=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        **compare(*load(companion)),
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--companion", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    if path == a.companion.resolve() or (path.exists() and path.samefile(a.companion)):
        raise ValueError("source output alias")
    with atom.output_directory(path) as fd:
        raw = (
            json.dumps(replay(a.companion), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".gier-s7-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
