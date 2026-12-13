"""Recompute the paired fixed PWM study or re-score an existing run."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from bind_replay import materialize
from isolates import interventions


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--block", type=int, choices=range(4), help="one registered operating point")
    group.add_argument("--sweep", action="store_true", help="all four registered operating points")
    cli.add_argument(
        "--pair", type=int, choices=(1, 2, 4), help="coarse n for a single n to 2n pair"
    )
    cli.add_argument(
        "--angle", type=float, help="custom mechanical degrees, 0.001 degree resolution"
    )
    cli.add_argument("--seed", type=int, help="custom PCG64 seed as uint32")
    cli.add_argument("--direction", type=int, choices=(-1, 1))
    cli.add_argument("--out", type=Path, default=Path("pwm-replay"))
    cli.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    cli.add_argument("--full", action="store_true", help="save all native substeps, very large")
    cli.add_argument("--expect", type=Path, help="compare with the registered review.json")
    cli.add_argument(
        "--verify", action="store_true", help="verify existing traces instead of solving"
    )
    cli.add_argument(
        "--portable", action="store_true", help="use the cross-CPU reference envelopes"
    )
    a = cli.parse_args()
    custom = (a.angle, a.seed, a.direction)
    if any(v is not None for v in custom):
        if a.sweep or a.block is not None or any(v is None for v in custom):
            cli.error(
                "use --angle, --seed and --direction together, separately from registered blocks"
            )
        settings = dict(angle=a.angle, seed=a.seed, direction=a.direction)
    else:
        settings = {} if a.sweep else {"block": a.block if a.block is not None else 0}
    interventions(a.pair)
    if a.verify and a.full:
        cli.error("--full is a solver option")
    out = a.out.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        materialize(Path(sys.argv[0]).resolve(), root)
        sys.path.insert(0, str(root))
        from refinement import axes

        axes(settings)
        req = dict(
            settings=settings,
            pair=a.pair,
            jobs=a.jobs,
            verify=a.verify,
            full=a.full,
            expect=str(a.expect.resolve()) if a.expect else None,
            portable=a.portable,
        )
        (root / "request.json").write_text(json.dumps(req))
        if not a.verify:
            out.mkdir(parents=True, exist_ok=False)
        env = os.environ | dict(
            PYTHONPATH=str(root / "src"),
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
        )
        for file in ([] if a.verify else ["execute.py"]) + ["rescore.py"]:
            subprocess.run([sys.executable, "-B", file, str(out)], cwd=root, env=env, check=True)


if __name__ == "__main__":
    main()
