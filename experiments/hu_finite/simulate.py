"""Run on-time finite-voltage schedules using the unchanged #103/#117 producers."""

import argparse
import cmath
import math
import platform
from dataclasses import replace
from pathlib import Path

import numpy as np
import scipy
from binding import (
    BASE,
    BUDGET,
    DIGEST,
    HERE,
    PLAN,
    dump,
    grid,
    require,
    sha,
    sources,
)

# Values are real one-dimensional channels for both NumPy and the existing wave reader.
PAIR = ("i", "raw", "seen", "mem", "err", "pending", "u1", "u2", "mid", "end", "v0", "v1")
OUTPUT = (
    "tick",
    "t_ns",
    "sample_ns",
    "owner0",
    "owner1",
    "q_ref",
    *(name + "_" + axis for name in PAIR for axis in "dq"),
    *("duty" + n + "_" + p for n in "01" for p in "abc"),
    "clip0",
    "clip1",
)
INTS = {
    "tick": "<i4",
    "t_ns": "<i8",
    "sample_ns": "<i8",
    "owner0": "<i4",
    "owner1": "<i4",
    "clip0": "|u1",
    "clip1": "|u1",
}


def fragment(src, nominal, scale, duration_ns):
    """Request one shorter hold with the same law and the same signed speed."""
    short = replace(nominal, ts=2e-9 * duration_ns)
    return src.producer.Loop(src.hu, BASE, short, scale, "hu_dual", 1000.0)


def project(model, raw, previous, phase):
    # Previous is a requested U1. The parent hold applies the known circular limit.
    # No argument for actual inductance, future U2 or the present plant state.
    word = type(previous)(phase * previous.sent, phase * previous.sent)
    return model.hold(raw, word, 0.0)[0]


def trace(src, task):
    plant, _ = src.loop(task.hz, task.scale, BASE["paper_gain"])
    ctrl, _ = src.loop(task.hz, 1, BASE["paper_gain"])
    if task.bias == "calibrated":
        ctrl.eq = plant.eq
    require(task.bias in ("nominal", "calibrated"), "bias")
    h = plant.actual.h
    remaining = 25000 - task.age_ns
    partial = fragment(src, plant.nominal, task.scale, remaining) if 0 < remaining < 25000 else None
    predicted = (
        fragment(src, ctrl.nominal, 1, task.age_ns) if task.predicted and task.age_ns else None
    )
    phase = cmath.exp(-2j * math.pi * task.hz * remaining * 1e-9)
    threshold = ctrl.pi.voltage_limit_v + BUDGET["clip_epsilon_v"]
    current = mem = err = raw = 0j
    previous = None
    queued = src.producer.Word(ctrl.eq, ctrl.eq)
    table = np.empty((task.ticks, len(OUTPUT)))
    for k in range(task.ticks):
        # At boot the available sample is instantaneous. All subsequent data were
        # captured in the previous second half. No access to the next word here.
        seen = project(predicted, raw, previous, phase) if k and predicted else raw
        target = task.target_a if BASE["pre_ticks"] <= k < task.release else 0.0
        first, second, new_mem, new_err = ctrl.command(seen, mem, err, 1j * target)
        mid, v0, d0 = plant.hold(current, queued, 2 * k * h)
        t1 = (2 * k + 1) * h
        end, v1, d1 = plant.hold(mid, first, t1)
        table[k] = (
            k,
            k * 50000,
            k * 50000 - task.age_ns if k else 0,
            k - 1,
            k,
            target,
            *(
                u
                for z in (
                    current,
                    raw,
                    seen,
                    mem,
                    err,
                    queued.request,
                    first.request,
                    second.request,
                    mid,
                    end,
                    v0,
                    v1,
                )
                for u in (z.real, z.imag)
            ),
            *d0,
            *d1,
            abs(queued.request) > threshold,
            abs(first.request) > threshold,
        )
        if partial is not None:
            raw = partial.hold(mid, first, t1)[0]
        else:
            raw = mid if remaining == 0 else end
        current, mem, err, previous, queued = end, new_mem, new_err, first, second
    require(np.isfinite(table).all(), "non-finite state")
    return {key: table[:, j].astype(INTS.get(key, "<f8")) for j, key in enumerate(OUTPUT)}


def produce(out, cases, kind):
    src = sources()
    out.mkdir(parents=True, exist_ok=False)
    rows = {}
    for key, task in cases.items():
        z = trace(src, task)
        target = out / (key + ".npz")
        with target.open("xb") as f:
            np.savez_compressed(f, **z)
        rows[key] = dict(
            task=task.fields(),
            ticks=task.ticks,
            sha256=sha(target.read_bytes()),
            size=target.stat().st_size,
        )
    manifest = dict(
        schema="oeal.t3.hu-finite.archive.v1",
        level=PLAN["evidence_level"],
        contract=DIGEST,
        kind=kind,
        implementation=sha((HERE / "simulate.py").read_bytes()),
        binding=sha((HERE / "binding.py").read_bytes()),
        python=platform.python_version(),
        numpy=np.__version__,
        scipy=scipy.__version__,
        records=rows,
    )
    dump(out / "manifest.json", manifest)
    print(f"{len(rows)} records, {sum(v['ticks'] for v in rows.values())} ticks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    produce(parser.parse_args().output, grid(), "registered")
