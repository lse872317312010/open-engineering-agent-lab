"""Independent current-clock reconstruction and formal equilibrium implications."""

import argparse
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from kahsay_checks import peak, require
from kahsay_loop import CASES, INNER, parameters

from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def proof():
    version = subprocess.check_output(["lean", "--version"], text=True).strip()
    require(version.startswith("Lean (version 4.29.0,"), "requires Lean 4.29")
    log = subprocess.check_output(["lean", "Boundaries.lean"], cwd=HERE, text=True)
    axioms = {}
    for line in log.splitlines():
        hit = re.fullmatch(r"'KahsaySynthetic\.(\w+)' depends on axioms: \[([^\]]*)\]", line)
        require(hit is not None and hit[1] not in axioms, "unexpected proof report")
        axioms[hit[1]] = hit[2].split(", ")
        require(set(axioms[hit[1]]) <= {"propext", "Classical.choice", "Quot.sound"}, "axioms")
    require(set(axioms) == {"overload", "lowBus", "scaledTerms"}, "incomplete proof set")
    return dict(version=version, axioms=axioms, file_sha256=sha(HERE/"Boundaries.lean"),
                scope="Static necessary conditions with explicit current assumptions only.")


def current_check(case, inner):
    """Reconstruct limits, dq PI, decoupling and both memory updates from stored sensors."""
    p = parameters(case)
    motor, current = p["motor"], p["current_pi"]
    a = dict(zip(INNER, inner.T, strict=True))
    dt = p["foc"]["control_period_s"]
    limit = current["current_limit_a"]
    vlim = current["voltage_limit_v"]
    req = a["iq_request_a"][:-1]
    id_, iq = a["id_a"][:-1], a["iq_a"][:-1]
    we = a["motor_speed_rad_s"][:-1]*motor["pole_pairs"]
    ed, eq = -id_, np.clip(req, -limit, limit)-iq
    zd = a["integral_d_v"][:-1] + current["ki_d_v_per_as"]*dt*ed
    zq = a["integral_q_v"][:-1] + current["ki_q_v_per_as"]*dt*eq
    pi = (current["kp_d_v_per_a"]*ed + zd) + 1j*(current["kp_q_v_per_a"]*eq + zq)
    fd = -we*motor["q_inductance_h"]*iq
    fq = we*(motor["d_inductance_h"]*id_ + motor["flux_linkage_wb"])
    raw = pi+fd+1j*fq
    expected = raw*(vlim/np.maximum(vlim, abs(raw)))
    reported = a["vd_v"][:-1]+1j*a["vq_v"][:-1]
    gain = -math.expm1(-current["tracking_rate_per_s"]*dt)
    memory = a["integral_d_v"][1:]+1j*a["integral_q_v"][1:]
    voltage_residual = peak(reported-expected)
    memory_residual = peak(memory-(zd+1j*zq+gain*(expected-raw)))
    no_tracking = peak(memory-(zd+1j*zq))
    missing_ff = peak(reported-pi*(vlim/np.maximum(vlim, abs(pi))))
    limited = abs(raw) > vlim
    np.testing.assert_array_equal(a["voltage_limited"][:-1], limited)
    require(voltage_residual < 1e-10 and memory_residual < 1e-10, "PI witness mismatch")
    require(missing_ff > 1., "missing decoupling negative control")
    if np.any(limited):
        require(no_tracking > .01, "missing back-calculation negative control")
    return dict(
        current_updates=len(req), voltage_error_v=voltage_residual, memory_error_v=memory_residual,
        no_decoupling_error_v=missing_ff, no_back_calculation_error_v=no_tracking,
        measured_current_above_reference_limit_ticks=int(np.sum(np.hypot(id_, iq) > limit+1e-9)),
        minimum_id_a=float(np.min(id_)), last_iq_a=float(a["iq_a"][-1]),
    )


def evaluate(root):
    result = read_json(root/"result.json")
    require(set(result["runs"]) == set(CASES), "incomplete case matrix")
    runs = {}
    for name, case in CASES.items():
        path = root/(name+".npz")
        data = result["runs"][name]
        require(data["inner"]["sha256"] == sha(path), "inner digest")
        require(data["inner"]["columns"] == INNER and data["parameters"] == parameters(case),
                "inconsistent hardware")
        with np.load(path, allow_pickle=False) as raw:
            runs[name] = current_check(case, raw["samples"])
    return dict(doi=result["doi"], main=result["main"], result_sha256=sha(root/"result.json"),
                witness_sha256=sha(Path(__file__)), proof=proof(), runs=runs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", required=True, type=Path, help="run.py output root")
    ap.add_argument("--report", required=True, type=Path)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    report = evaluate(args.output)
    if args.verify:
        require(read_json(args.report) == report, "witness mismatch")
    else:
        _write_json(args.report, report)
    print(json.dumps(report, indent=2, allow_nan=False))
