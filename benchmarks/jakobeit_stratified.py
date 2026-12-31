"""Frozen source DESSCA strata, deterministic conditional fixed-reference actor comparison."""

import argparse
import io
import json
import math
import os
import platform
import secrets
import stat
from contextlib import contextmanager
from pathlib import Path

from benchmarks import frontier_jakobeit_mrl as source

MODES = ("mrl", "rl_am", "mrl_zero_context", "mrl_paper_order")

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_jakobeit_mrl.py":
        "4677f34c6d781146b0986df673d4f0c4e6cf942391d814fe034a64075dd65ebe",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py":
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py":
        "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}


def check_code():
    from oeal import algorithm_model, ir, paper_source, transforms
    from oeal.models import pmsm

    modules = (source, pmsm, transforms, algorithm_model, paper_source, ir)
    for name, module in zip(PINS, modules, strict=True):
        path = ROOT / name
        if (Path(module.__file__).resolve() != path or path.resolve() != path
                or source.sha(path.read_bytes()) != PINS[name]):
            raise ValueError("reviewed dependency differs: " + name)
    return source.sha(Path(__file__).read_bytes())


def checked_output(path, source_root, verify_only):
    path = Path(path).absolute()
    root = Path(source_root).resolve()
    if (".." in path.parts or path.parent.resolve() != path.parent or not path.parent.is_dir()
            or path.is_symlink() or path.is_relative_to(root)):
        raise ValueError("invalid or source-local output path")
    if verify_only:
        if not path.is_file() or path.resolve() != path:
            raise ValueError("verify-only requires existing regular result")
    elif path.exists():
        raise ValueError("fresh output path required")
    return path


@contextmanager
def output_directory(path):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parent.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield fd
    finally:
        os.close(fd)


def same_parent(path, fd):
    with output_directory(path) as check:
        a, b = os.fstat(fd), os.fstat(check)
        if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
            raise ValueError("output parent changed")


def write_stage(fd, raw):
    with os.fdopen(fd, "wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("partial result write")
        stream.flush()
        os.fsync(stream.fileno())


def publish(path, source_root, verify_only):
    with output_directory(path) as fd:
        # Anchor the output directory before the potentially long replay.
        result = replay(source_root)
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        checked_output(path, source_root, verify_only)
        same_parent(path, fd)
        if verify_only:
            item = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
            with os.fdopen(item, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode) or stream.read() != raw:
                    raise ValueError("existing result differs from exact bounded replay")
            return
        tmp = ".jakobeit-stage-" + secrets.token_hex(16)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        stage = os.open(tmp, flags, 0o600, dir_fd=fd)
        try:
            write_stage(stage, raw)
            # Recheck after staging; link never replaces an existing final file.
            checked_output(path, source_root, False)
            same_parent(path, fd)
            os.link(tmp, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def paired_counts(records):
    lookup = {(r["motor"], r["source_index"], r["mode"]): r for r in records}
    if len(lookup) != len(records):
        raise ValueError("duplicate paired record")
    anchor = [r for r in records if r["mode"] == "mrl"]
    result = {}
    for mode in MODES[1:]:
        pairs = [(a, lookup[a["motor"], a["source_index"], mode]) for a in anchor]
        result[mode] = dict(
            pairs=len(pairs),
            reward_better=sum(a["reward_fixed50"] > b["reward_fixed50"] for a, b in pairs),
            reward_worse=sum(a["reward_fixed50"] < b["reward_fixed50"] for a, b in pairs),
            reward_equal=sum(a["reward_fixed50"] == b["reward_fixed50"] for a, b in pairs),
            mrl_complete_other_stop=sum(a["stop"] is None and b["stop"] is not None
                                        for a, b in pairs),
            mrl_stop_other_complete=sum(a["stop"] is not None and b["stop"] is None
                                        for a, b in pairs),
            both_complete=sum(a["stop"] is None and b["stop"] is None for a, b in pairs),
            both_stop=sum(a["stop"] is not None and b["stop"] is not None for a, b in pairs),
        )
    return result


def select_strata(initial):
    """16 cells: sign and magnitude of speed, initial-current and reference norm."""
    import numpy as np

    if (
        initial.shape != (20000, 5)
        or not np.all(np.isfinite(initial))
        or np.max(np.abs(initial)) > 1
        or np.max(np.sum(initial[:, :2] ** 2, axis=1)) > 1
        or np.max(np.sum(initial[:, 3:] ** 2, axis=1)) > 1
        or np.max(initial[:, 3]) > 0
    ):
        raise ValueError("invalid exact source initial domain")
    groups = {}
    for k, (id_, iq, w, rd, rq) in enumerate(initial):
        if k < 4:
            continue  # disjoint from prior actual replay
        key = (int(w >= 0), int(abs(w) >= .5),
               int(id_**2 + iq**2 >= .5), int(rd**2 + rq**2 >= .5))
        groups.setdefault(key, []).append(k)
    if len(groups) != 16:
        raise ValueError("empty predeclared source stratum")
    # Deterministic middle source index per cell, no observer or actor outcomes involved.
    return [(list(key), len(v), v[len(v) // 2]) for key, v in sorted(groups.items())]


def replay(root):
    runner_sha = check_code()
    raw = source.source_bytes(root)
    import numpy as np
    import openpyxl

    rows = source.xlsx(raw["MotorDB/Test.xlsx"], source.MOTOR_FIELDS, 50)
    ode = source.xlsx(raw["MotorDB/ODETest.xlsx"], [f"p{i}" for i in range(1, 8)], 50)
    saved = source.xlsx(raw[source.MRL + "Contexts/TestContexts.xlsx"],
                        [f"context{i}" for i in range(8)], 50)
    if np.max(np.abs(saved)) > 1:
        raise ValueError("saved contexts out of domain")
    coef_error = float(np.max(np.abs(np.array([source.coeff(row) for row in rows]) - ode)))
    if coef_error > 1e-8:
        raise ValueError("source equation coefficients differ")
    initial = np.load(io.BytesIO(raw["Save/DESSCA_Samples/test_routine_samples.npy"]),
                      allow_pickle=False)
    strata = select_strata(initial)
    meta = source.tensor_archive(raw[source.MRL + "actor.pt"], (16, 100, 100, 2))
    am = source.tensor_archive(raw[source.AM + "actor.pt"], (8, 100, 100, 2))
    records = []
    max_actor = max_step = 0.0
    for index, (row, context) in enumerate(zip(rows, saved, strict=True)):
        for key, _, sample in strata:
            for mode in MODES:
                id_, iq, w, rd, rq = map(float, initial[sample])
                id_, iq = id_ / 1.5, iq / 1.5
                angle = reward = 0.0
                peak = id_**2 + iq**2
                errors = []
                stop = None
                if peak > 1:
                    stop = "initial_current_circle"
                for k in range(50 if stop is None else 0):
                    x = source.obs(id_, iq, w, rd, rq, angle,
                                   "paper_order" if mode == "mrl_paper_order" else "repo")
                    weights = am if mode == "rl_am" else meta
                    if mode != "rl_am":
                        x.extend(np.zeros(8) if mode == "mrl_zero_context" else context)
                    a = np.tanh(source.network(x, weights))
                    if not np.all(np.isfinite(a)) or np.max(np.abs(a)) > 1:
                        stop = "actor_out_of_domain"
                        break
                    if k == 0:
                        b = np.tanh(source.scalar_network(np.asarray(x, dtype="f4"), weights))
                        max_actor = max(max_actor, float(np.max(np.abs(a - b))))
                    native = source.native_next(row, id_, iq, w, *map(float, a), angle)
                    ref = source.next_normalized(row, id_, iq, w, *map(float, a), angle)
                    max_step = max(max_step, max(abs(float(v) - float(z))
                                                 for v, z in zip(native, ref, strict=True)))
                    id_, iq = native
                    if not math.isfinite(id_) or not math.isfinite(iq):
                        stop = "nonfinite_state"
                        break
                    angle += float(row[3] * row[7]) * w * source.TS
                    norm = id_**2 + iq**2
                    peak = max(peak, norm)
                    errors.append(abs(rd - id_) + abs(rq - iq))
                    if norm > 1:
                        reward += (1 - norm) * .1 / 16
                        stop = "current_circle"
                        break
                    reward += (1 - errors[-1] / 4) * .1
                records.append(dict(motor=index, stratum=key, source_index=int(sample),
                                    mode=mode, ticks=len(errors), stop=stop, peak_norm2=peak,
                                    mean_l1=float(np.mean(errors)) if errors else None,
                                    reward_fixed50=reward / 50))
    if max_actor > 1e-5 or max_step > 1e-10:
        raise ValueError("independent actor/native recurrence difference")
    summary = {}
    for mode in MODES:
        r = [v for v in records if v["mode"] == mode]
        summary[mode] = dict(
            episodes=len(r), completed=sum(v["stop"] is None for v in r),
            ticks=sum(v["ticks"] for v in r),
            stops={k: sum(v["stop"] == k for v in r) for k in (
                "initial_current_circle", "actor_out_of_domain", "nonfinite_state",
                "current_circle")},
            reward_fixed50=float(np.mean([v["reward_fixed50"] for v in r])),
        )
    return dict(
        doi=source.DOI, commit=source.COMMIT, source_pdf_sha256=None,
        runner_sha256=runner_sha, dependency_sha256=PINS,
        runtime=dict(python=platform.python_version(), numpy=np.__version__,
                     openpyxl=openpyxl.__version__),
        asset_sha256={k: v[1] for k, v in source.PINS.items()},
        sample_selection="16 strata, middle source-order row, exclude indices 0..3",
        strata=[dict(cell=k, population=n, selected_index=int(i)) for k, n, i in strata],
        source_coefficient_max_abs=coef_error,
        scalar_actor_first_tick_max_abs=max_actor,
        independent_normalized_one_step_max_abs=max_step,
        all_motor_count=len(rows), summary=summary, records=records,
        paired_mrl=paired_counts(records),
        conditional_fixed_reference=True, fixed_initial_angle_rad=0,
        period_s=source.TS, attempted_ticks_per_episode=50,
        original_stochastic_trajectories_available=False,
        original_table6_reproduced=False, retrained=False,
        independent_hardware=False, full_scientific_acceptance=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args(argv)
    output = checked_output(args.out, args.source_root, args.verify_only)
    publish(output, args.source_root, args.verify_only)


if __name__ == "__main__":
    main()
