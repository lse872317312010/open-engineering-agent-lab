"""Compare two OEAL revisions on the same Baldor workloads on one Linux CPU."""

import argparse
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter

from p8_fit_external import file_hash

GUARDED = "benchmarks/p8-baldor-guarded-study.json"
VENDOR = "benchmarks/p8-baldor-vendor-envelope.json"
CASES = {
    "forward": (0, ("trajectory.npz", "solver-flux-audit.npz", "summary.json")),
    "load_reverse": (0, ("trajectory.npz", "solver-flux-audit.npz", "summary.json")),
    "narrow_flux": (1, ("solver-flux-audit.npz", "failure.json")),
    "vendor_envelope": (0, ("sampled-envelope.npz", "summary.json")),
}


def command(case, root, data, config, reference, output):
    scripts = root / "benchmarks"
    if case == "vendor_envelope":
        return [sys.executable, str(scripts / "p8_baldor_vendor_envelope.py"),
                "--measured-run", str(data), "--guarded-protocol", str(config / GUARDED),
                "--protocol", str(config / VENDOR), "--reference-pdf", str(reference),
                "--output", str(output)]
    return [sys.executable, str(scripts / "p8_run_external_drive.py"),
            "--fit-dir", str(data / "fit"), "--config", str(config / f"{case}.json"),
            "--holdout", str(data / "splits/holdout.npz"),
            "--holdout-budget", str(data / "budget.json"),
            "--final-evidence", str(data / "holdout/summary.json"),
            "--training-domain", str(data / "splits/train.npz"), "--output", str(output)]


def trial(args, output, env, expected_exit, artifacts):
    log = output.with_suffix(".log")
    with log.open("wb") as stream:
        start = perf_counter()
        with subprocess.Popen(args, env=env, stdout=stream, stderr=subprocess.STDOUT) as process:
            _, status, usage = os.wait4(process.pid, 0)
            process.returncode = os.waitstatus_to_exitcode(status)
        elapsed = perf_counter() - start
    if process.returncode != expected_exit:
        raise RuntimeError(f"unexpected exit status {process.returncode}: {log}")
    return {"wall_s": elapsed, "peak_rss_mib": usage.ru_maxrss / 1024,
            "exit_code": process.returncode,
            "artifacts_sha256": {name: file_hash(output / name) for name in artifacts}}


def summarize(samples):
    wall = [sample["wall_s"] for sample in samples]
    memory = [sample["peak_rss_mib"] for sample in samples]
    return {
        "median_wall_s": median(wall),
        "p95_wall_s": quantiles(wall, n=20, method="inclusive")[18],
        "median_peak_rss_mib": median(memory),
        "max_peak_rss_mib": max(memory),
        "trials": samples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--reference-pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--cpu", type=int, help="pin both revisions to this logical CPU")
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.error("the reproducible CPU-affinity and peak-RSS measurement requires Linux")
    if args.trials < 3:
        parser.error("use at least three measured trials per revision")
    available = os.sched_getaffinity(0)
    cpu = min(available) if args.cpu is None else args.cpu
    if cpu not in available:
        parser.error("the selected logical CPU is outside this process's affinity mask")
    os.sched_setaffinity(0, {cpu})

    root = Path(__file__).resolve().parents[1]
    variants = {"baseline": args.baseline_root.resolve(), "candidate": root}
    if variants["baseline"] == root:
        parser.error("use a separate checkout of the baseline revision")
    output = args.output.resolve()
    output.mkdir(parents=True)
    (output / "benchmarks").mkdir()
    for name in (GUARDED, VENDOR):
        (output / name).write_bytes((root / name).read_bytes())
    guarded = json.loads((output / GUARDED).read_text(encoding="utf-8"))
    margin_limit = guarded["drive"]["current_limit_a"] * guarded["reference_current_fraction"]
    drive = guarded["drive"] | {"current_limit_a": margin_limit}
    definitions = {}
    for case in CASES:
        if case != "vendor_envelope":
            cfg = output / f"{case}.json"
            settings = json.dumps(drive | guarded["drive_cases"][case], indent=2)
            cfg.write_text(settings, encoding="utf-8")
            definitions[case] = file_hash(cfg)

    env = os.environ | {"MPLBACKEND": "Agg", "MPLCONFIGDIR": str(output / "mpl-cache"),
                        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    data = args.measured_run.resolve()
    reference = args.reference_pdf.resolve()
    report = {
        "platform": platform.platform(), "python": platform.python_version(), "logical_cpu": cpu,
        "versions": {name: version(name) for name in ("motulator", "numpy", "scipy", "matplotlib")},
        "revisions": {name: subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path,
                                                     text=True).strip()
                      for name, path in variants.items()},
        "guarded_protocol_sha256": file_hash(output / GUARDED),
        "vendor_protocol_sha256": file_hash(output / VENDOR),
        "drive_configs_sha256": definitions,
        "fit_summary_sha256": file_hash(data / "fit/summary.json"),
        "reference_pdf_sha256": file_hash(reference),
        "samples_per_revision": args.trials, "warmups_per_revision": 1,
        "scope": "host process wall time including imports, applicable plotting, and export",
        "cases": {},
    }
    for case, (exit_code, artifacts) in CASES.items():
        samples = {name: [] for name in variants}
        original = None
        for repetition in range(-1, args.trials):
            order = list(variants)
            if repetition % 2 == 1:
                order.reverse()
            for name in order:
                folder = output / f"{case}-{name}-{repetition}"
                cli = command(case, variants[name], data, output, reference, folder)
                sample = trial(cli, folder, env, exit_code, artifacts)
                if original is None:
                    original = sample["artifacts_sha256"]
                elif sample["artifacts_sha256"] != original:
                    raise RuntimeError(f"baseline and candidate evidence differ: {folder}")
                if repetition >= 0:
                    samples[name].append(sample)
        report["cases"][case] = {name: summarize(records) for name, records in samples.items()}
        print(f"{case}: identical outputs across both revisions", flush=True)
        (output / "timing.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
