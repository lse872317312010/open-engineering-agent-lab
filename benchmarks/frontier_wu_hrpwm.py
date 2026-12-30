"""Wu & Wu source-scoped serializer and conditional locked-rotor PI quantization audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.3390/act14040181"
SOURCE = "https://mdpi-res.com/d_attachment/actuators/actuators-14-00181/article_deploy/actuators-14-00181.pdf"
PDF_SHA = "2a108c4321aa77e714f72f4e13734e228bd5fb84e4e0d86f09d27fb4151fa3c6"
PERIOD, DT, STEP = 16000, 5, 0.8e-9
PWM = PERIOD * STEP
VDC, KP, KI = 48.0, 11.849, 3081.6
L_LINE, R_LINE = 0.00121, 0.47
TABLE = (
    (100, 2.8, 1.5, 46),
    (200, 4.4, 1.5, 64),
    (300, 4.1, 1.7, 59),
    (400, 4.0, 1.6, 60),
    (500, 4.3, 1.9, 56),
)
TEXT = (
    "Wu & Wu DOI 10.3390/act14040181, source Eq21-24 PI d/q gain. "
    "Continuous PI: u=Kp*e+Ki*integral(e); conditional rectangular update "
    "z_next=z+Ki*Ts*e, u=Kp*e+z_next (selected implementation, source not explicit)."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_pdf(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size != 37468741:
        raise ValueError("wrong original PDF identity")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    if h.hexdigest() != PDF_SHA:
        raise ValueError("wrong original PDF identity")


def compare(n):
    if type(n) is not int or not 2 * DT - 1 <= n <= PERIOD - 2 * DT:
        raise ValueError("compare outside source dead-time window")
    up = n // 2
    down = (n + 1) // 2 + 8
    return up, down, up + DT, down - DT


def byte(count, edge, ascending):
    """Independent decoder of appendix comparator truth table, LSB first."""
    q, r = divmod(edge, 8)
    if count < q:
        return 0
    if count > q:
        return 255
    return ((255 << r) & 255) if ascending else (255 >> r)


def edges(n):
    up, down, up_dt, down_dt = compare(n)
    # Inspect only transition blocks and neighboring blocks; all other blocks
    # are mathematically constant by the comparator ordering.
    blocks = set()
    for asc, a, b in ((True, up, up_dt), (False, down, down_dt)):
        for x in (a, b):
            for c in range(x // 8 - 1, x // 8 + 2):
                if 0 <= c < PERIOD // 16 if asc else 1 <= c <= PERIOD // 16:
                    blocks.add((asc, c))
    # Independent interval identities from intended width.
    start = up + DT
    stop = PERIOD - (n + 1) // 2
    mismatch = 0
    literal_eq19_conflicts = 0
    for asc, c in blocks:
        high = byte(c, up_dt if asc else down, asc)
        low = 255 ^ byte(c, up if asc else down_dt, asc)
        for bit in range(8):
            t = c * 8 + bit if asc else PERIOD // 2 + (PERIOD // 16 - c) * 8 + bit
            exact_h = start <= t < stop
            exact_l = t < up or t >= stop + DT
            mismatch += int(bool(high & (1 << bit)) != exact_h)
            mismatch += int(bool(low & (1 << bit)) != exact_l)
            # Printed Eq19 uses undelayed high-bit comparator, while Eq18/20
            # use delayed count. Report overlapping/missing predicates.
            if not asc:
                pred = (c < down_dt // 8, c == down // 8, c > down_dt // 8)
                literal_eq19_conflicts += int(sum(pred) != 1)
    return mismatch, literal_eq19_conflicts, len(blocks) * 8


def timing_audit():
    err = conflicts = bits = affected = 0
    for n in range(2 * DT - 1, PERIOD - 2 * DT + 1):
        m, c, b = edges(n)
        err += m
        conflicts += c
        bits += b
        affected += int(c > 0)
    return dict(
        valid_commands=PERIOD - 4 * DT + 2,
        audited_boundary_bits=bits,
        appendix_interval_mismatches=err,
        literal_eq19_ambiguous_commands=affected,
        literal_eq19_ambiguous_bits=conflicts,
        ideal_positive_width_slope_ps=-800.0,
        ideal_negative_width_slope_ps=800.0,
        ideal_positive_intercept_us=12.796,
        ideal_negative_intercept_ns=-4.0,
        table4_measured_positive_slope_ps=[-800.01, -800.01],
        table4_measured_negative_slope_ps=[800.0, 800.0],
        table4_measured_negative_intercept_ns=[-4.1226, -4.1302],
        common_serializer_latency_ns=3 * 6.4,
    )


def compile_pi(ts):
    digest = sha(TEXT.encode())
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    eqs = (("zdn", "zd+ki*ts*ed"), ("zqn", "zq+ki*ts*eq"), ("ud", "kp*ed+zdn"), ("uq", "kp*eq+zqn"))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="wu-conditional-pi",
            source_sha256=digest,
            period_s=ts,
            assumptions=["Conditional rectangular PI integral update."],
            inputs=dict(ed="A", eq="A"),
            parameters=dict(
                kp=dict(value=KP, unit="V/A"),
                ki=dict(value=KI, unit="V/A/s"),
                ts=dict(value=ts, unit="s"),
            ),
            states={k: dict(unit="V", initial=0.0) for k in ("zd", "zq")},
            equations=[dict(name=n, expr=e, unit="V", anchor=anchor) for n, e in eqs],
            outputs=dict(ud="ud", uq="uq"),
            updates=dict(zd="zdn", zq="zqn"),
        ),
        source,
    )


def clocks():
    return dict(
        pwm_s=PWM,
        cic_output_spacing_s=256 / 20e6,
        ethernet_spacing_s=1 / 40000,
        cic_group_delay_s=3 * (256 - 1) / (2 * 20e6),
        line_Ts_from_Kp_s=L_LINE / (3 * KP),
        line_Ts_from_Ki_s=R_LINE / (3 * KI),
        half_line_Ts_from_Kp_s=L_LINE / (6 * KP),
        half_line_Ts_from_Ki_s=R_LINE / (6 * KI),
        inferred_L_if_pwm_H=KP * 3 * PWM,
        inferred_R_if_pwm_ohm=KI * 3 * PWM,
        fine_width_tick_V=VDC * STEP / PWM,
        stated_coarse_width_tick_V=VDC * 6.4e-9 / PWM,
        symmetric_coarse_width_tick_V=VDC * 12.8e-9 / PWM,
    )


def native_case(ref, resolution, periods):
    from types import SimpleNamespace

    import numpy as np

    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.foc import average_svpwm
    from oeal.models.pmsm import MotorParameters
    from oeal.transforms import clarke

    ts = PWM * periods
    model = compile_pi(ts)
    state = model.initial_state
    x = np.zeros(2)
    oracle = x.copy()
    integ = np.zeros(2)
    r, inductance = R_LINE / 2, L_LINE / 2
    # Standstill, symmetric star line-to-phase assumption, flux/inertia inactive.
    motor = MotorParameters(r, inductance, inductance, 0.0997 / (1.5 * 5 * math.sqrt(2)), 5, 0.001)
    e = math.exp(-r * ts / inductance)
    target = np.array([0.0, ref])
    samples = []
    error = 0.0
    pi_error = 0.0
    voltage_error = 0.0
    for k in range(600):
        cmd = model.step(dict(ed=float(target[0] - x[0]), eq=float(target[1] - x[1])), state)
        v = np.array([cmd["outputs"]["ud"], cmd["outputs"]["uq"]])
        integ += KI * ts * (target - x)
        pi_error = max(pi_error, float(np.max(np.abs(v - (KP * (target - x) + integ)))))
        state = cmd["state"]
        if np.linalg.norm(v) > VDC / math.sqrt(3):
            raise ValueError("unexpected saturation, not source-reproduced")
        _, _, duties = average_svpwm(*v, VDC)
        q = np.rint(np.asarray(duties) * PWM / resolution) * resolution / PWM
        if np.min(q) < DT / PERIOD or np.max(q) > 1 - DT / PERIOD:
            raise ValueError("unexpected dead-time boundary")
        vd, vq, _ = clarke(*(VDC * q))
        voltage_error = max(voltage_error, math.hypot(vd - v[0], vq - v[1]))
        x = advance_electrical(SimpleNamespace(w=0.0, h=ts), motor, x, k * ts, vd, vq, 8)
        oracle = e * oracle + (1 - e) * np.array([vd, vq]) / r
        error = max(error, float(np.max(np.abs(x - oracle))))
        samples.append(float(x[1]))
    tail = np.array(samples[-150:])
    return dict(
        ref_mA=ref * 1000,
        resolution_ps=resolution * 1e12,
        control_periods=periods,
        ticks=len(samples),
        tail_q_pp_mA=float(np.ptp(tail)) * 1000,
        tail_q_mean_mA=float(tail.mean()) * 1000,
        max_native_error_A=error,
        max_pi_error_V=pi_error,
        max_voltage_quantization_error_V=voltage_error,
        model_sha=document_hash(model.description),
    )


def replay(path):
    verify_pdf(path)
    native = [
        native_case(ref / 1000, res, periods)
        for ref, *_ in TABLE
        for res in (STEP, 6.4e-9, 12.8e-9)
        for periods in (1, 2)
    ]
    return dict(
        doi=DOI,
        pdf_sha256=PDF_SHA,
        source=SOURCE,
        timing=timing_audit(),
        clocks=clocks(),
        original_table6=[
            dict(
                ref_mA=ref,
                coarse_pp_mA=coarse,
                fine_pp_mA=fine,
                reported_pct=reported,
                calculated_pct=100 * (1 - fine / coarse),
            )
            for ref, coarse, fine, reported in TABLE
        ],
        original_fig15=dict(
            ref_frequency_Hz=5,
            amplitude_mA=10,
            offset_mA=30,
            reported_coarse_pp_mA=4,
            reported_fine_pp_mA=2,
        ),
        conditional_native=native,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
        limitation="Conditional sampled average-voltage model, not source measured ripple; "
        "unknown rotor operating point/ADC epoch/PI timing/dead-time diode behavior.",
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    args = p.parse_args(argv)
    print(json.dumps(replay(args.pdf), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
