"""Run Li's source-bound ADRC on the OEAL coupled LC port. No production registration."""

import argparse
import csv
import math
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from benchmarks import li_lc_adrc as m
from benchmarks.paper_replay_evidence import archive_stream, digest, publish, replay
from oeal.algorithm_model import compile_model
from oeal.current_control import radial_limit
from oeal.models import PMSMState, lc_spmsm
from oeal.models.lc_spmsm import LCState

BASE = "83b1d5979d25245c1b502a1c8b1b190599795238"
N, STEPS = 240, 32
P, T = m.PLANT, m.T
COLUMNS = (
    "time_s omega_rad_s angle_rad ref_d_a ref_q_a iid_a iiq_a ufd_v ufq_v id_a iq_a "
    "adc_d_a adc_q_a issued_d_v issued_q_v latched_d_v latched_q_v cap_v "
    "applied_d_v applied_q_v observer_d_v observer_q_v "
    "end_iid_a end_iiq_a end_ufd_v end_ufq_v end_id_a end_iq_a "
    "exact_iid_a exact_iiq_a exact_ufd_v exact_ufq_v exact_id_a exact_iq_a "
    "start_j end_j input_j copper_j shaft_j balance_j "
    "peak_inverter_a peak_capacitor_v peak_motor_a voltage_limited tripped"
)
MEANING = (
    "kT sample of i_f. Issued enters the FIFO. The latched request is limited before the "
    "hold. End and exact are (k+1)T, integrated powers are J per interval. "
    "Omega is electrical, angle mechanical. Peaks include substep endpoints. "
    "Shaft work is positive at the mechanical output."
)


@dataclass(frozen=True)
class Trial:
    method: str = "zp"
    rpm: int = 0
    target_a: float = 5.0
    common: bool = False
    physical: bool = False
    delay: int = 1
    port: str = "applied"
    stationary: bool = False
    cap_v: float = m.V_MAX
    mismatch: str = ""
    scale: float = 1.0
    noise_a: float = 0.0


def cases():
    result = {"table_" + k: Trial(k) for k in m.TABLE2}
    result.update({"wide_" + k: Trial(k, target_a=0.1, common=True) for k in m.TABLE2})
    for rpm in (375, 750, 1125, 1500, -750):
        result["rpm_" + str(rpm)] = Trial(rpm=rpm)
    for k in ("lf", "cf", "ls", "r"):
        for ratio in (0.5, 2.0) if k == "r" else (0.7, 1.3):
            result[f"hat_{k}_{round(10 * ratio)}"] = Trial(mismatch=k, scale=ratio)
    return result | dict(
        restored=Trial(physical=True),
        two_beat=Trial(delay=2),
        stale=Trial(port="previous"),
        wrong_sensor=Trial(port="inverter"),
        clipped=Trial(cap_v=45.0),
        pre_limit=Trial(cap_v=45.0, port="latch"),
        fixed_word=Trial(rpm=1500, stationary=True),
        noisy=Trial(rpm=750, noise_a=0.01),
    )


def assumed(t):
    k, a = t.mismatch, t.scale
    if k == "lf":
        return replace(P, lf_h=P.lf_h * a)
    if k == "cf":
        return replace(P, cf_f=P.cf_f * a)
    if k == "ls":
        s = P.motor.d_inductance_h * a
        return replace(P, motor=replace(P.motor, d_inductance_h=s, q_inductance_h=s))
    if k == "r":
        return replace(
            P,
            rf_ohm=P.rf_ohm * a,
            motor=replace(P.motor, stator_resistance_ohm=P.motor.stator_resistance_ohm * a),
        )
    if k or a != 1:
        raise ValueError("unknown parameter perturbation")
    return P


def initial(rpm):
    speed = math.tau * rpm / 60
    w = P.motor.pole_pairs * speed
    uf = 1j * w * P.motor.flux_linkage_wb
    ii = 1j * w * P.cf_f * uf
    u = uf + (P.rf_ohm + 1j * w * P.lf_h) * ii
    return (
        w,
        LCState(PMSMState(0, 0, speed), ii.real, ii.imag, uf.real, uf.imag),
        np.array([u.real, u.imag]),
    )


def flow(w, stationary=False):
    """Independent simultaneous complex ZOH. Last channels are the voltage and constant."""
    from scipy.linalg import expm

    lf, rf, cf, ls, rs, psi = 0.0022, 0.5, 11e-6, 0.0065, 1.0, 0.086
    a = np.zeros((5, 5), complex)
    a[:3, :3] = np.array([[-rf, -1, 0], [1, 0, -1], [0, 1, -rs]]) / np.array([lf, cf, ls])[:, None]
    a[:3, :3] -= 1j * w * np.eye(3)
    a[0, 3] = 1 / lf
    a[2, 4] = -1j * w * psi / ls
    a[3, 3] = -1j * w if stationary else 0.0
    return expm(a * T)[:3]


def matrix_check(d, x, v, y, u, ref):
    """Single independent observer form, using the prior for both realizations."""
    lead = d.gain if d.predictive else d.phi @ d.gain
    delta = np.outer(lead, y - x[0])
    nx = d.phi @ x + np.outer(d.gamma, u) + delta
    nv = d.td @ v + np.outer(d.feed, ref)
    pred = nx if d.predictive else x + np.linalg.solve(d.phi, delta)
    cmd = d.kx[:3] @ (nv if d.predictive else v) - d.kx @ pred
    return nx, nv, cmd


def scores(rows, status, target):
    a = np.asarray(rows)
    info = dict(
        status=status,
        ticks=len(a),
        peak_requested_v=float(np.max(np.hypot(a[:, 13], a[:, 14]))),
        peak_motor_a=float(max(a[:, 42])),
        peak_inverter_a=float(max(a[:, 40])),
        peak_capacitor_v=float(max(a[:, 41])),
        limited=int(sum(a[:, 43])),
        max_balance_j=float(max(abs(a[:, 39]))),
        max_integrated_residual_j=float(max(abs(np.cumsum(a[:, 39])))),
    )
    err = abs(a[:, 22:28] - a[:, 28:34])
    info.update(
        max_current_error_a=float(np.max(err[:, [0, 1, 4, 5]])),
        max_voltage_error_v=float(np.max(err[:, 2:4])),
    )
    if status == "complete":
        z = a[:, 27]
        outside = np.flatnonzero(abs(z - target) >= 0.05 * target)
        weighted = float(np.dot(T * np.arange(1, 36), abs(target - z[:35])))
        pos = int(outside[-1] + 2) if len(outside) else 1
        info.update(
            settling_s=pos * T if pos <= len(a) else None,
            overshoot_pct=max(0.0, float(100 * (max(z) / target - 1))),
            eq35_sqrt_as=math.sqrt(weighted),
            sum_before_sqrt_as=weighted,
            last_d_a=float(a[-1, 26]),
            last_q_a=float(z[-1]),
        )
    return info


def run_case(root, src, name, t, streams, plant_in, plant_rate):
    if t.delay not in (1, 2) or t.port not in ("applied", "previous", "inverter", "latch"):
        raise ValueError("invalid protocol")
    w, state, bias = initial(t.rpm)
    exact = state.electrical().view(complex)
    transition = flow(w, t.stationary)
    hz = m.TABLE2["zp" if t.common else t.method]
    model = assumed(t)
    d = m.design(t.method, hz, model, physical=t.physical)
    spec = m.controller_spec(src, name, d, bias)
    controller = compile_model(spec, src)
    old = controller.initial_state
    x, v = np.zeros((4, 2)), np.zeros((3, 2))
    x[3] = -d.beta * bias
    ref = np.array([0.0, t.target_a])
    noise = np.random.default_rng(2894).uniform(-t.noise_a, t.noise_a, (N, 2))
    fifo = [bias] * t.delay
    previous = bias
    inputs, rows, independent = [], [], []
    status = "complete"
    offset = len(plant_in)
    err_v = err_a = 0.0
    for k in range(N):
        latch = fifo.pop(0)
        applied = np.array(radial_limit(*latch, t.cap_v))
        measured = state.electrical()
        sample = (measured[:2] if t.port == "inverter" else measured[-2:]) + noise[k]
        u = {"latch": latch, "previous": previous}.get(t.port, applied)
        record = {
            a: float(b)
            for a, b in zip(
                ("refd", "refq", "outd", "outq", "upd", "upq"), (*ref, *sample, *u), strict=True
            )
        }
        inputs.append(record)
        result = controller.step(record, old)
        old = result["state"]
        cmd = np.array([result["outputs"]["uc" + ax] for ax in "dq"])
        x, v, check = matrix_check(d, x, v, sample, u, ref)
        independent.append([k * T, *check, *x.ravel(), *v.ravel()])
        digital = [
            old[f"{key}{ax}{i}"] for key, j in (("x", 4), ("v", 3)) for i in range(j) for ax in "dq"
        ]
        err_v = max(err_v, float(np.max(abs(cmd - check))))
        err_a = max(err_a, float(np.max(abs(np.array(digital) - np.r_[x.ravel(), v.ravel()]))))
        fifo.append(cmd)
        previous = applied
        plant_in.append(
            dict(
                zip(
                    ("iid", "iiq", "ufd", "ufq", "id", "iq", "ud", "uq", "w"),
                    map(float, (*measured, *applied, w)),
                    strict=True,
                )
            )
        )
        plant_rate.append(P.rates(state, applied)[:6])
        out = P.advance(state, applied, T, substeps=STEPS, stationary=t.stationary)
        exact = transition @ np.r_[exact, complex(*applied), 1]
        limited = bool(np.linalg.norm(latch) > t.cap_v + 1e-10)
        if out.peak_motor_a > 12 or out.peak_inverter_a > 20 or out.peak_capacitor_v > 360:
            status = "stop_electrical"
        elif np.linalg.norm(cmd) > 3 * m.V_MAX or (t.common and np.linalg.norm(cmd) > t.cap_v):
            status = "stop_command"
        rows.append(
            [
                k * T,
                w,
                state.machine.mechanical_angle_rad,
                *ref,
                *measured,
                *sample,
                *cmd,
                *latch,
                t.cap_v,
                *applied,
                *u,
                *out.end.electrical(),
                *exact.view(float),
                P.energy(state),
                P.energy(out.end),
                out.input_j,
                out.copper_j,
                out.shaft_j,
                out.balance_j,
                out.peak_inverter_a,
                out.peak_capacitor_v,
                out.peak_motor_a,
                int(limited),
                int(status != "complete"),
            ]
        )
        state = out.end
        if status != "complete":
            break
    note = MEANING + f" Port experiment {t.port}. Delay {t.delay} tick(s)."
    if t.port == "inverter":
        note = note.replace("sample of i_f", "sample of i_i in place of i_f")
    streams[name] = archive_stream(root, name, COLUMNS, rows, note)
    folder = root / name
    receipt, columns, cli = replay(folder, m.PAPER_FILE, src, spec, inputs)
    if not np.array_equal(
        np.array(cli)[:, [columns.index("output.uc" + ax) for ax in "dq"]], np.array(rows)[:, 13:15]
    ):
        raise ValueError("generated command differs from closed loop")
    with (folder / "independent.csv").open("x", newline="") as f:
        csv.writer(f).writerows(
            [
                [
                    "time_s",
                    "ucd_v",
                    "ucq_v",
                    *[
                        f"{c}{axis}{i}_a"
                        for c, n in (("x", 4), ("v", 3))
                        for i in range(n)
                        for axis in "dq"
                    ],
                ],
                *independent,
            ]
        )
    return dict(
        receipt=receipt,
        protocol=asdict(t),
        hz=list(hz),
        model=asdict(model),
        offset=offset,
        max_command_error_v=err_v,
        max_scaled_state_error_a=err_a,
        **scores(rows, status, t.target_a),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = m.source()
    streams, inputs, rates = {}, [], []
    runs = {k: run_case(root, src, k, t, streams, inputs, rates) for k, t in cases().items()}
    receipt, cols, raw = replay(root / "ports", m.PAPER_FILE, src, m.physical_spec(src), inputs)
    selected = [cols.index("output." + k) for k in ("diid", "diiq", "dufd", "dufq", "did", "diq")]
    with (root / "ports" / "independent.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("tick diid_a_s diiq_a_s dufd_v_s dufq_v_s did_a_s diq_a_s".split())
        writer.writerows([k, *row] for k, row in enumerate(rates))
    rate_error = abs(np.asarray(raw)[:, selected] - rates) / np.maximum(1, abs(np.asarray(rates)))
    a, b = m.coefficients(P), m.coefficients(P, True)
    checks = dict(
        coefficients=bool(
            0 < a[1] < b[1]
            and np.allclose(
                np.asarray(raw)[:, [cols.index("output.printed"), cols.index("output.full")]],
                [a[1], b[1]],
                rtol=1e-14,
            )
        ),
        ports=bool(rate_error.max() < 1e-9),
        zoh=all(
            t["max_current_error_a"] < 2e-5 and t["max_voltage_error_v"] < 2e-4
            for t in runs.values()
        ),
        balance=all(t["max_balance_j"] < 2e-8 for t in runs.values()),
        digital=all(
            t["max_command_error_v"] < 2e-8 and t["max_scaled_state_error_a"] < 2e-8
            for t in runs.values()
        ),
        proposed=runs["table_zp"]["status"] == "complete"
        and not runs["table_zp"]["limited"]
        and runs["table_zp"]["settling_s"] is not None,
        clipped=runs["clipped"]["limited"] > 0 and runs["pre_limit"]["limited"] > 0,
        failed_kept=all(
            runs[k]["status"] != "complete" for k in ("wide_zc", "wide_ec", "wrong_sensor")
        ),
    )
    runs["ports"] = dict(
        receipt=receipt,
        max_scaled_rate_error=float(rate_error.max()),
        segments="Concatenated memoryless probes. Local tick = tick minus case offset.",
    )
    settings = dict(
        base=BASE,
        plant=asdict(P),
        T_s=T,
        substeps=STEPS,
        voltage_limit_v=m.V_MAX,
        stop=[12, 20, 360, 3 * m.V_MAX],
        stop_units=["motor A", "inverter A", "capacitor V", "issued V"],
        wide_stop="Also stop on issued norm > cap. The last issued value stays unapplied.",
        noise_seed=2894,
        step_ticks=N,
        eq35="k=1..35 ending samples. sum_before_sqrt_as omits only the printed root.",
        settling="First tick after last >=5% error, within recorded window only.",
        printed_a0_a1_a2_b0=list(a),
        derived_a0_a1_a2_b0=list(b),
        plant_sha256=digest(lc_spmsm.__file__),
        controller_sha256=digest(m.__file__),
        layers=[
            "Publisher HTML and figures",
            "Fixed-speed model",
            "No author traces",
            "No hardware validation",
        ],
    )
    return publish(
        root,
        __file__,
        m.DOI,
        runs,
        streams,
        settings,
        [
            "Average voltage, fixed speed. Stationary hold and sensor interventions labeled.",
            "Eq4 differs from the circuit. Current-observer labels conflict in text and figures.",
            "No author code, calibration, dead time, speed loop or hardware waveform claim.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
