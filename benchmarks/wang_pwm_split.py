"""Source-bound Eq22/23 counterexample and separate Fig7-inspired PWM candidate."""

import cmath
import hashlib
import json
import math
from itertools import permutations
from pathlib import Path

from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/wang_pwm_split.md"
DOI = "10.3390/wevj14030064"
FIGURE = "https://mdpi-res.com/wevj/wevj-14-00064/article_deploy/html/images/wevj-14-00064-g007.png"
R, L, PSI, P = .38, .0032, .145, 2
BUS, PERIOD = 540., .0002
MOTOR = MotorParameters(R, L, L, PSI, P, 1.)


def specification(source):
    text = source["pages"][0]["text"]
    equations = []
    for name, prefix, expr in (
        ("Mp", "printed middle", "M+1-H"),
        ("Lp", "printed middle", "L+1-H"),
        ("d", "Equation 23", "Mp-Lp"),
        ("upper", "Equation 23", "1-d/2"),
        ("lower", "Equation 23", "Mp-d/2"),
        ("width", "Fig7 depicts", "upper-lower"),
        ("h", "Independent Figure-inspired", "H-L"),
        ("m", "Independent Figure-inspired", "M-L"),
        ("lo", "Independent Figure-inspired", "(h-m)/2"),
        ("hi", "Independent Figure-inspired", "(h+m)/2"),
    ):
        start = text.index(prefix)
        end = text.index("\n", start)
        equations.append(dict(name=name, unit="1", expr=expr, anchor=dict(
            page=1, start=start, end=end,
            sha256=hashlib.sha256(text[start:end].encode()).hexdigest())))
    return dict(schema="oeal.algorithm-spec/1", id="wang-pwm-split-interpretation",
                source_sha256=source["source_sha256"], period_s=PERIOD/2,
                assumptions=["H>M>L; duty sorted each half; each row independent."],
                inputs={"H": "1", "M": "1", "L": "1"}, parameters={}, states={},
                equations=equations, outputs={eq["name"]: eq["name"] for eq in equations},
                updates={})


def phase_order(duty):
    if len(duty) != 3 or not all(0 < x < 1 for x in duty) or len(set(duty)) != 3:
        raise ValueError("requires interior distinct duties")
    return tuple(sorted(range(3), key=lambda n: duty[n], reverse=True))


def voltage(duty):
    a, b, c = duty
    return BUS * complex((2*a-b-c)/3, (b-c)/math.sqrt(3))


def half_wave(duty, values, mode, upward=False):
    """Exact partition of one normalized triangular half; no tick approximation."""
    order = phase_order(duty)
    if mode == "conventional":
        intervals = [(0, x) for x in duty]
    elif mode == "printed_literal":
        intervals = [(0, 0)] * 3
        for n, span in zip(order, ((0, 1), (values["lower"], values["upper"]),
                                  (0, values["Lp"])), strict=True):
            intervals[n] = span
    elif mode == "candidate":
        intervals = [(0, 0)] * 3
        for n, span in zip(order, ((0, values["h"]), (values["lo"], values["hi"]),
                                  (0, 0)), strict=True):
            intervals[n] = span
    else:
        raise ValueError("unknown mode")
    boundaries = sorted({0., 1., *(x for span in intervals for x in span)},
                        reverse=not upward)
    segments = []
    for a, b in zip(boundaries[:-1], boundaries[1:], strict=True):
        c = (a+b)/2
        gates = tuple(int(lo < c < hi) for lo, hi in intervals)
        segments.append((abs(b-a)*PERIOD/2, gates))
    return segments


def average(segments):
    duration = sum(dt for dt, _ in segments)
    return sum(dt*voltage(s) for dt, s in segments)/duration


def edges(segments):
    return sum(sum(a != b for a, b in zip(s, next_s, strict=True))
               for (_, s), (_, next_s) in zip(segments[:-1], segments[1:], strict=True))


def trajectory(segments, speed, angle, native=True, i=1+2j):
    """Compare physical OEAL dq RK4 with independent exact stationary RL+rotating EMF."""
    w = P * speed*math.tau/60
    trace = [[0., i.real, i.imag]]
    t = 0.
    s = -R/L

    def derivative(time, current, u):
        rotor = angle+w*time
        x = current*cmath.exp(-1j*rotor)
        v = u*cmath.exp(-1j*rotor)
        dx = state_derivative(PMSMState(x.real, x.imag, w/P, rotor/P),
                              PMSMInput(v.real, v.imag), MOTOR)
        return (complex(dx.id_a, dx.iq_a)+1j*w*x)*cmath.exp(1j*rotor)

    for dt, gates in segments:
        u = voltage(gates)
        # Common subdivision grid makes trajectories directly comparable.
        for _ in range(16):
            h = dt/16
            if native:
                a = derivative(t, i, u)
                b = derivative(t+h/2, i+h*a/2, u)
                c = derivative(t+h/2, i+h*b/2, u)
                d = derivative(t+h, i+h*c, u)
                i += h*(a+2*b+2*c+d)/6
            else:
                e = math.exp(s*h)
                i = (e*i + math.expm1(s*h)/(s*L)*u
                     - 1j*w*PSI/L*cmath.exp(1j*(angle+w*t))
                     * (cmath.exp(1j*w*h)-e)/(1j*w-s))
            t += h
            trace.append([t, i.real, i.imag])
    return trace


def ideal_hold(i, u, angle, w, h):
    s = -R/L
    e = math.exp(s*h)
    return (e*i + math.expm1(s*h)/(s*L)*u
            - 1j*w*PSI/L*cmath.exp(1j*angle)
            * (cmath.exp(1j*w*h)-e)/(1j*w-s))


def ripple(trace, duty1, duty2, speed, angle=.4):
    """Sampled deviation from matching requested average-voltage trajectory."""
    w = P * speed*math.tau/60
    midpoint = ideal_hold(1+2j, voltage(duty1), angle, w, PERIOD/2)
    errors = []
    for t, a, b in trace:
        if t <= PERIOD/2:
            expected = ideal_hold(1+2j, voltage(duty1), angle, w, t)
        else:
            expected = ideal_hold(midpoint, voltage(duty2), angle+w*PERIOD/2,
                                  w, t-PERIOD/2)
        errors.append(complex(a, b)-expected)
    return max(map(abs, errors)), max(abs(e.real) for e in errors)


def probe():
    source = ingest_source(SOURCE, citation=DOI, source_kind="transcription")
    spec = specification(source)
    generated = generate_algorithm(spec, source)
    duties = tuple(permutations((.1, .3, .9))) + tuple(permutations((.05, .7, .95)))
    duties += tuple(permutations((.1, .4, .8))) + tuple(permutations((.1, .5, .9)))
    # Test same-rank repeated, changed duty, and changed rank between two samples.
    pairs = [(d, d) for d in duties] + [(duties[n], duties[(n+1) % len(duties)])
                                        for n in range(len(duties))]
    inputs = [dict(zip(("H", "M", "L"), sorted(d, reverse=True), strict=True))
              for pair in pairs for d in pair]
    cols, rows, receipt = run_generated(generated, source, {"inputs": inputs})
    output = [{name: row[cols.index("output."+name)] for name in spec["outputs"]}
              for row in rows]

    cases = []
    for n, (first, second) in enumerate(pairs):
        o1, o2 = output[2*n:2*n+2]
        same_rank = phase_order(first) == phase_order(second)
        for mode in ("conventional", "printed_literal", "candidate"):
            p1 = half_wave(first, o1, mode)
            p2 = half_wave(second, o2, mode, upward=True)
            seq = p1+p2
            err = max(abs(average(p1)-voltage(first)), abs(average(p2)-voltage(second)))
            for speed in (-13000, 8000, 13000):
                native = trajectory(seq, speed, .4)
                reference = trajectory(seq, speed, .4, native=False)
                max_ref = max(math.hypot(a[1]-b[1], a[2]-b[2])
                              for a, b in zip(native, reference, strict=True))
                ripple_ab, ripple_a = ripple(native, first, second, speed)
                cases.append(dict(case=n, first=first, second=second, same_rank=same_rank,
                                  mode=mode, speed_rpm=speed, mean_voltage_error_v=err,
                                  switch_edges=edges(seq), native_reference_max_a=max_ref,
                                  tracking_deviation_max_ab_a=ripple_ab,
                                  tracking_deviation_max_phase_a_a=ripple_a,
                                  dout_first=o1, dout_second=o2,
                                  segments=[[t, list(g)] for t, g in seq],
                                  native_trace=native, independent_trace=reference))
    summary = {}
    for mode in ("conventional", "printed_literal", "candidate"):
        group = [c for c in cases if c["mode"] == mode]
        summary[mode] = dict(
            mean_voltage_error_max_v=max(c["mean_voltage_error_v"] for c in group),
            native_reference_max_a=max(c["native_reference_max_a"] for c in group),
            fixed_rank_max_edges=max(c["switch_edges"] for c in group if c["same_rank"]),
            changed_rank_max_edges=max(c["switch_edges"] for c in group if not c["same_rank"]),
        )
    fixed = {(c["case"], c["speed_rpm"], c["mode"]): c for c in cases if c["same_rank"]}
    compare = [(c["tracking_deviation_max_phase_a_a"],
                fixed[(c["case"], c["speed_rpm"], "conventional")]
                ["tracking_deviation_max_phase_a_a"])
               for c in fixed.values() if c["mode"] == "candidate"]
    summary["candidate"]["fixed_rank_phase_a_deviation_improved"] = sum(a < b for a, b in compare)
    summary["candidate"]["fixed_rank_phase_a_deviation_worsened"] = sum(a > b for a, b in compare)
    summary["candidate"]["fixed_rank_phase_a_deviation_max_ratio"] = max(a/b for a,b in compare)
    assert summary["candidate"]["mean_voltage_error_max_v"] < 1e-10
    assert summary["printed_literal"]["mean_voltage_error_max_v"] > 10
    assert summary["candidate"]["fixed_rank_max_edges"] == 6
    assert max(v["native_reference_max_a"] for v in summary.values()) < 1e-7
    return dict(schema="oeal.wang-pwm-split-witness/1", doi=DOI, figure=FIGURE,
                generated=generated, pipeline_receipt=receipt,
                cases=cases, metrics=summary, evidence_level="model_simulated",
                scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
                scope="isolated carrier, independent synthetic duties, prescribed speed")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = probe()
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print(json.dumps(result["metrics"], indent=2))
