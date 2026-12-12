"""Run or independently check the complete speed and pulse matrix."""

import argparse
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from protocol import CONTRACT, FOLLOWUP, bind_sources, check, motion_case, sha, stem, trials

# isort: split
from common import CFG, read, same_report, write
from simulate import expose_table, use_field


def run_trial(trial, *, sources, folder, table):
    from drive import simulate
    from feedback import Feedback

    use_field(sources / "p9-source", CFG)
    from p9_target_loop import DomainStop

    feedback = Feedback(*trial[:3])
    name = stem(trial)
    try:
        _, digest = simulate(
            motion_case(trial),
            sources=sources,
            table_path=table,
            output=folder,
            feedback=feedback,
            trace_name=name + ".npz",
        )
    except DomainStop as stop:
        detail = folder / (name + ".json")
        write(detail, stop.detail)
        return detail.name, sha(detail)
    return name + ".npz", digest


def run(sources, output, jobs):
    check(not output.exists(), "choose a fresh output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp) / "results"
        folder.mkdir()
        table = Path(tmp) / "plant.json"
        expose_table(sources / "plant.json.gz", table, CFG)
        worker = partial(run_trial, sources=sources, folder=folder, table=table)
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=bind_sources, initargs=(sources,)
        ) as pool:
            files = {}
            for name, digest in pool.map(worker, trials()):
                files[name] = digest
                print(name, flush=True)
        write(
            folder / "manifest.json",
            {"contract": sha(CONTRACT), "followup": sha(FOLLOWUP), "files": files},
        )
        folder.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "audit", "check"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sources", type=Path, default=Path.cwd())
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    sources = args.sources.resolve()
    bind_sources(sources)
    if args.action == "run":
        run(sources, args.directory, args.jobs)
    else:
        from inspect_speed import inspect

        report = inspect(args.directory, sources)
        path = args.directory / "report.json"
        if args.action == "audit":
            write(path, report)
        else:
            same_report(report, read(path))
        print(len(report["cases"]), "cases audited")
