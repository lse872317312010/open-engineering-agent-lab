"""Full 0-3 s 5-microsecond native-step sensitivity, same sensors and control periods."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from kahsay_loop import CASES, CONFIG, INNER, OUTER, SPEED_DT, execute

from oeal.foc import FOCConfig
from oeal.paper_pipeline import _write_json

FINE_DT = FOCConfig().integration_step_s
CASES_CHECKED = ("nominal", "overload")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def differences(coarse, fine):
    if not np.array_equal(coarse[:, 0], fine[:, 0]):
        raise ValueError("mismatched clocks")
    delta = np.max(np.abs(coarse-fine), axis=0)
    return {col: float(value) for col, value in zip(OUTER, delta, strict=True)}


def report(output, baseline=None):
    if baseline is None:
        output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    result = dict(coarse_step_s=CONFIG.integration_step_s, fine_step_s=FINE_DT,
                  current_clock_s=CONFIG.control_period_s, delay_ticks=CONFIG.delay_samples,
                  speed_clock_s=SPEED_DT, outer_columns=OUTER, inner_columns=INNER,
                  code={p: sha(here/p) for p in ("precision.py", "kahsay_loop.py")},
                  scope="Synthetic paired full-grid step convergence. Same clocks and limits.",
                  runs={})
    for name in CASES_CHECKED:
        path = output/(name+".npz")
        if baseline is None:
            coarse, _ = execute(CASES[name])
            fine, inner = execute(CASES[name], h=FINE_DT)
            np.savez_compressed(path, outer=fine, inner=inner)
        else:
            coarse = np.loadtxt(baseline/(name+".csv"), delimiter=",", skiprows=1)
            with np.load(path, allow_pickle=False) as stored:
                fine, inner = stored["outer"], stored["inner"]
        if not np.array_equal(inner[::10], fine[:, :len(INNER)]):
            raise ValueError("speed/current stream mismatch")
        metrics = differences(coarse, fine)
        result["runs"][name] = dict(sha256=sha(path), rows=len(fine), current_rows=len(inner),
                                    outer_max_abs_delta=metrics)
    if baseline is None:
        _write_json(output/"result.json", result)
    elif json.loads((output/"result.json").read_text()) != result:
        raise ValueError("step convergence check changed")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify-against", type=Path, help="coarse run.py output root")
    args = ap.parse_args()
    print(json.dumps(report(args.output, args.verify_against), indent=2, allow_nan=False))
