"""Solve the public slotted field at each chosen trajectory's worst scored speed error."""

import argparse
import json
from pathlib import Path

import numpy as np
from p9_hold_field import capture, verify
from p9_target_loop import sha

ARCHIVE = Path(__file__).with_name("assets") / "p9-resistance-field.zip"


def witnesses(primary):
    for case, temp in (("Bpos", 25), ("Bneg", 65), ("Cpos", 25), ("Cneg", 65)):
        key = f"{case}-{temp}C-500ns-fitted_pole"
        folder = primary / key
        trace = folder / "signals.npz"
        score = json.loads((folder / "score.json").read_bytes())
        if sha(trace) != score["signals_sha256"] or score["substeps"] != 1:
            raise ValueError("unverified field excitation")
        with np.load(trace, allow_pickle=False) as data:
            first = 601
            tick = first + int(
                np.argmax(abs(data["speed_rad_s"][first:] - data["speed_ref_rad_s"][first:]))
            )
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
        yield key, tick, row, score["signals_sha256"]


def run(primary, archive, output, solver=None):
    if solver is not None:
        capture(primary, solver, archive, witnesses)
    result = verify(primary, archive, witnesses)
    result["schema"] = "oeal.p9.resistance-native.v1"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--primary", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--archive", type=Path, default=ARCHIVE)
    cli.add_argument("--solver", type=Path)
    a = cli.parse_args()
    run(a.primary, a.archive, a.output, a.solver)
