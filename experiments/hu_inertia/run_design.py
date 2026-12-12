"""Run the registered rotor alternatives on the existing switched drive."""

import argparse
import math
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np
from design import (
    CFG,
    CONTRACT,
    PERIOD,
    bind_sources,
    check,
    extension,
    fixture,
    inertia,
    offsets,
    policy_case,
    primary,
    read,
    sha,
    stem,
    steps,
    write,
)
from design import (
    SPEC as CFG_SENSOR,
)
from screen import screen

# isort: split
from drive import simulate
from limits import MeasuredAnglePI
from simulate import expose_table, use_field


class PacketStack:
    """Independent axial 2D solutions share one stationary current, bus and shaft."""

    def __init__(self, plant, *, shifts):
        self.zero = plant.zero
        self.query = plant.sample
        self.shifts = tuple(map(math.radians, shifts))
        self.weight = 1 / len(shifts)

    def sample(self, current, theta):
        from p7_live_xfemm import FieldSample
        from p9_target_loop import DomainStop

        try:
            samples = [self.query(current, theta + offset) for offset in self.shifts]
        except ValueError as exc:
            if "outside characterized range" not in str(exc):
                raise
            raise DomainStop(
                dict(trial_type="out_of_packet_domain", theta_rad=theta, reason=str(exc))
            ) from exc
        return FieldSample(
            samples[0].current_abc_a,
            self.weight * sum(s.flux_abc_wb for s in samples),
            self.weight * sum(s.torque_nm for s in samples),
            self.weight * sum(s.gap_b_t for s in samples),
            0,
            0,
        )


def disk_step(table, state, t, dt, voltage, load, tangent, *, resistance, j):
    """Only the inertia argument of the P7 field/circuit step changes."""
    from p9_target_loop import B, DomainStop, P, advance

    try:
        result = advance(
            state,
            dt,
            voltage,
            resistance,
            load,
            j,
            B,
            tangent,
            table.sample,
            flux_tolerance=2e-10,
            speed_tolerance=3e-7,
            pole_pairs=P,
        )
    except ValueError as exc:
        if "outside characterized range" not in str(exc):
            raise
        raise DomainStop(
            dict(trial_type="out_of_disk_domain", attempted_s=t + dt, reason=str(exc))
        ) from exc
    return result.state, result.flux_residual_wb, result.speed_residual_rad_s


class PacketPI(MeasuredAnglePI):
    """Original controller with the nominal, no-current mean over the axial slices."""

    def __init__(self, trial, table):
        key, count, _, policy, n = trial
        super().__init__(("reverse", policy, n), table)
        self.steps = steps(key)
        self.setup = fixture(key)
        self.profile = self.setup["profile"]
        check(self.w_ref == self.setup["initial_rad_s"], "unexpected PI initialization")
        if count > 1:
            curve = self.cogging
            shift = offsets(count)
            self.cogging = lambda angle: np.mean(curve(angle + shift))
        self.load = [self.setup["load_nm"]] * self.steps
        self.noise = np.zeros((self.steps, 4), dtype=np.int64)
        if key == "holdout":
            h = self.setup
            begin, end = [round(h["pulse_" + k + "_ms"] * 1e-3 / PERIOD) for k in ("start", "end")]
            self.load[begin:end] = [h["load_nm"] + h["pulse_nm"]] * (end - begin)
            rng = np.random.Generator(np.random.PCG64(h["noise_seed"]))
            self.noise[1:] = rng.integers(-1, 2, self.noise.shape, dtype=np.int64)[1:]

    def capture_half(self, k, state, bus, first):
        if self.profile == "predict" and k + 1 < self.steps:
            a, b, v, p = map(int, self.noise[k + 1])
            lsb = 2 * CFG_SENSOR["current_range_a"] / self.codes
            abc = state.field.current_abc_a + np.array([a, b, -a - b]) * lsb
            # Only the sampled copy is affected. Never perturb the true motor state.
            state = replace(
                state,
                theta_rad=state.theta_rad + p * math.tau / self.count,
                field=replace(state.field, current_abc_a=abc),
            )
            bus += v * CFG_SENSOR["bus_fullscale_v"] / self.codes
        super().capture_half(k, state, bus, first)

    def channels(self):
        records = super().channels()
        records["load_nm"] = np.asarray(self.load)
        for i, col in enumerate(["a", "b", "bus", "encoder"]):
            records["noise_" + col] = self.noise[:, i].astype("<i4")
        return records


def worker(trial, *, sources, table, output):
    use_field(sources / "p9-source", CFG)
    from p9_target_loop import DomainStop

    key, count, mass, _, _ = trial
    shifts = offsets(count) * fixture(key).get("spacing_scale", 1)
    feedback = PacketPI(trial, table)
    try:
        return simulate(
            policy_case(trial),
            sources=sources,
            table_path=table,
            output=output,
            feedback=feedback,
            trace_name=stem(trial) + ".npz",
            adapt_table=partial(PacketStack, shifts=shifts) if count > 1 else None,
            field_solver=partial(disk_step, j=inertia(mass)) if mass else None,
            load_by_tick=feedback.load,
        )
    except DomainStop as exc:
        path = output / (stem(trial) + ".json")
        write(path, exc.detail)
        return path.name, sha(path)


def solve(folder, sources, jobs, trials):
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        table = Path(tmp) / "plant.json"
        expose_table(sources / "plant.json.gz", table, CFG)
        task = partial(worker, sources=sources, table=table, output=folder)
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=bind_sources, initargs=(sources,)
        ) as pool:
            files = {}
            for record, digest in pool.map(task, trials):
                print(record, flush=True)
                files[record] = digest
            return files


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=["primary", "extend", "audit", "check", "all"])
    cli.add_argument("folder", type=Path)
    cli.add_argument("--sources", type=Path, default=Path.cwd())
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    sources = args.sources.resolve()
    folder = args.folder.resolve()
    bind_sources(sources)
    if args.stage in ("primary", "all"):
        folder.mkdir(parents=True, exist_ok=False)
        grid = screen(sources)
        write(folder / "screen.json", grid)
        files = solve(folder, sources, args.jobs, list(primary(grid)))
        write(folder / "primary.json", dict(contract=sha(CONTRACT), files=files))
        if args.stage == "primary":
            return

    from audit_design import inspect_all, inspect_primary
    from common import same_report

    if args.stage in ("extend", "all"):
        check(not (folder / "selection.json").exists(), "extension already started")
        selection = inspect_primary(folder, sources)
        write(folder / "selection.json", selection)
        print("Selection", selection["chosen"], flush=True)
        trials = list(extension(selection["chosen"]))
        files = solve(folder, sources, args.jobs, trials)
        write(folder / "extended.json", dict(selection=sha(folder / "selection.json"), files=files))
    report = inspect_all(folder, sources)
    if args.stage == "check":
        same_report(report, read(folder / "report.json"))
    else:
        write(folder / "report.json", report)
    print("Audited", len(report["cases"]), "switched records")


if __name__ == "__main__":
    main()
