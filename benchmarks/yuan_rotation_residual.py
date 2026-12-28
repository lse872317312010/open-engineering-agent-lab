"""Coordinate receipt for a hypothetical PIN back-calculation, not gain identification."""

import argparse
import cmath
import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.foc import average_svpwm
from oeal.paper_pipeline import _write_json
from oeal.transforms import inverse_park, park

DOI = "10.1109/TIE.2025.3567673"
H = .0001
POLES = 4


def probe():
    rows = []
    # Figure 7 is reported to use back-calculation. Eq.19 rotates the total
    # internal voltage and EMF; this experiment only checks the coordinate map.
    for rpm in (0, 400, -400, 1100, -1100):
        w = math.tau * POLES * rpm / 60
        rotation = 2 * w * H
        for command in (2 + 3j, 120 + 80j):
            for theta in (0., .4):
                emitted = complex(*inverse_park(command.real, command.imag, rotation + theta))
                alpha, beta, _ = average_svpwm(emitted.real, emitted.imag, 48.)
                saturated = complex(alpha, beta)
                post = complex(*park(saturated.real, saturated.imag, theta))
                before = post * cmath.exp(-1j * rotation)
                residual_internal = before - command
                residual_post = post - command * cmath.exp(1j * rotation)
                corrected = residual_post * cmath.exp(-1j * rotation)
                rows.append(dict(rpm=rpm, theta_rad=theta, pre_rotation_rad=rotation,
                    command_v=[command.real, command.imag],
                    saturated_v=[saturated.real, saturated.imag],
                    clipped=abs(command) > 48 / math.sqrt(3),
                    corrected_error_v=abs(residual_internal - corrected),
                    incorrect_epoch_error_v=abs(residual_post - residual_internal),
                    residual_internal_v=[residual_internal.real, residual_internal.imag]))
    return dict(doi=DOI, status="coordinate_witness", scientific_acceptance="not_evaluated",
       closed_loop_admission="blocked", scope="Synthetic command and circular limit; "
       "if an internal PIN state consumes a residual from post-rotation voltage, "
       "the residual must be inverse-rotated; no claimed author anti-windup state or gain.",
       rows=rows, max_corrected_error_v=max(x["corrected_error_v"] for x in rows),
       max_incorrect_epoch_error_v=max(x["incorrect_epoch_error_v"] for x in rows))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    record = probe()
    ledger = args.output / "ledger"
    ledger.mkdir()
    print(record_ledger_object(ledger, record), record["max_corrected_error_v"],
          record["max_incorrect_epoch_error_v"])
    _write_json(args.output / "evidence.json", record)


if __name__ == "__main__":
    main()
