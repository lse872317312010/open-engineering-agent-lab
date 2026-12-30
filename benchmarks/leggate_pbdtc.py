"""Source-scoped ideal PWM edge benchmark, not a physical-drive reproduction."""

from __future__ import annotations

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
import sys
from pathlib import Path

import numpy as np

from oeal import algorithm_model, foc, paper_source
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.paper_source import verify_source

DOI = "10.1109/41.564157"
JOURNAL_URL = (
    "https://citeseerx.ist.psu.edu/document?"
    "doi=223e4a6d548f377ac8477b1681926602b3e5a9bc&repid=rep1&type=pdf#page=5"
)
AUTHOR_DRAFT_URL = (
    "https://www.researchgate.net/publication/"
    "3217238_Pulse-based_dead-time_compensator_for_PWM_voltage_inverters"
)
SOURCE_TEXT = (
    "Leggate and Kerkman, IEEE TIE 44(2):191-197 (1997), DOI 10.1109/41.564157; Penn St"
    "ate CiteSeerX final text pp191-197; author manuscript on R.J.Kerkman ResearchGate "
    "different formatting and CR branch.\nSection II: positive current upper OFF->ON out"
    "put delays by Td; upper ON->OFF unaffected. Negative current upper ON->OFF output "
    "delays by Td, upper OFF->ON unaffected. Never remove blanking interval.\nSection II"
    "I/V: center PWM, update upper on compare at start/down-count, off compare at midpo"
    "int/up-count. If current positive and down, u_on = u_on+Td; if negative and up, u_"
    "off=u_off-Td; other two branches unchanged. In compare-counter time, positive incr"
    "ement on down count means physical earlier rising edge. At zero current or crossin"
    "g within dead-time interval, ideal diode-state assumption invalid; guard rather th"
    "an guess.\nSection VII: 2us dead time, 4/10kHz carrier, 10Hz fundamental, 10hp 460V"
    "ac induction load rated18A peak; dc bus/model/actual waveform samples absent. Fig1"
    "0 one p.u.=62.5V line-neutral peak. Normalized synthetic SVPWM, imposed current an"
    "d no motor dynamics here.\nAuthor manuscript Mode0 carrier-rate CR only: symmetric "
    "widening/narrowing by half Td gives same width but shifts pulse by half Td even wi"
    "th stable polarity. Separate comparator, not journal final implementation.\n"
)
SOURCE_SHA256 = "844e90a30da0cecc47a85cfaa7f7bf766795b83d2fde9f3681237b3677bfc747"
CARRIERS_HZ = (4000, 10000)
AMPLITUDES = (0.2, 0.57)
CURRENT_PHASES = (0.17, 1.2)
METHODS = ("none", "PBDTC_TCR", "CR_author_draft")
SIGN_EPOCHS = ("oracle", "reload")
TD = 2e-6
FUNDAMENTAL_HZ = 10.0
W = 2 * math.pi * FUNDAMENTAL_HZ
OFFSETS = (0, -2 * math.pi / 3, 2 * math.pi / 3)
FIELDS = (
    "carrier_Hz",
    "amplitude",
    "phase_rad",
    "method",
    "sign_epoch",
    "cycle",
    "phase_index",
    "duty",
    "ideal_rise_s",
    "ideal_fall_s",
    "command_rise_s",
    "command_fall_s",
    "actual_rise_s",
    "actual_fall_s",
    "sign_down",
    "sign_up",
    "sign_at_rise",
    "sign_at_fall",
    "status",
)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _anchor(prefix):
    start = SOURCE_TEXT.index(prefix)
    end = SOURCE_TEXT.index("\n", start)
    return dict(page=1, start=start, end=end, sha256=_sha(SOURCE_TEXT[start:end].encode()))


def _model(fc, method):
    if fc not in CARRIERS_HZ or method not in ("PBDTC_TCR", "CR_author_draft"):
        raise ValueError("unsupported source carrier or compare variant")
    if _sha(SOURCE_TEXT.encode()) != SOURCE_SHA256:
        raise ValueError("source transcription digest mismatch")
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": "Leggate and Kerkman DOI 10.1109/41.564157, journal online text "
            "and separate coauthor-uploaded draft. Manually typed technical transcription.",
            "source_kind": "transcription",
            "source_sha256": SOURCE_SHA256,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
        }
    )
    if method == "PBDTC_TCR":
        equations = ("on_compare+td*pos_down", "off_compare-td*neg_up")
        inputs = {"pos_down": "1", "neg_up": "1"}
        anchor = _anchor("Section III/V")
    else:
        equations = ("on_compare+td*sign_down/2", "off_compare+td*sign_down/2")
        inputs = {"sign_down": "1"}
        anchor = _anchor("Author manuscript Mode0")
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": f"leggate-1997-{method.lower().replace('_', '-')}-{fc}hz",
        "source_sha256": SOURCE_SHA256,
        "period_s": 1 / fc,
        "assumptions": [
            "ideal gate/diode state, constant current polarity through blanking",
            "down-counter compare increment means earlier rising edge",
            "TCR has distinct carrier-start and half-carrier sign epochs",
            "CR is author-draft-only and uses one down decision; carrier-start in reload mode",
            "host validates both half-cycle directions and minimum pulse margins",
        ],
        "inputs": {"on_compare": "s", "off_compare": "s", **inputs},
        "parameters": {"td": {"unit": "s", "value": TD}},
        "states": {},
        "equations": [
            dict(name=name, unit="s", expr=expr, anchor=anchor)
            for name, expr in zip(("on_new", "off_new"), equations, strict=True)
        ],
        "outputs": {"on_new": "on_new", "off_new": "off_new"},
        "updates": {},
    }
    return compile_model(spec, source)


def _sign(t, offset, phase):
    value = math.cos(W * t + offset + phase)
    return 0 if abs(value) < 1e-12 else (1 if value > 0 else -1)


def _stable(t0, t1, offset, phase):
    # TD << half electrical period; two crossings cannot fit in one window.
    a, b = _sign(t0, offset, phase), _sign(t1, offset, phase)
    return a != 0 and a == b


def _legal(start, mid, stop, a, b):
    # A sufficient, not necessary, ideal-model domain; no clipping or tiny pulse.
    return start + TD <= a < mid < b <= stop - TD and b - a > TD


def _compensate(method, model, a, b, down, up):
    if method not in METHODS or type(down) is not int or type(up) is not int:
        raise ValueError("invalid method or sign indicators")
    if down not in (-1, 1) or up not in (-1, 1):
        raise ValueError("zero/unknown sign is outside the component domain")
    if method == "none":
        return a, b
    inputs = {"on_compare": -float(a), "off_compare": float(b)}
    if method == "PBDTC_TCR":
        inputs.update(pos_down=float(down > 0), neg_up=float(up < 0))
    else:
        inputs.update(sign_down=float(down))
    out = model.step(inputs)["outputs"]
    # Independent physical-time reference uses a different form than the compiler.
    result = (-out["on_new"], out["off_new"])
    ref = (
        (a - TD * (down > 0), b - TD * (up < 0))
        if method == "PBDTC_TCR"
        else (a - down * TD / 2, b + down * TD / 2)
    )
    if max(abs(x - y) for x, y in zip(result, ref, strict=True)) > 1e-15:
        raise RuntimeError("compiler disagrees with physical-time compare rule")
    return result


def _gate_oracle(a, b, sa, sb):
    # Explicit complementary gate events and diode freewheel state.
    events = [(a, 0, 0), (a + TD, 1, 0), (b, 0, 0), (b + TD, 0, 1)]
    old, rise, fall = 0, None, None
    for index, (time_s, high, low) in enumerate(events):
        if high and low:
            raise RuntimeError("gate overlap")
        sign = sa if index < 2 else sb
        output = 1 if high or (not low and sign < 0) else 0
        if output != old:
            if output == 1:
                rise = time_s
            else:
                fall = time_s
            old = output
    if rise is None or fall is None or fall <= rise:
        raise RuntimeError("invalid physical output pulse")
    return rise, fall


def _integral(a, b):
    return (cmath.exp(-1j * W * a) - cmath.exp(-1j * W * b)) / (1j * W)


def _sequence(z):
    return (z[0] + z[1] * cmath.exp(2j * math.pi / 3) + z[2] * cmath.exp(-2j * math.pi / 3)) / 3


def run_case(fc, amplitude, phase, method, epoch, *, model=None, writer=None):
    """Replay bounded synthetic source conditions, retaining every failed pulse."""
    if (
        fc not in CARRIERS_HZ
        or amplitude not in AMPLITUDES
        or phase not in CURRENT_PHASES
        or method not in METHODS
        or epoch not in SIGN_EPOCHS
    ):
        raise ValueError("unsupported benchmark condition")
    if model is None and method != "none":
        model = _model(fc, method)
    ts = 1 / fc
    count = round(fc / FUNDAMENTAL_HZ)
    stats = dict(
        admitted_pulses=0,
        rejected_pulses=0,
        uncertain_crossing_pulses=0,
        sample_sign_mismatches=0,
        exact_edges=0,
        max_edge_oracle_difference_s=0.0,
        max_width_error_s=0.0,
        max_center_error_s=0.0,
    )
    q = np.zeros(3, dtype=complex)
    ideal_q = np.zeros(3, dtype=complex)
    for k in range(count):
        start = k * ts
        mid = start + ts / 2
        _, _, duties = average_svpwm(
            amplitude * math.cos(W * mid), amplitude * math.sin(W * mid), 1.0
        )
        for index, duty in enumerate(duties):
            if not math.isfinite(duty) or not 0 <= duty <= 1:
                raise RuntimeError("native SVPWM returned invalid duty")
            a, b = mid - duty * ts / 2, mid + duty * ts / 2
            offset = OFFSETS[index]
            sd = _sign(start if epoch == "reload" else a, offset, phase)
            su = _sign(mid if epoch == "reload" else b, offset, phase)
            ca = cb = aa = bb = sa = sb = None
            status = "admitted"
            if sd == 0 or su == 0:
                status = "zero_sign_at_decision"
            else:
                ca, cb = _compensate(method, model, a, b, sd, su)
                if not _legal(start, mid, start + ts, ca, cb):
                    status = "insufficient_pulse_or_compare_margin"
                elif not (
                    _stable(ca, ca + TD, offset, phase) and _stable(cb, cb + TD, offset, phase)
                ):
                    status = "polarity_crossing_in_blanking"
                else:
                    sa = _sign(ca, offset, phase)
                    sb = _sign(cb, offset, phase)
                    aa, bb = _gate_oracle(ca, cb, sa, sb)
                    ra, rb = ca + TD * (sa > 0), cb + TD * (sb < 0)
                    residual = max(abs(aa - ra), abs(bb - rb))
                    if residual > 1e-15:
                        raise RuntimeError("gate oracle disagrees with delayed edge reference")
                    stats["max_edge_oracle_difference_s"] = max(
                        stats["max_edge_oracle_difference_s"], residual
                    )
                    stats["max_width_error_s"] = max(
                        stats["max_width_error_s"], abs((bb - aa) - (b - a))
                    )
                    stats["max_center_error_s"] = max(
                        stats["max_center_error_s"], abs((aa + bb - a - b) / 2)
                    )
                    mismatch = sd != sa or su != sb
                    exact = abs(aa - a) < 1e-12 and abs(bb - b) < 1e-12
                    stats["sample_sign_mismatches"] += mismatch
                    stats["exact_edges"] += exact
                    stats["admitted_pulses"] += 1
                    if method == "PBDTC_TCR" and not mismatch and not exact:
                        raise RuntimeError("TCR fails despite correct edge polarity")
                    q[index] += _integral(aa, bb)
                    ideal_q[index] += _integral(a, b)
            if status == "insufficient_pulse_or_compare_margin":
                stats["rejected_pulses"] += 1
            elif status != "admitted":
                stats["uncertain_crossing_pulses"] += 1
            if writer is not None:
                writer.writerow(
                    [
                        fc,
                        amplitude,
                        phase,
                        method,
                        epoch,
                        k,
                        index,
                        duty,
                        a,
                        b,
                        ca,
                        cb,
                        aa,
                        bb,
                        sd,
                        su,
                        sa,
                        sb,
                        status,
                    ]
                )
    if (
        stats["admitted_pulses"] + stats["rejected_pulses"] + stats["uncertain_crossing_pulses"]
        != count * 3
    ):
        raise RuntimeError("pulse ledger incomplete")
    v = _sequence(q * 2 * FUNDAMENTAL_HZ)
    v0 = _sequence(ideal_q * 2 * FUNDAMENTAL_HZ)
    if abs(v0) <= 1e-15:
        raise RuntimeError("undefined admitted-subset fundamental ratio")
    ratio = v / v0
    return dict(
        carrier_Hz=fc,
        modulation_voltage_over_bus=amplitude,
        imposed_current_phase_rad=phase,
        method=method,
        sign_mode=epoch,
        voltage_fundamental_ratio=abs(ratio),
        phase_error_rad=cmath.phase(ratio),
        paired_fundamental_error=abs(v - v0),
        **stats,
    )


def replay():
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    results, fingerprints = [], {}
    for fc in CARRIERS_HZ:
        models = {m: _model(fc, m) for m in METHODS if m != "none"}
        fingerprints.update({f"{fc}/{m}": c.description["spec_sha256"] for m, c in models.items()})
        for amplitude in AMPLITUDES:
            for phase in CURRENT_PHASES:
                for method in METHODS:
                    for epoch in SIGN_EPOCHS:
                        results.append(
                            run_case(
                                fc,
                                amplitude,
                                phase,
                                method,
                                epoch,
                                model=models.get(method),
                                writer=writer,
                            )
                        )
    trace = stream.getvalue()
    raw = trace.encode()
    receipt = {
        "schema": "oeal.leggate-edge-benchmark/1",
        "doi": DOI,
        "journal_url": JOURNAL_URL,
        "author_draft_url": AUTHOR_DRAFT_URL,
        "source_kind": "transcription",
        "source_sha256": SOURCE_SHA256,
        "source_pdf_binary_sha256": None,
        "native_source_file_sha256": {
            module.__name__: _sha(Path(module.__file__).read_bytes())
            for module in (algorithm_model, foc, paper_source)
        },
        "compiler_spec_sha256": fingerprints,
        "deadtime_s": TD,
        "fundamental_hz": FUNDAMENTAL_HZ,
        "bus": "normalized 1.0; source actual DC bus unconfirmed",
        "scope": "ideal complementary PWM edge/diode replay, not physical plant",
        "draft_caveat": "CR_author_draft is distinct from final journal TCR",
        "fundamental_caveat": "each method's own admitted pulse mask, not common mask",
        "sign_caveat": "oracle is ideal edge-time sign; reload is held from carrier "
        "start or midpoint; imposed synthetic sinusoidal current",
        "native_closed_loop": "not_evaluated",
        "scientific_validation": "not_independently_validated",
        "hardware_acceptance": "not_evaluated",
        "original_paper_numerical_reproduction": "not_evaluated",
        "cases": len(results),
        "trace_rows": sum(
            r["admitted_pulses"] + r["rejected_pulses"] + r["uncertain_crossing_pulses"]
            for r in results
        ),
        "trace_sha256": _sha(raw),
        "trace_bytes": len(raw),
        "results": results,
    }
    return receipt, trace


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--trace-only", action="store_true", help="emit complete CSV to stdout")
    action.add_argument("--verify", metavar="RECEIPT", help="verify JSON receipt; - reads stdin")
    parser.add_argument("--verify-trace", metavar="CSV", help="also verify exact saved trace bytes")
    args = parser.parse_args(argv)
    if args.verify_trace and not args.verify:
        parser.error("--verify-trace requires --verify")
    receipt, trace = replay()
    if args.verify:
        try:
            saved = (
                json.load(sys.stdin)
                if args.verify == "-"
                else json.loads(Path(args.verify).read_text(encoding="utf-8"))
            )
            if _json(saved) != _json(receipt):
                raise ValueError("receipt differs from independently recomputed result")
            if (
                args.verify_trace
                and _sha(Path(args.verify_trace).read_bytes()) != receipt["trace_sha256"]
            ):
                raise ValueError("trace SHA256 mismatch")
        except (OSError, ValueError, TypeError) as exc:
            parser.exit(1, f"verification failed: {exc}\n")
        print(
            _json(
                {
                    "verified": True,
                    "receipt_sha256": _sha(_json(receipt).encode()),
                    "trace_sha256": receipt["trace_sha256"],
                    "saved_trace_verified": bool(args.verify_trace),
                }
            )
        )
    elif args.trace_only:
        sys.stdout.write(trace)
    else:
        print(_json(receipt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
