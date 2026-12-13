"""Diagnostic tied-terminal DC current balance. Independent of the failed direct check."""

import argparse
import io
from pathlib import Path

import numpy as np
from acquisition import ROOT, acquire, check, dialect, executable, sha, verified, write_json
from fixture import DIRECT, DUT, circuit
from measure import crossings
from solve import save_one

PLAN_SHA = "62dffe93dd7eebe16dd6279a1c8eb6c4390227421297e4136c2af149fbfab223"
verified((ROOT / "threshold.json").read_bytes(), PLAN_SHA, "diagnostic contract")


def decks(value):
    check(np.isfinite(value) and 0 < value < 2, "diagnostic point")
    for name, mode in [
        ("base", "dc vcommon 0 2 .0005"),
        ("fine", "dc vcommon 0 2.00000001 .00005"),
        ("reverse", "op"),
    ]:
        source = value if name == "reverse" else 0.0
        yield (
            name,
            circuit(
                [DIRECT, f"Vcommon bus 0 {source:.17g}", "Vdr bus d 0", "Vgg bus g 0", DUT],
                mode,
                "v(bus) v(d) v(g) i(vdr) i(vgg) i(vcommon)",
            ),
        )


def read_point(name, data):
    check(
        data.shape == ({"base": 4001, "fine": 40001, "reverse": 1}[name], 7)
        and np.isfinite(data).all(),
        "DC branch data dimensions",
    )
    scale, v, vd, vg, d, g, total = data.T
    tie = float(max(abs(vd - v).max(), abs(vg - v).max()))
    residual = float(abs(d + g + total).max())
    row = dict(tie_v=tie, kcl_a=residual, ok=tie <= 1e-8 and residual <= 1e-9)
    if name == "reverse":
        row.update(
            at_v=float(v[0]),
            drain_a=float(d[0]),
            gate_a=float(g[0]),
            total_a=float(-total[0]),
            injection_error_a=float(-total[0] - 250e-6),
        )
    else:
        check(
            np.max(abs(scale - np.linspace(0, 2, len(v)))) < 1e-9 and np.max(abs(v - scale)) < 1e-8,
            "DC branch sweep",
        )
        hit = []
        for current in (d, d + g):
            times = crossings(v, current, 250e-6, 1, v[0], v[-1])
            check(len(times) == 1, "missing branch crossing")
            hit.append(times[0])
        row.update(
            id_v=hit[0],
            sum_v=hit[1],
            shift_v=hit[1] - hit[0],
            gate_at_id_a=float(np.interp(hit[0], v, g)),
        )
    return row


def explain(data, threshold):
    if set(data) != {"base", "fine", "reverse"}:
        return dict(sufficient=False, reason="incomplete_diagnostic")
    base, fine, rev = (read_point(k, data[k]) for k in ("base", "fine", "reverse"))
    check(abs(rev["at_v"] - threshold["direct_v"]) < 1e-8, "reverse diagnostic mismatch")
    refine = max(abs(fine[k] - base[k]) for k in ("id_v", "sum_v"))
    error = abs(fine["shift_v"] + threshold["delta_v"])
    ok = (
        all(r["ok"] for r in (base, fine, rev))
        and refine <= 5e-6
        and error <= 1e-5
        and abs(rev["injection_error_a"]) <= 50e-9
    )
    return dict(
        base=base, fine=fine, reverse=rev, grid_error_v=refine, remaining_v=error, sufficient=ok
    )


def run(out, direct, engine, model):
    out.mkdir(parents=True)
    file = verified(
        direct.read_bytes(),
        "6b157f5a0b7a9dd946e7458550a1bb3dcbd308a362434d370286909440ed8fdf",
        "original direct test",
    )
    with np.load(io.BytesIO(file), allow_pickle=False) as npz:
        v = float(npz["samples"][0, 1])
    lib = dialect(acquire(model), "ps_equals")
    rows = [save_one(out, executable(engine), lib, pair) for pair in decks(v)]
    write_json(
        out / "partition.json",
        dict(entries=rows, plan=PLAN_SHA, adapter=sha(Path(__file__).read_bytes())),
    )
    print([(r["key"], r["accepted"], r["flags"]) for r in rows])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--direct", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--ngspice", type=Path, required=True)
    cli.add_argument("--model", type=Path)
    a = cli.parse_args()
    run(a.out, a.direct, a.ngspice, a.model)
