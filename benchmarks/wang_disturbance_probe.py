"""Wang Fig.7 input and measurement disturbance ports: independent native replay."""

import argparse
import cmath
import math
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from benchmarks.wang_rst_binding import DOI, H, L, MOTOR, P, RS, SOURCE, coefficients, specification
from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source
from oeal.studies import stream

TICKS = 160
IMPULSE = 10


def trial(hz, design, port):
    if port not in ("issued_voltage", "sensor"):
        raise ValueError("unknown disturbance port")
    _a, b, c, t, S, R, _ = coefficients(hz, design)
    source = ingest_source(
        SOURCE, citation=DOI + " independent derivation", source_kind="transcription",
    )
    spec = specification(source, hz, design)
    doc = generate_algorithm(spec, source)
    model = compile_model(spec, source)
    state = model.initial_state
    w = math.tau * hz
    ff = -c / b
    limit = 400 / math.sqrt(3)
    held = ff * cmath.exp(-1j * w * H)
    native = np.zeros(2)
    numerator = (0j, 0j, *([b * s for s in S] if port == "issued_voltage" else [-b * r for r in R]))
    denominator = np.polynomial.polynomial.polymul([1, -t], [1, -3 * P, 3 * P * P, -P**3])
    # Independently evaluate rational transfer function in causal lag form.
    direct = []
    amplitude = 1j if port == "issued_voltage" else .1j
    for k in range(TICKS):
        target = sum(co * amplitude for j, co in enumerate(numerator) if k - j == IMPULSE)
        target -= sum(
            denominator[j] * direct[k - j] for j in range(1, min(len(denominator), k + 1))
        )
        direct.append(target)
    # Wrong replacement by reduced reference denominator, not a legitimate disturbance model.
    wrong_den = (1, -3 * P, 3 * P * P, -P**3)
    wrong = []
    for k in range(TICKS):
        target = sum(co * amplitude for j, co in enumerate(numerator) if k - j == IMPULSE)
        target -= sum(wrong_den[j] * wrong[k - j] for j in range(1, min(len(wrong_den), k + 1)))
        wrong.append(target)
    case = Case(RS, L, hz, H, 1, 0)
    samples, rows, cmds = [], [], []
    for k in range(TICKS):
        i = complex(*native)
        disturbance = amplitude if k == IMPULSE else 0j
        sensed = i + disturbance if port == "sensor" else i
        sample = dict(rd=0., rq=0., id=sensed.real, iq=sensed.imag)
        out = model.step(sample, state)
        state = out["state"]
        u = complex(out["outputs"]["cmdd"], out["outputs"]["cmdq"])
        total = u + ff + (disturbance if port == "issued_voltage" else 0j)
        if abs(total) >= limit:
            raise ValueError("candidate requires unsaturated voltage")
        rows.append([k * H, i.real, i.imag, sensed.real, sensed.imag, u.real, u.imag,
                     total.real, total.imag, direct[k].real, direct[k].imag,
                     wrong[k].real, wrong[k].imag, abs(i - direct[k]), abs(i - wrong[k])])
        samples.append(sample)
        cmds.append(u)
        native = advance_electrical(case, MOTOR, native, k * H, held.real, held.imag, 32)
        staged = total * cmath.exp(1j * w * k * H)
        held = complex(*average_svpwm(staged.real, staged.imag, 400.)[:2])
    cols, replay, receipt = run_generated(doc, source, {"inputs": samples})
    d, q = (cols.index("output." + axis) for axis in ("cmdd", "cmdq"))
    return dict(doi=DOI, port=port, hz=hz, design=design, status="bounded_disturbance",
        max_native_error_a=max(row[13] for row in rows),
        incorrect_denominator_error_a=max(row[14] for row in rows),
        max_replay_error_v=max(abs(complex(row[d], row[q]) - cmd)
                               for row, cmd in zip(replay, cmds, strict=True)),
        closed_loop_admission="blocked", scientific_acceptance="not_evaluated",
        source_sha256=source["source_sha256"], pipeline_receipt=receipt,
        sequence={"inputs": samples},
        scope="Synthetic fixed-speed 400V, one tick voltage/sensor impulse. "
        "No parameter mismatch or actuator saturation; not paper disturbance waveform.",
        trace=stream("time_s native_d_a native_q_a sensed_d_a sensed_q_a cmd_d_v cmd_q_v "
            "total_d_v total_q_v rational_d_a rational_q_a wrong_d_a wrong_q_a "
            "native_error_a wrong_error_a".split(), rows,
            "Controller sample at k; synthetic impulse issued k into plant command "
            "or sensor feedback; applied plant voltage held from previous tick."))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    ledger = args.output / "ledger"
    ledger.mkdir()
    summary = []
    for hz in (50, 200):
        for design in (1, 2):
            for port in ("issued_voltage", "sensor"):
                record = trial(hz, design, port)
                digest = record_ledger_object(ledger, record)
                _write_json(args.output / f"{hz}-{design}-{port}.json", record)
                summary.append({k: v for k, v in record.items() if k not in
                                ("trace", "sequence", "pipeline_receipt")} | dict(digest=digest))
    _write_json(args.output / "summary.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
