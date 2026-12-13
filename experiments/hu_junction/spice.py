"""Thermal analogy only. Run an identified external circuit solver on generated passive cells."""

import gzip
import os
import re
import subprocess
from pathlib import Path

import numpy as np
from heat import DT, GATE, PLAN, check, power_array, sha, verified

TOOL = PLAN["spice"]
STEPS_S = (2e-6, 5e-7)
EDGE_S = 1e-9
SPINIT = "* Built-in R, C and I only\nunset osdi_enabled\n"


def executable(path):
    path = Path(path).resolve()
    check(path.is_file(), "ngspice 41 not found")
    verified(path.read_bytes(), TOOL["executable_sha256"], "ngspice 41 executable")
    check(os.access(path, os.X_OK), "no execute permission")
    return path


def check_run(code, log, data_path):
    check(
        code == 0
        and not re.search(
            r"(?:error[: ]|aborted|interrupt|fatal|timestep too small|failed|singular matrix)",
            log,
            flags=re.I,
        ),
        "ngspice terminated abnormally, see run.log",
    )
    check(data_path.is_file() and data_path.stat().st_size > 0, "missing transient")


def values_at(t, v, n):
    check(
        t.ndim == v.ndim == 1
        and t.size == v.size
        and t.size >= 2
        and n > 0
        and np.isfinite(t).all()
        and np.isfinite(v).all()
        and np.all(np.diff(t) > 0),
        "repeated, unordered, incomplete or nonfinite transient",
    )
    grid = np.arange(1, n + 1) * DT
    check(0 <= t[0] <= grid[0] and t[-1] >= grid[-1], "transient misses an endpoint")
    return np.interp(grid, t, v)


def netlist(net, power, step):
    x = power_array(power)
    check(step in STEPS_S and x.size in (1024, 2000), "ngspice check window")
    end = x.size * DT
    lines = [
        "OEAL CSD17313Q2 ZthJC - passive thermal analogy only - K and W",
        ".options reltol=1e-8 abstol=1e-12 vntol=1e-10 method=trap",
    ]
    for i, cell in enumerate(net.branches()):
        node = f"t{i}"
        nxt = "0" if i + 1 == net.w.size else f"t{i + 1}"
        lines.extend(
            [
                f"R{i} {node} {nxt} {cell['r_k_w']:.17g}",
                f"C{i} {node} {nxt} {cell['c_j_k']:.17g} IC=0",
            ]
        )
    lines.append(f"Iheat 0 t0 PWL(0 {x[0]:.17g}")
    for i in np.flatnonzero(np.diff(x)) + 1:
        lines.append(f"+ {i * DT:.17g} {x[i - 1]:.17g} {i * DT + EDGE_S:.17g} {x[i]:.17g}")
    lines.extend(
        [
            f"+ {end:.17g} {x[-1]:.17g})",
            ".save v(t0)",
            ".control",
            "set numdgt=17",
            "set wr_singlescale",
            f"tran {step:.17g} {end:.17g} 0 {step:.17g} uic",
            "wrdata transient.dat v(t0)",
            "quit",
            ".endc",
            ".end",
        ]
    )
    return "\n".join(lines) + "\n"


def execute(binary, directory):
    # Ignore local startup customizations. The passive circuit uses built-in elements only.
    (directory / "spinit").write_text(SPINIT, encoding="ascii")
    env = {
        "SPICE_SCRIPTS": str(directory.resolve()),
        "HOME": str(directory.resolve()),
        "LC_ALL": "C",
        "PATH": os.defpath,
        "SPICE_LIB_DIR": str(binary.parent.parent / "share" / "ngspice"),
    }
    p = subprocess.run(
        [str(binary), "-n", "-b", "thermal.cir"],
        cwd=directory,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=120,
        check=False,
    )
    (directory / "run.log").write_text(p.stdout, encoding="utf8")
    check_run(p.returncode, p.stdout, directory / "transient.dat")


def read_analog(directory, power, net, step):
    path = directory / "transient.dat.gz"
    check_run(0, (directory / "run.log").read_text(encoding="utf8"), path)
    check((directory / "spinit").read_text(encoding="ascii") == SPINIT, "changed SPICE settings")
    t, v = np.loadtxt(path, unpack=True)
    result = values_at(t, v, power.size)
    check(np.max(np.diff(t)) <= step * (1 + 1e-8), "unexpected SPICE internal step")
    target = net.filter(power)
    err = np.abs(result - target)
    peak = int(err.argmax())
    info = dict(
        max_step_s=step,
        raw_points=int(t.size),
        points=int(power.size),
        deck_sha256=sha((directory / "thermal.cir").read_bytes()),
        raw_sha256=sha(gzip.decompress(path.read_bytes())),
        max_abs_k=float(err[peak]),
        worst_tick=peak,
        endpoint_s=(peak + 1) * DT,
        analytic_k=float(target[peak]),
        circuit_k=float(result[peak]),
    )
    return info, result


def compare(out, net, power, binary=None):
    """Without a binary, validate existing decks and re-score compressed raw transients."""
    if binary is not None:
        binary = executable(binary)
    values, summaries = {}, []
    for label, step in zip(("coarse", "fine"), STEPS_S, strict=True):
        directory = out / label
        deck = netlist(net, power, step).encode("ascii")
        if binary is not None:
            directory.mkdir(parents=True)
            (directory / "thermal.cir").write_bytes(deck)
            execute(binary, directory)
            raw = directory / "transient.dat"
            payload = raw.read_bytes()
            zipped = directory / "transient.dat.gz"
            zipped.write_bytes(gzip.compress(payload, compresslevel=5, mtime=0))
            check(gzip.decompress(zipped.read_bytes()) == payload, "transient archive round trip")
            raw.unlink()
        check((directory / "thermal.cir").read_bytes() == deck, "changed circuit or excitation")
        info, response = read_analog(directory, power, net, step)
        summaries.append(info)
        values[label] = response
    target = net.filter(power)
    endpoints = out / "endpoints.npz"
    table = dict(power_w=power, rc_k=target, coarse_k=values["coarse"], fine_k=values["fine"])
    if binary is not None:
        np.savez_compressed(endpoints, **table)
    with np.load(endpoints, allow_pickle=False) as raw:
        check(
            set(raw.files) == table.keys()
            and all(
                np.allclose(raw[k], v, rtol=0, atol=2e-12) and raw[k].shape == v.shape
                for k, v in table.items()
            ),
            "wrong or shifted transient endpoints",
        )
    return dict(
        runs=summaries,
        edge_s=EDGE_S,
        between_k=float(np.max(np.abs(values["coarse"] - values["fine"]))),
        passed=summaries[-1]["max_abs_k"] <= GATE["spice_fine_abs_k"],
    )
