"""Sample the native slotted motor at maximum backswing and first full-pitch passage."""

import argparse
import json
from pathlib import Path

import numpy as np
from p9_hold_field import capture, verify
from p9_target_loop import sha

ARCHIVE = Path(__file__).with_name("assets") / "p9-pitch-field.zip"


def witnesses(primary):
    for case, sign in (("Bpos", 1), ("Bneg", -1)):
        key = f"pitch-{case}-swing14"
        target = primary / key
        score = json.loads((target / "score.json").read_bytes())
        trace = target / "signals.npz"
        digest = sha(trace)
        if digest != score["signals_sha256"] or score["substeps"] != 1:
            raise ValueError("pitch waveform or dwell subdivision differs")
        with np.load(trace, allow_pickle=False) as data:
            theta = data["theta_rad"]
            travel = sign * np.rad2deg(theta - theta[0])
            crossings = np.flatnonzero(travel >= 15)
            end = int(crossings[0]) if crossings.size else int(np.argmax(travel))
            reverse = int(np.argmin(travel[: end + 1]))
            for tick in sorted({reverse, end}):
                row = {
                    k: float(data[k][tick])
                    for k in (
                        "theta_rad",
                        "torque_nm",
                        "flux_alpha_wb",
                        "flux_beta_wb",
                        "i_a_a",
                        "i_b_a",
                        "i_c_a",
                    )
                }
                yield key, tick, row, digest


def run(primary, archive, output, solver=None):
    if solver is not None:
        capture(primary, solver, archive, witnesses)
    result = verify(primary, archive, witnesses)
    result["schema"] = "oeal.p9.pitch-native.v1"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--primary", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--archive", type=Path, default=ARCHIVE)
    cli.add_argument("--solver", type=Path)
    a = cli.parse_args()
    run(a.primary, a.archive, a.output, a.solver)
