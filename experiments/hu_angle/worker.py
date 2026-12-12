"""Execute the paper comparison from an isolated, hash-checked v78 model."""

import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from law import grid, plan, ratio_audit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments/hu_device"))
from study import Case, check, matrix, read, sha, v77, write  # noqa: E402

# isort: split
from ports import FIELDS, thermal_residual, worst  # noqa: E402

REF = {r["key"]: r for r in read(ROOT / "expected/device/report.json")["cases"]}
BASE = {(r.direction, r.inner, r.n): r for r in matrix() if r.arm == "feedback"}


@dataclass(frozen=True)
class Angle(Case):
    resistance: str
    initial_mdeg: int

    @property
    def setup(self):
        return dict(super().setup, angle_deg=self.initial_mdeg / 1000)

    @property
    def key(self):
        d = "f" if self.direction > 0 else "r"
        return f"{self.resistance}-{self.initial_mdeg:06d}-{d}-{self.inner}-{self.n}"

    @property
    def anchor78(self):
        return self.initial_mdeg == 142150 and self.resistance == "p6" and self.profile == "early"


def cases(request):
    selected = []
    for model, a, d, i, n in grid(**request["settings"]):
        fixture = asdict(BASE[d, i, n])
        if request["clock_sha256"]:
            fixture["profile"] = "external"
        c = Angle(**fixture, resistance=model, initial_mdeg=a)
        check(c.setup["spacing_scale"] == 1.015 and c.seed == 40423, "C fixture")
        selected.append(c)
    return selected


def device_metrics(c, tick):
    cols = np.column_stack([tick[name] for name in FIELDS])
    check(cols.shape == (40860, 6) and np.isfinite(cols).all(), "bridge schema")
    check((cols[:, :3] >= 0).all() and cols[:, 2].sum() > 0, "loss sign")
    lag = np.r_[25.0, tick["junction_c"][:-1]]
    check(worst(ratio_audit(c.resistance, lag) - cols[:, 0]) < 1e-13, "series resistance")
    energy = 2.4 * np.r_[0.0, np.hypot(tick["id"], tick["iq"])[:-1]]
    check(worst(energy - cols[:, 1]) < 1e-11, "switch current")
    err, heat = thermal_residual(cols)
    return dict(
        temperature_step_k=err,
        device_balance_j=heat,
        conduction_j=float(5e-5 * np.sum(cols[:, 2])),
        switching_j=float(5e-5 * np.sum(cols[:, 1])),
        device_j=float(5e-5 * np.sum(cols[:, 1] + cols[:, 2])),
        peak_junction_c=float(max(cols[:, 3])),
        final_junction_c=float(cols[-1, 3]),
        final_r_ohm=float(cols[-1, 0]),
    )


def task(c):
    bench, table, out, full = v77.worker
    z = bench.run(c)
    probe = v77.probe_check.validate(c, z, table)
    row, trace = v77.audit(c, z, table, bench.tuning[c.direction][1])
    row.update(v77.periods(c, trace))
    tick = v77.tick_record(z, trace)
    tick.update({k: z[k] for k in FIELDS})
    row.update(v77.metrics(tick))
    row.update(device_metrics(c, tick))
    arrays = v77.raw_hashes(z)
    ref = REF[BASE[c.direction, c.inner, c.n].key]
    check(set(arrays) == set(ref["arrays"]) and len(arrays) == 93, "raw array schema")
    delta = [k for k in sorted(arrays) if ref["arrays"][k] != arrays[k]] if c.anchor78 else None
    path = out / (c.key + ".npz")
    np.savez_compressed(path, **tick)
    row.update(
        original=c.original,
        probe=probe,
        arrays=arrays,
        trace=path.name,
        sha256=sha(path),
        joint_pass=bool(row["passed"] and row["timing_pass"]),
        reference_differences=delta,
        initial_word=[int(z["compare_" + p][0]) for p in "abc"],
    )
    if full:
        np.savez_compressed(out / (c.key + "-full.npz"), **z)
    write(out / (c.key + ".json"), row)
    print(c.key, row["joint_pass"], row["worst_rms_rad_s"], row["peak_phase_a"], delta, flush=True)
    return row


def run(req, out):
    selected = cases(req)
    with tempfile.TemporaryDirectory() as tmp:
        table = v77.prepare_input(ROOT, Path(tmp))
        lib = v77.compile_step(Path(tmp), 0.002)
        with ProcessPoolExecutor(
            max_workers=req["jobs"],
            initializer=v77.init,
            initargs=(ROOT, table, lib, out, req["full"]),
        ) as jobs:
            rows = list(jobs.map(task, selected))
    return dict(
        schema=plan["schema"],
        evidence_level=plan["evidence_level"],
        contract_sha256=sha(ROOT / "contract.json"),
        model_sha256=plan["kit_sha256"],
        clock_sha256=req["clock_sha256"],
        settings=req["settings"],
        paper=plan["paper"],
        cases=rows,
    )


if __name__ == "__main__":
    req = read(ROOT / "request.json")
    out = Path(sys.argv[1])
    doc = run(req, out)
    write(out / "report.json", doc)
