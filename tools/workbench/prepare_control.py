"""Rerun the two pinned OEAL research benchmarks in isolated source trees."""

import hashlib
import io
import json
import platform
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "outputs/workbench-analysis/control"
RUNS = {
    "hu": (
        "efdba38bba9c462304f4f2969c6c83f326613100",
        "reproduce_hu_fscd",
        "b5b4ec5481c8f7af0c9dbd018e60949d13d3ad90",
    ),
    "sfra": (
        "5992408d2a708f6d0cf3c4adfebb961840c42129",
        "sfra_loop_measurement",
        "f842e6416a203bfc47c2a5ea430692cbbd62e912",
    ),
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def run_pinned(name):
    ref, module, blob = RUNS[name]
    bench = "benchmarks/" + module + ".py"
    if git("rev-parse", f"{ref}:{bench}").decode().strip() != blob:
        raise ValueError("Unexpected benchmark source")
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        files = git("archive", "--format=zip", ref, "src/oeal", bench)
        with zipfile.ZipFile(io.BytesIO(files)) as archive:
            archive.extractall(tmp)
        runner = (
            "import sys,runpy; sys.path[:0]=['src','benchmarks']; "
            f"sys.argv=[{bench!r}, '--output', sys.argv[1]]; "
            f"runpy.run_module({module!r},run_name='__main__')"
        )
        subprocess.run(
            [sys.executable, "-I", "-c", runner, str(out)],
            cwd=tmp,
            stdout=subprocess.DEVNULL,
            check=True,
        )
        if name == "hu":
            # The benchmark already defines these responses. Use the exact grid and tuning.
            subprocess.run([sys.executable, "-I", "-c", NOMINAL, str(out)], cwd=tmp, check=True)
    return json.loads((out / "summary.json").read_text("utf8"))


NOMINAL = """
import sys
sys.path[:0]=['src','benchmarks']
from pathlib import Path
import numpy as np
import reproduce_hu_fscd as h
for hz in [125.,7000*10/60]:
    m=h.Case(.3,.0008,hz,50e-6,2,1)
    f=h.frequency_grid(m.ts)
    hu=h.closed_paper(h.paper_loop(m,f,True))[:,1,1]
    target=h.crossing(f,hu,1/np.sqrt(2))[0]
    pi=h.closed_pi(m,f,h.match_pi(m,target))[:,1,1]
    np.savetxt(Path(sys.argv[1])/f'nominal-{hz:.3f}.csv',
               np.column_stack([f,abs(pi),np.angle(pi),abs(hu),np.angle(hu)]),
               header='frequency_hz,pi_abs,pi_phase_rad,hu_abs,hu_phase_rad',delimiter=',')
"""


def load_curve(path):
    data = np.loadtxt(path, delimiter=",")
    if not np.isfinite(data).all() or not np.all(np.diff(data[:, 0]) > 0):
        raise ValueError(path)
    return data.T.tolist()


def injection_records(sfra):
    """Keep the four archived steady records in their original controller epochs."""
    records = []
    for file in sorted((OUT / "sfra").glob("example-*-axis-*.csv")):
        with file.open(encoding="utf8") as f:
            headers = f.readline().strip().split(",")
            data = np.loadtxt(f, delimiter=",")
        ticks = np.arange(1600, 3200)
        if (
            headers[:2] != ["sample_tick", "u_tick"]
            or data.shape != (len(ticks), len(headers))
            or not np.isfinite(data).all()
            or not np.array_equal(data[:, 0], ticks)
            or not np.array_equal(data[:, 1], ticks)
        ):
            raise ValueError(f"Invalid SFRA sample epochs: {file}")
        role, _, axis = file.stem.removeprefix("example-").split("-")
        records.append(
            {
                "file": file.name,
                "role": role,
                "axis": "dq"[int(axis)],
                "frequency_hz": 2500,
                "op": "forward",
                "beta": 1.0,
                "amplitude": 0.05,
                "head": ["time_s", *headers[2:]],
                "samples": [(ticks * sfra["limits"]["ts_s"]).tolist(), *data[:, 2:].T.tolist()],
            }
        )
    if len(records) != 4:
        raise ValueError("Missing SFRA injection records")
    return records


def main():
    hu = run_pinned("hu")
    sfra = run_pinned("sfra")
    if not hu["checks_passed"] or len(hu["step_cases"]) != 12:
        raise ValueError("Hu benchmark gate failed")
    steps = []
    for case in hu["step_cases"]:
        hz, scale = case["electrical_hz"], case["inductance_scale"]
        filename = f"step-{hz:.3f}hz-{scale:.1f}-{case['controller']}.csv"
        data = load_curve(OUT / "hu" / filename)
        if not np.isclose(np.max(np.abs(data[1][5:])), case["peak_d_a"], atol=1e-15, rtol=1e-12):
            raise ValueError(filename)
        steps.append(dict(case, file=filename, samples=data))
    files = ["paper_fig6_reconstruction.csv", "nominal-125.000.csv", "nominal-1166.667.csv"]
    result = {
        "commits": {k: v[0] for k, v in RUNS.items()},
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "hu": hu,
        "steps": steps,
        "sfra": sfra,
        "injections": injection_records(sfra),
        "responses": {f: load_curve(OUT / "hu" / f) for f in files},
        "sha256": {
            f.relative_to(OUT).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(OUT.glob("*/*"))
            if f.suffix in (".csv", ".json")
        },
    }
    data = HERE / "data"
    data.mkdir(exist_ok=True)
    (data / "control.json").write_text(
        json.dumps(result, allow_nan=False, separators=(",", ":")), encoding="utf8"
    )
    print("12 paired traces, 3 frequency grids, 3 SFRA operating points")
    print("RK4 vs exact maximum current difference / A", hu["max_exact_vs_rk4_current_a"])
    print("Nominal bandwidth relative error", hu["max_relative_q_bandwidth_mismatch"])
    print(
        "SFRA maximum absolute residual",
        max(
            run["max_analytic_error"]
            for case in sfra["spinning"].values()
            for tone in case["tones"].values()
            for run in tone["runs"].values()
        ),
    )


if __name__ == "__main__":
    main()
