"""Zhou variable-step flux observer: bounded source and native electrical evidence."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, verify_source

DOI = "10.3390/electronics15194502"
PDF_SHA = "5976879ea5eb7824f5660a9194b067a6e913576ea6932af3377073cd851e99e2"
PDF_SIZE = 74978292
R, L, PSI, P, T, BUS = 0.035, 0.000085, 0.0059, 5, 0.0001, 24.0
W = P * 1200 * math.tau / 60
MOTOR = MotorParameters(R, L, L, PSI, P, 0.0001, 0.00001)
GMIN, GMAX, GCOMP = 40000.0, 100000.0, 50300.0
TEXT = "Eq20: xn=x+ts*(u-r*i+g/2*(x-l*i)*(psi**2-(x-l*i)**2-(z-l*j)**2))."
D = hashlib.sha256


def compiler():
    h = D(TEXT.encode()).hexdigest()
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " typed Eq20",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    expr = "x+ts*(u-r*i+g/2*(x-l*i)*(psi**2-(x-l*i)**2-(z-l*j)**2))"
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zhou-variable-flux",
            source_sha256=h,
            period_s=T,
            assumptions=["One stationary axis of source Eq20."],
            inputs={
                "x": "V*s",
                "z": "V*s",
                "i": "A",
                "j": "A",
                "u": "V",
                "r": "V/A",
                "l": "V*s/A",
                "g": "1/V**2/s**3",
                "psi": "V*s",
                "ts": "s",
            },
            parameters={},
            states={},
            equations=[
                dict(
                    name="xn",
                    expr=expr,
                    unit="V*s",
                    anchor=dict(page=1, start=0, end=len(TEXT), sha256=h),
                )
            ],
            outputs={"xn": "xn"},
            updates={},
        ),
        src,
    )


def pin(path):
    if path.stat().st_size != PDF_SIZE:
        raise ValueError("source PDF byte count mismatch")
    with path.open("rb") as f:
        h = D()
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
        if h.hexdigest() != PDF_SHA:
            raise ValueError("source PDF digest mismatch")
    try:
        ingest_source(path, citation=DOI)
    except ValueError as e:
        return str(e)
    raise ValueError("reviewed source was above strict importer cap")


def objective(x, i):
    return 0.5 * (PSI**2 - abs(x - L * i) ** 2) ** 2


def advance(x, i, u, g, r=R, inductance=L):
    eta = x - inductance * i
    return x + T * (u - r * i + 0.5 * g * eta * (PSI**2 - abs(eta) ** 2))


def update_gain(g, delta, epsilon):
    if not GMIN <= g <= GMAX or epsilon < 0 or not all(map(math.isfinite, (g, delta, epsilon))):
        raise ValueError("invalid gain or threshold")
    if delta > 0:
        raw = 0.8 * g
    elif -epsilon < delta <= 0:
        raw = 1.1 * g
    else:
        raw = g
    return max(GMIN, min(GMAX, raw))


def exact_ab(i, u, t):
    a = R / L
    decay = math.exp(-a * T)
    return (
        i * decay
        + u / R * (-math.expm1(-a * T))
        - 1j * W * PSI / L * cmath.exp(1j * W * t) * (cmath.exp(1j * W * T) - decay) / (a + 1j * W)
    )


def load(k):
    return 0.0 if k < 20000 or k >= 95000 else 0.2 if k < 45000 or k >= 70000 else 0.4


def current_target(load_nm):
    return load_nm / (1.5 * P * PSI)


def source_numbers():
    conventional = [53.2, 51.3, -51.2, -49.4]
    proposed = [39.7, 39.0, -38.4, -39.2]
    c_angle = [17.5, 17.3, -14.0, -12.1]
    p_angle = [11.3, 12.2, -7.6, -7.4]
    c_speed_guard = [5.8, 6.3, 5.2, 5.9]
    p_speed_guard = [4.9, 5.0, 4.6, 5.4]
    c_angle_guard = [3.2, 2.8, 2.4, 2.9]
    p_angle_guard = [2.4, 3.0, 2.2, 2.6]

    def intervals(x, y, dx, dy):
        return [abs(a) - da - (abs(b) + db) for a, b, da, db in zip(x, y, dx, dy, strict=True)]

    return dict(
        table11_fixed=[35.44, 8.18, 1.03, 0.107, 5.81],
        table11_variable=[31.61, 3.40, 0.01, 0.095, 1.53],
        table12_speed_percent=[
            100 * (1 - abs(b / a)) for a, b in zip(conventional, proposed, strict=True)
        ],
        table12_angle_percent=[
            100 * (1 - abs(b / a)) for a, b in zip(c_angle, p_angle, strict=True)
        ],
        speed_conservative_separation_rpm=intervals(
            conventional, proposed, c_speed_guard, p_speed_guard
        ),
        angle_conservative_separation_deg=intervals(c_angle, p_angle, c_angle_guard, p_angle_guard),
        rated_peak_current_a=current_target(1.27),
        conditional_torque_at_15a_nm=1.5 * P * PSI * 15,
        conditional_torque_at_15arms_nm=1.5 * P * PSI * 15 * math.sqrt(2),
        imc_kp=2600 * L,
        imc_ki=2600 * R,
    )


def numerical_negative():
    # Source Eq20 with zero input at standstill and no current: correct amplitude
    # gives zero objective at every angle, including wrong angle.
    x = complex(-PSI, 0)
    g = GMIN
    eps = 0.01 * objective(x, 0j)
    return dict(
        opposite_angle_rad=math.pi,
        opposite_stays=advance(x, 0j, 0j, g) == x,
        opposite_objective=objective(x, 0j),
        epsilon_zero=eps,
        zero_delta_gain=update_gain(g, 0, eps),
        zero_state_stays=advance(0j, 0j, 0j, GMAX) == 0j,
        radial_eigenvalue_at_nominal_gain=1 - T * GMAX * PSI**2,
        angle_eigenvalue_at_standstill=1.0,
    )


def native(n=110000):
    pi = CurrentPIParameters(0.22, 90.55, 0.22, 90.55, BUS / math.sqrt(3), 15.0, 2600.0)
    state = CurrentPIState()
    i = np.zeros(2)
    applied = 1j * W * PSI
    cfg = SimpleNamespace(w=W, h=T)
    branches = []
    for init in ("zero", "opposite", "offset"):
        for mode in ("fixed", "compromise", "adaptive", "adaptive_next"):
            for epoch in ("prior_applied", "future_command"):
                x = {"zero": 0j, "opposite": -PSI + 0j, "offset": PSI * cmath.exp(0.3j) * 1.2}[init]
                branches.append(
                    dict(
                        init=init,
                        mode=mode,
                        epoch=epoch,
                        x=x,
                        g=GCOMP if mode == "compromise" else GMAX,
                        epsilon=0.01 * objective(x, 0j),
                        angle_sq=0.0,
                        max_angle=0.0,
                        gain_sum=0.0,
                        gain_min=GMAX,
                        below_max=0,
                        load_window_max=[0.0] * 4,
                        trace=[],
                    )
                )
    max_native = 0.0
    max_compiler = 0.0
    clipped = 0
    compiled = compiler()
    for k in range(n):
        t = k * T
        rot = cmath.exp(1j * W * t)
        ab = complex(*i) * rot
        target = current_target(load(k))
        out = current_control_step(
            pi,
            state,
            reference_d_a=0.0,
            reference_q_a=target,
            measured_d_a=float(i[0]),
            measured_q_a=float(i[1]),
            period_s=T,
            feedforward_d_v=-W * L * i[1],
            feedforward_q_v=W * (L * i[0] + PSI),
        )
        state = out.next_state
        command = complex(out.vd_v, out.vq_v) * rot
        clipped += int(out.voltage_limited)
        # The assumed one-cycle issued-voltage hold is applied over [k,k+1].
        ref = exact_ab(ab, applied, t)
        new = advance_electrical(cfg, MOTOR, i, t, applied.real, applied.imag, 2)
        ab_new = complex(*new) * cmath.exp(1j * W * (t + T))
        max_native = max(max_native, abs(ab_new - ref))
        for b in branches:
            x, g = b["x"], b["g"]
            u = applied if b["epoch"] == "prior_applied" else command
            # Compare two objective epochs, never select an author convention from outcome.
            xn = advance(x, ab, u, g)
            if k % 1000 == 0:
                got = compiled.step(
                    {
                        "x": x.real,
                        "z": x.imag,
                        "i": ab.real,
                        "j": ab.imag,
                        "u": u.real,
                        "r": R,
                        "l": L,
                        "g": g,
                        "psi": PSI,
                        "ts": T,
                    }
                )["outputs"]["xn"]
                max_compiler = max(max_compiler, abs(got - xn.real))
            gn = (
                update_gain(
                    g,
                    objective(xn, ab_new if b["mode"] == "adaptive_next" else ab)
                    - objective(x, ab),
                    b["epsilon"],
                )
                if b["mode"].startswith("adaptive")
                else g
            )
            eta = xn - L * ab_new
            angle = cmath.phase(eta * cmath.exp(-1j * W * (t + T)))
            b["angle_sq"] += angle**2
            b["max_angle"] = max(b["max_angle"], abs(angle))
            for j, start in enumerate((20000, 45000, 70000, 95000)):
                if start <= k < start + 2000:
                    b["load_window_max"][j] = max(b["load_window_max"][j], abs(angle))
            b["gain_sum"] += g
            b["gain_min"] = min(b["gain_min"], g)
            b["below_max"] += int(g < GMAX)
            if k % 1000 == 0 or k == n - 1:
                b["trace"].append([k + 1, angle, g, abs(eta)])
            b["x"], b["g"] = xn, gn
        i, applied = new, command
    rows = []
    for b in branches:
        rows.append(
            dict(
                init=b["init"],
                mode=b["mode"],
                epoch=b["epoch"],
                angle_rms_rad=math.sqrt(b["angle_sq"] / n),
                max_angle_rad=b["max_angle"],
                mean_gain=b["gain_sum"] / n,
                min_gain=b["gain_min"],
                below_max_ticks=b["below_max"],
                load_window_max_deg=[math.degrees(a) for a in b["load_window_max"]],
                trace=b["trace"],
            )
        )
    return dict(
        held_intervals=n,
        observer_epochs=n * len(rows),
        independent_max_a=max_native,
        compiler_max_wb=max_compiler,
        command_clamps=clipped,
        branches=rows,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rejection = pin(args.pdf)
    result = dict(
        doi=DOI,
        pdf_sha256=PDF_SHA,
        pdf_bytes=PDF_SIZE,
        strict_ingest_rejection=rejection,
        source=source_numbers(),
        negative=numerical_negative(),
        native=native(),
        scope=(
            "Conditional fixed-speed current-target proxy, prior applied stationary voltage hold; "
            "no source startup, speed loop, PLL, hardware, or original raw waveform."
        ),
        scientific_acceptance=False,
    )
    raw = (
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    receipt = dict(
        doi=DOI,
        pdf_sha256=PDF_SHA,
        entry_sha256=D(Path(__file__).read_bytes()).hexdigest(),
        result_sha256=D(raw).hexdigest(),
    )
    with args.output.open("xb") as f:
        f.write(raw)
    with args.output.with_suffix(".receipt.json").open("x") as f:
        f.write(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n")
    print(receipt["result_sha256"])


if __name__ == "__main__":
    main()
