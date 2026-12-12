"""Run the frozen switched speed experiments and their independent replay."""

import argparse
import json
import math
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
from limits_config import (
    CFG,
    CONDITIONS,
    CONTRACT,
    FIX,
    PLAN,
    STRIDE,
    WINDOW,
    bind_sources,
    case,
    check,
    read,
    sha,
    stem,
    trials,
    write,
)
from scipy.interpolate import CubicSpline

# isort: split
from common import same_report
from drive import simulate
from feedback import Feedback
from protocol import KT
from simulate import expose_table, use_field


class MeasuredAnglePI(Feedback):
    """Add a 1 kHz torque input to motulator with the exact existing sensor model."""

    def __init__(self, trial, table):
        name, self.policy, _ = trial
        s = FIX[name]
        super().__init__(name, "speed", s["profile"], setup=s)
        self.ff_nm = 0.0
        self.log = []
        points = json.loads(table.read_bytes())["points"]
        zero = [p for p in points if p["id_a"] == 0 and p["iq_a"] == 0]
        check([p["angle_deg"] for p in zero] == list(range(91)), "unexpected no-load angles")
        samples = [p["values"][3] for p in zero]
        samples[0] = samples[-1] = 0.5 * (samples[0] + samples[-1])
        self.cogging = CubicSpline(np.arange(91), samples, bc_type="periodic")

    def command(self, k, speed):
        if self.policy == "pi":
            super().command(k, speed)
        elif k % STRIDE == 0:
            from protocol import SPEC

            if k == SPEC["step_tick"]:
                self.w_ref += self.setup["increment_rad_s"]
            # Mechanical angle decoded from the available encoder sample (or its
            # causal extrapolation). Never read the plant's current field torque.
            self.ff_nm = -float(self.cogging(math.degrees(self.records[-1][3])))
            torque = self.pi.compute_output(self.w_ref, speed, u_ff=self.ff_nm)
            self.pi.update(WINDOW, torque)
            self.q_ref = torque / KT
        self.log.append((self.w_ref, self.ff_nm))
        return self.q_ref

    def channels(self):
        ref, feed = np.array(self.log).T
        return {**super().channels(), "reference_rad_s": ref, "feedforward_nm": feed}


def worker(trial, *, sources, table, output):
    use_field(sources / "p9-source", CFG)
    from p9_target_loop import DomainStop

    try:
        return simulate(
            case(trial),
            sources=sources,
            table_path=table,
            output=output,
            feedback=MeasuredAnglePI(trial, table),
            trace_name=stem(trial) + ".npz",
        )
    except DomainStop as exc:
        detail = output / (stem(trial) + ".json")
        write(detail, exc.detail)
        return detail.name, sha(detail)


def run(sources, output, jobs):
    check(not output.exists(), "choose a fresh output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        results = Path(tmp) / "runs"
        results.mkdir()
        table = Path(tmp) / "plant.json"
        expose_table(sources / "plant.json.gz", table, CFG)
        solve = partial(worker, sources=sources, table=table, output=results)
        files = {}
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=bind_sources, initargs=(sources,)
        ) as pool:
            # Only run the holdout once the primary waveforms have been completed.
            for holdout in (False, True):
                cases = [t for t in trials() if (t[0] == PLAN["holdout"]) == holdout]
                for record, digest in pool.map(solve, cases):
                    files[record] = digest
                    print(record, flush=True)
        write(
            results / "manifest.json",
            dict(contract=sha(CONDITIONS), base=sha(CONTRACT), files=files),
        )
        results.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "audit", "check"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--sources", type=Path, default=Path.cwd())
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    sources = args.sources.resolve()
    bind_sources(sources)
    if args.action == "run":
        run(sources, args.folder, args.jobs)
    else:
        from audit_limits import inspect

        report = inspect(args.folder, sources)
        path = args.folder / "report.json"
        if args.action == "audit":
            write(path, report)
        else:
            same_report(report, read(path))
        print("Verified", len(report["cases"]), "trials and launch diagnostics")
