"""Additional resistive-cell dwell controls. Keep the complete first study unchanged."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from acquisition import ROOT, acquire, check, dialect, executable, sha, verified, write_json
from fixture import STEPS, cases, netlist, tran
from solve import save_one

PIN = "cbb25d672da7d3c07e5743b0b230907a9d4cdb847d2ccbc04c34dd59de2eeaea"
EXTRA = json.loads(verified((ROOT / "dwell.json").read_bytes(), PIN, "dwell protocol"))
LENGTHS = EXTRA["half_ns"]


def selected():
    return [
        r
        for r in cases()
        if r["target_a"] == 0.05 or r["anchor"] or r["key"] == "m4000_v150_r10_t5"
    ]


def deck(c, ps, h):
    check(h in LENGTHS and c in selected(), "outside dwell controls")
    edge = c["edge_ns"]
    s = netlist(c, ps)
    old = f"{100 - edge}n 200n)"
    check(s.count(old) == 1 and s.count(tran(ps, 400)) == 1, "fixture pulse and scale")
    return s.replace(old, f"{h - edge}n {2 * h}n)").replace(tran(ps, 400), tran(ps, 4 * h))


def key(c, ps, h):
    return f"{c['key']}_{ps}ps_h{h}"


def jobs():
    for h in LENGTHS:
        for c in selected():
            for ps in STEPS:
                yield key(c, ps, h), deck(c, ps, h)


def solve(out, binary, local, n):
    check(1 <= n <= 4, "1 to 4 workers")
    engine = executable(binary)
    model = dialect(acquire(local), "ps_equals")
    registered = json.loads((ROOT / "evidence/probes.json").read_bytes())["attempts"][-1]
    check(registered["accepted"] and sha(model) == registered["derived_sha256"], "unverified model")
    out.mkdir(parents=True)

    def run(pair):
        rec = save_one(out, engine, model, pair)
        h = int(rec["key"].rsplit("_h", 1)[1])
        if rec.get("cols") != 6 or abs(rec.get("last_scale", 0.0) - 4 * h * 1e-9) > 1e-19:
            rec["accepted"] = False
            rec["complete"] = False
        return rec

    with ThreadPoolExecutor(n) as pool:
        rows = list(pool.map(run, jobs()))
    failed = [r["key"] for r in rows if not r["accepted"]]
    write_json(
        out / "dwell.json",
        dict(
            model=sha(model),
            plan=PIN,
            adapter=sha(Path(__file__).read_bytes()),
            entries=rows,
            failed=failed,
        ),
    )
    print(len(rows), "extra simulations; refused", failed)
    check(not failed, "incomplete additional study")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--ngspice", type=Path, required=True)
    cli.add_argument("--model", type=Path)
    cli.add_argument("--jobs", type=int, default=2)
    a = cli.parse_args()
    solve(a.out, a.ngspice, a.model, a.jobs)
