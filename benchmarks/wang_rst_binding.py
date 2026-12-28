"""Bounded Wang RST algorithm binding and native electrical replay."""

import argparse
import cmath
import hashlib
import math
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.current_control import radial_limit
from oeal.models import MotorParameters
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source
from oeal.studies import stream

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/wang_rst_binding.md"
DOI = "10.1631/FITEE.1601390"
H, RS, L, PSI, P = .0001, .171, .003521, .0913, .5464
MOTOR = MotorParameters(RS, L, L, PSI, 1, 1.)


def coefficients(hz, design):
    if hz not in (50, 200) or design not in (1, 2):
        raise ValueError("outside fixed evidence fixture")
    w = math.tau * hz
    decay = math.exp(-RS * H / L)
    a = decay * cmath.exp(-1j * w * H)
    b = -math.expm1(-RS * H / L) / RS * cmath.exp(-2j * w * H)
    c = -1j * w * PSI * (1 - a) / (RS + 1j * w * L)
    t = a if design == 1 else decay
    s1 = 1 + a - t - 3 * P
    s2 = t * P**3 / a
    r0 = (3 * P**2 + 3 * t * P - s2 + s1 + a * (s1 - 1)) / b
    r1 = (-P**3 - 3 * t * P**2 + s2 + a * (s2 - s1)) / b
    S = (1, s1 - 1, s2 - s1, -s2)
    R = (r0, r1)
    T = ((r0 + r1) / (1 - t), -t * (r0 + r1) / (1 - t))
    return a, b, c, t, S, R, T


def specification(source, hz, design):
    _, _, _, _, S, R, T = coefficients(hz, design)
    params, states, equations, updates = {}, {}, [], {}
    text = source["pages"][0]["text"]

    def eq(name, unit, expr, prefix):
        start = text.index(prefix)
        end = text.index("\n", start)
        equations.append(dict(name=name, unit=unit, expr=expr, anchor=dict(
            page=1, start=start, end=end,
            sha256=hashlib.sha256(text[start:end].encode()).hexdigest())))
    for prefix, coeffs, unit in (("S", S[1:], "1"), ("R", R, "V/A"), ("T", T, "V/A")):
        for k, value in enumerate(coeffs, start=int(prefix == "S")):
            for axis, val in (("d", value.real), ("q", value.imag)):
                params[f"{prefix}{k}{axis}"] = dict(unit=unit, value=val)
    terms = [("T0", "r", 1), ("T1", "oldr", 1), ("R0", "i", -1),
             ("R1", "oldi", -1), ("S1", "u1", -1), ("S2", "u2", -1), ("S3", "u3", -1)]
    def mul(co, sig, axis):
        return (f"({co}d*{sig}d-{co}q*{sig}q)" if axis == "d" else
                f"({co}d*{sig}q+{co}q*{sig}d)")

    for axis in ("d", "q"):
        expr = "".join(("+" if sign > 0 else "-") + mul(co, sig, axis)
                       for co, sig, sign in terms).lstrip("+")
        eq("cmd" + axis, "V", expr, "Real axis:" if axis == "d" else "Imaginary axis:")
        for name, value, unit in (("oldr", "r", "A"), ("oldi", "i", "A"), ("u1", "cmd", "V"),
                                  ("u2", "u1", "V"), ("u3", "u2", "V")):
            name, value = name + axis, value + axis
            states[name] = dict(unit=unit, initial=0.0)
            eq("copy" + name, unit, value, "Atomic old-state update:")
            updates[name] = "copy" + name
    return dict(schema="oeal.algorithm-spec/1", id=f"wang-rst-{hz}-{design}",
                source_sha256=source["source_sha256"], period_s=H,
                assumptions=["Fixed speed SPMSM, unsaturated, old-state atomic recurrence",
                             "Independent derivation; exact equilibrium compensation in simulation",
                ],
                inputs=dict(rd="A", rq="A", id="A", iq="A"), parameters=params,
                states=states, equations=equations, outputs=dict(cmdd="cmdd", cmdq="cmdq"),
                updates=updates)


def reference(k):
    # Synthetic held steps; mixed axes exercise complex coefficient signs.
    return (0j if k < 10 else 6j if k < 80 else 12j if k < 150 else
            6j if k < 220 else 0j) + (0.2 if 100 <= k < 200 else 0)


def probe(source, hz, design, bus=400., n=300):
    if not isinstance(n, int) or isinstance(n, bool) or n < 13:
        raise ValueError("fixture requires at least 13 ticks")
    if not math.isfinite(bus) or bus <= 0:
        raise ValueError("bus must be finite positive")
    a, b, c, t, S, R, T = coefficients(hz, design)
    spec = specification(source, hz, design)
    doc = generate_algorithm(spec, source)
    model = compile_model(spec, source)
    state = model.initial_state
    w = math.tau * hz
    ff = -c / b
    limit = bus / math.sqrt(3)
    if abs(ff) >= limit:
        return doc, {"inputs":[]}, dict(status="blocked_equilibrium_voltage",
            electrical_hz=hz, design=design, bus_v=bus, limit_v=limit,
            required_equilibrium_v=abs(ff), rows=0, scientific_acceptance="not_evaluated")
    inputs, trace, commands = [], [], []
    native = np.zeros(2)
    delayed = ff * cmath.exp(-1j * w * H)
    old_command = 0j
    analytic = 0j
    case = Case(RS, L, hz, H, 1, 0)
    refs = [reference(k) for k in range(n)]
    impulse = [0., 0.] + [(1 - P)**3 * math.comb(j + 2, 2) * P**j for j in range(n)]
    reduced = np.convolve(refs, impulse)[:n]
    poly = np.polynomial.polynomial.polymul([1, -a], S)
    poly[2:4] += b * np.array(R)
    target = np.polynomial.polynomial.polymul([1, -t], [1, -3 * P, 3 * P**2, -P**3])
    metrics = dict(bezout_error=float(np.max(np.abs(poly - target))), native_error_a=0.,
                   reduced_error_a=0., ocr_negative_error_a=0., max_command_v=0.)
    for k, r in enumerate(refs):
        i = complex(*native)
        sample = dict(rd=r.real, rq=r.imag, id=i.real, iq=i.imag)
        out = model.step(sample, state)
        u = complex(out["outputs"]["cmdd"], out["outputs"]["cmdq"])
        total = u + ff
        if abs(total) >= limit:
            return doc, {"inputs": inputs}, dict(status="blocked_command_voltage",
                electrical_hz=hz, design=design, bus_v=bus, limit_v=limit,
                required_command_v=abs(total), rows=len(trace), rejected_tick=k,
                scientific_acceptance="not_evaluated")
        staged = complex(*radial_limit(total.real, total.imag, limit)) * cmath.exp(1j * w * H * k)
        metrics["native_error_a"] = max(metrics["native_error_a"], abs(i - analytic))
        metrics["reduced_error_a"] = max(metrics["reduced_error_a"], abs(i - reduced[k]))
        wrong = (reduced[k] - t * (reduced[k - 1] if k else 0j)) / (1 - t)
        metrics["ocr_negative_error_a"] = max(
            metrics["ocr_negative_error_a"], abs(wrong - reduced[k]),
        )
        metrics["max_command_v"] = max(metrics["max_command_v"], abs(total))
        trace.append([k * H, r.real, r.imag, i.real, i.imag, reduced[k].real, reduced[k].imag,
                      u.real, u.imag, ff.real, ff.imag, total.real, total.imag,
                      delayed.real, delayed.imag])
        state = out["state"]
        inputs.append(sample)
        commands.append(u)
        native = advance_electrical(case, MOTOR, native, k * H, delayed.real, delayed.imag, 32)
        analytic = a * analytic + b * (old_command + ff) + c
        delayed = staged
        old_command = u
    seq = {"inputs": inputs}
    cols, rows, receipt = run_generated(doc, source, seq)
    d, q = (cols.index("output." + name) for name in ("cmdd", "cmdq"))
    metrics["replay_error_v"] = max(abs(complex(row[d], row[q]) - u)
                                     for row, u in zip(rows, commands, strict=True))
    metrics["voltage_margin_v"] = limit - metrics["max_command_v"]
    passed = (metrics["native_error_a"] < 1e-7 and metrics["reduced_error_a"] < 1e-7
              and metrics["bezout_error"] < 1e-12 and metrics["ocr_negative_error_a"] > .01
              and metrics["replay_error_v"] < 1e-12 and metrics["voltage_margin_v"] > 0)
    return doc, seq, dict(status="bounded_fixture_passed" if passed else "fixture_failed",
                doi=DOI, source_manifest=source, description=doc["description"],
                pipeline_receipt=receipt,
                electrical_hz=hz, design=design, bus_v=bus, limit_v=limit, metrics=metrics,
                period_s=H, rows=n, closed_loop_admission="blocked",
                scientific_acceptance="not_evaluated",
                scope="Synthetic exact-EMF-compensated fixed-speed unsaturated SPMSM; "
                      "no anti-windup, disturbance, hardware or paper waveform admission.",
                trace=stream(
                    ("time_s ref_d_a ref_q_a native_d_a native_q_a reduced_d_a reduced_q_a "
                     "cmd_d_v cmd_q_v feed_d_v feed_q_v total_d_v total_q_v "
                     "applied_alpha_v applied_beta_v").split(),
                    trace, "Current/reference sampled at k; total command issued k, applied "
                    "stationary voltage is from k-1; current at k+1 not shown in same row.",
                ))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = ingest_source(
        SOURCE, citation="Wang et al., DOI " + DOI + ", Eqs. 15–23; independent derivation",
        source_kind="transcription",
    )
    ledger = args.output / "ledger"
    ledger.mkdir()
    records = []
    for hz in (50, 200):
        for design in (1, 2):
            for bus in (400., 48.):
                doc, seq, evidence = probe(source, hz, design, bus)
                case = args.output / f"{hz}-{design}-{int(bus)}"
                case.mkdir()
                for name, data in (
                    ("source", source), ("spec", doc["specification"]), ("generated", doc),
                    ("sequence", seq), ("evidence", evidence),
                ):
                    _write_json(case / (name + ".json"), data)
                digest = record_ledger_object(ledger, evidence)
                records.append(dict(case=case.name, digest=digest, status=evidence["status"],
                                    metrics=evidence.get("metrics", {})))
    _write_json(args.output / "summary.json", records)
    print(records)
    return int(any(r["status"] != ("bounded_fixture_passed" if r["case"].endswith("-400")
                                  else "blocked_equilibrium_voltage") for r in records))


if __name__ == "__main__":
    raise SystemExit(main())
