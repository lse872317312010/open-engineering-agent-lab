"""Brescia et al. scoped issued-reference epoch and parameter observability diagnostic."""

import argparse
import hashlib
import json
import math
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import verify_source
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

DOI = "10.1109/JESTPE.2023.3292526"
SOURCE = "https://nottingham-repository.worktribe.com/OutputFile/43097959"
TRANSCRIPTION_SHA = "31e987d6de9dcbfdcd64410770dc536d707e8464dc8555e16cb470530f1cddd2"
TS, POLES, L, R, PSI, VDC, VDEAD = 25e-6, 2, 0.00125, 0.67, 0.02682, 540.0, -0.35
RPM, IQ = 30000, -14.0
# Fixed speed means inertia is not used in the electrical projection.
MOTOR = MotorParameters(R, L, L, PSI, POLES, 0.001)
TEXT = (
    "Brescia et al. DOI 10.1109/JESTPE.2023.3292526; reviewed typed equations.\n"
    "Eq3-4: corrected d=c*prior_d+s*prior_q; corrected q=-s*prior_d+c*prior_q; "
    "angle=1.5*(theta_k-theta_k_minus_1).\n"
    "Eq5: ud=-L*w*iq-Dd*Vdead; uq=R*iq+psi*w-Dq*Vdead at 20C.\n"
    "Eq7: Lhat=-mean_ud/(mean_w*mean_iq).\n"
    "Eq8: fit Dd*Vdead+ud+Lhat*w*iq=0.\n"
)
ROTATIONS = {"none": 0.0, "half_period": 0.5, "source": 1.5, "reversed": -1.5, "double": 3.0}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def w_e(rpm):
    return rpm * math.tau * POLES / 60.0


def reviewed_source():
    digest = sha(TEXT.encode())
    if digest != TRANSCRIPTION_SHA:
        raise ValueError("typed transcription SHA differs")
    return verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )


def compile_eq3():
    source = reviewed_source()
    digest = TRANSCRIPTION_SHA
    start = TEXT.index("Eq3-4:")
    end = TEXT.index("\n", start)
    anchor = dict(page=1, start=start, end=end, sha256=sha(TEXT[start:end].encode()))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="brescia-eq3-prior-issued-dq",
            period_s=TS,
            source_sha256=digest,
            assumptions=[
                "Reference at k-1, c/s from 1.5 base-period electrical angle increment.",
                "Output is delay-corrected reference, not measured terminal voltage.",
            ],
            inputs={"rd": "V", "rq": "V", "c": "1", "s": "1"},
            parameters={},
            states={k: dict(unit="V", initial=0.0) for k in ("pd", "pq")},
            equations=[
                dict(name=n, expr=e, unit="V", anchor=anchor)
                for n, e in (("ud", "c*pd+s*pq"), ("uq", "-s*pd+c*pq"), ("nd", "rd"), ("nq", "rq"))
            ],
            outputs={"ud": "ud", "uq": "uq"},
            updates={"pd": "nd", "pq": "nq"},
        ),
        source,
    )


def compile_eq7():
    source = reviewed_source()
    start = TEXT.index("Eq7:")
    end = TEXT.index("\n", start)
    anchor = dict(page=1, start=start, end=end, sha256=sha(TEXT[start:end].encode()))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="brescia-eq7-mean-input",
            period_s=TS,
            source_sha256=TRANSCRIPTION_SHA,
            assumptions=[
                "One explicit steady-state mean; nonzero speed/current required.",
                "Mean distortion omitted by Eq7, not proof it vanishes in samples.",
            ],
            inputs={"ud": "V", "w": "1/s", "iq": "A"},
            parameters={},
            states={},
            equations=[dict(name="lh", expr="-ud/(w*iq)", unit="V*s/A", anchor=anchor)],
            outputs={"lh": "lh"},
            updates={},
        ),
        source,
    )


def distortion(theta, iq=IQ, id_=0.0):
    """Usual amplitude-invariant current-sign projection, explicit [5] convention."""
    ab = inverse_park(id_, iq, theta)
    signs = np.sign(inverse_clarke(*ab))
    return np.asarray(park(*clarke(*signs)[:2], theta))


def independent_distortion(theta, iq=IQ):
    # Independent direct three-phase trigonometric formula, id=0 only.
    a = np.asarray(theta)[..., None] - np.array([0.0, math.tau / 3, -math.tau / 3])
    z = np.sign(-iq * np.sin(a))
    return np.stack(
        ((2 / 3) * np.sum(z * np.cos(a), axis=-1), -(2 / 3) * np.sum(z * np.sin(a), axis=-1)),
        axis=-1,
    )


def equilibrium(w, iq):
    """Exact synthetic 20C isotropic equilibrium from source Table I."""
    return np.array([-L * w * iq, R * iq + PSI * w])


def source_corrected(raw, w, periods):
    return np.asarray([park(*row, periods * w * TS) for row in raw])


def source_plot_scale():
    """Rounded source-figure reading, not digitization or original sample recovery."""
    w = w_e(RPM)
    nominal = {}
    limits = {}
    for key, periods in ROTATIONS.items():
        d = park(70.0, 165.0, periods * w * TS)[0]
        nominal[key] = 1000 * (-d / (w * IQ))
        # Explicit broad plot-scale scenario bounds, not measured confidence intervals.
        v = [
            1000 * (-park(a, b, periods * w * TS)[0] / (w * i))
            for a in (70.0, 80.0)
            for b in (160.0, 170.0)
            for i in (-14.5, -13.5)
        ]
        limits[key] = [min(v), max(v)]
    return dict(
        figure="4(b,c), 30krpm, source institutional indexed text only",
        rounded_input=dict(ud_V=70.0, uq_V=165.0, iq_A=IQ),
        hypothetical_input_box=dict(ud_V=[70, 80], uq_V=[160, 170], iq_A=[-14.5, -13.5]),
        nominal_L_mH=nominal,
        box_L_mH=limits,
        angle_deg=math.degrees(1.5 * w * TS),
        nominal_table_L_mH=1000 * L,
    )


def rank_info(a):
    scale = np.linalg.norm(a, axis=0)
    # Zero columns cannot be rescaled to a tolerable fiction.
    safe = np.where(scale > 1e-14, scale, 1.0)
    sv = np.linalg.svd(a / safe, compute_uv=False)
    rank = int(np.sum(sv > max(1e-10, sv[0] * 1e-9)))
    return rank, sv, safe


def estimate(ud, w, iq, dd):
    w = np.asarray(w)
    iq = np.asarray(iq)
    dd = np.asarray(dd)
    ud = np.asarray(ud)
    if (
        any(x.ndim != 1 or len(x) != len(ud) or not np.all(np.isfinite(x)) for x in (w, iq, dd, ud))
        or len(ud) < 2
    ):
        raise ValueError("invalid measurement window")
    d = float(w.mean() * iq.mean())
    if abs(d) < 1e-9:
        return dict(
            status="zero_speed_or_current",
            sequential_L_H=None,
            sequential_Vdead_V=None,
            joint_L_H=None,
            joint_Vdead_V=None,
            rank=0,
        )
    lh = -float(ud.mean()) / d
    a = np.column_stack((-w * iq, -dd))
    rank, sv, scale = rank_info(a)
    sq = float(dd @ dd)
    # The source least-squares Eq8 alone is not identifiability proof.
    raw_v = float(-dd @ (ud + lh * w * iq) / sq) if sq > 1e-14 else None
    out = dict(
        status="full_rank_only" if rank == 2 else "phase_rank_deficient",
        sequential_L_H=lh,
        sequential_Vdead_V=raw_v if rank == 2 else None,
        diagnostic_unguarded_eq8_V=raw_v,
        rank=rank,
        scaled_singular_values=sv.tolist(),
        dd_mean=float(dd.mean()),
        dd_centered_variance=float(np.var(dd)),
        joint_L_H=None,
        joint_Vdead_V=None,
    )
    if rank == 2:
        joint = np.linalg.lstsq(a / scale, ud, rcond=None)[0] / scale
        out.update(
            joint_L_H=float(joint[0]),
            joint_Vdead_V=float(joint[1]),
            max_joint_fit_residual_V=float(np.max(np.abs(a @ joint - ud))),
        )
    return out


def algebra_window(rpm, n, offset, stride=1, iq=IQ):
    w = w_e(rpm)
    k = np.arange(n) * stride
    theta = offset + k * w * TS
    ddq = independent_distortion(theta, iq)
    base = equilibrium(w, iq)
    corrected = base - ddq * VDEAD
    # Each raw logged reference at base index k-1 is in the source earlier frame.
    prior = np.asarray([inverse_park(*row, 1.5 * w * TS) for row in corrected])
    ret = {}
    for key, periods in ROTATIONS.items():
        u = source_corrected(prior, w, periods)
        ret[key] = estimate(u[:, 0], np.full(n, w), np.full(n, iq), ddq[:, 0])
    return dict(
        rpm=rpm,
        n=n,
        stride_base_periods=stride,
        iq_A=iq,
        distinct_distortion_phases=len(
            np.unique(np.round(np.mod(theta / (math.tau / 6) + 1e-10, 1), 8))
        ),
        branches=ret,
    )


def phase_grid():
    cases = []
    for rpm, n in ((30000, 200), (30000, 197), (80000, 150)):
        w = w_e(rpm)
        offsets = np.arange(2048) * (math.tau / 2048) + 1e-7
        theta = offsets[:, None] + np.arange(n) * w * TS
        dd = independent_distortion(theta)[:, :, 0]
        maxmean = float(np.max(np.abs(dd.mean(axis=1))))
        cases.append(
            dict(
                rpm=rpm,
                samples=n,
                phase_origins=2048,
                max_scanned_abs_mean_Dd=maxmean,
                max_scanned_mean_voltage_bias_V=abs(VDEAD) * maxmean,
                distinct_distortion_phases=algebra_window(rpm, n, 0.037)[
                    "distinct_distortion_phases"
                ],
            )
        )
    return cases


def exact_hold(z, ab, theta, w, dt):
    """Independent closed form isotropic dq with stationary alpha-beta hold."""
    p = R / L + 1j * w
    e = np.exp(-p * dt)
    u = complex(*ab) * np.exp(-1j * theta)
    return (
        e * z
        + u / R * np.exp(-1j * w * dt) * (-np.expm1(-R * dt / L))
        - 1j * w * PSI / L * (-np.expm1(-p * dt)) / p
    )


def native():
    w = w_e(RPM)
    offset = 0.037
    target = equilibrium(w, IQ)
    # Synthetic effective delay-corrected source voltage uses phase-sign distortion
    # at the measurement center, with positive/negative test branches. The actual
    # stationary held terminal vector is recovered by adding that modeled drop.
    k = np.arange(201)
    theta = offset + k * w * TS
    d = np.array([distortion(float(a)) for a in theta])
    # Check independent sign projection away from exact zero current crossings.
    dc = independent_distortion(theta)
    coeff_err = float(np.max(np.abs(d - dc)))
    corr = target - d * VDEAD
    prior = np.array([inverse_park(*v, 1.5 * w * TS) for v in corr])
    # Physical midpoint terminal voltage from delayed issued reference angle plus
    # the synthetic distortion term, no measured-voltage fiction.
    model = compile_eq3()
    state = {"pd": float(prior[0, 0]), "pq": float(prior[0, 1])}
    x = np.array([0.0, IQ])
    maxerr = maxcompiler = maxid = maxiq = max_reference_terminal = 0.0
    raw_rows = []
    actual_iq = []
    actual_dd = []
    volts = []
    trace = []
    terminal_rows = []
    substeps = 0
    for j in range(200):
        a = float(theta[j])
        t = (a - w * TS / 2) / w
        step = model.step(
            dict(
                rd=float(prior[j + 1, 0]),
                rq=float(prior[j + 1, 1]),
                c=math.cos(1.5 * w * TS),
                s=math.sin(1.5 * w * TS),
            ),
            state,
        )
        state = step["state"]
        cv = np.array([step["outputs"]["ud"], step["outputs"]["uq"]])
        maxcompiler = max(maxcompiler, float(np.max(np.abs(cv - corr[j]))))
        u_issue = np.array(inverse_park(*prior[j], a - 1.5 * w * TS))
        drop = np.array(inverse_park(*(d[j] * VDEAD), a))
        ab = u_issue + drop
        max_reference_terminal = max(max_reference_terminal, float(np.linalg.norm(cv - target)))
        case = SimpleNamespace(w=w, h=TS / 2)
        for half in range(2):
            t0 = t + half * TS / 2
            ref = exact_hold(complex(*x), ab, w * t0, w, TS / 2)
            x = advance_electrical(case, MOTOR, x, t0, *ab, 4)
            maxerr = max(maxerr, abs(complex(*x) - ref))
            substeps += 4
            if half == 0:
                maxid = max(maxid, abs(x[0]))
                maxiq = max(maxiq, abs(x[1] - IQ))
                actual_iq.append(float(x[1]))
                actual_dd.append(float(distortion(a, float(x[1]), float(x[0]))[0]))
                trace.append(
                    dict(
                        k=j,
                        theta_rad=a,
                        raw_reference_k_minus_1_V=prior[j].tolist(),
                        raw_reference_k_V=prior[j + 1].tolist(),
                        corrected_reference_V=cv.tolist(),
                        terminal_midpoint_V=target.tolist(),
                        measured_dq_A=x.tolist(),
                        Dd=actual_dd[-1],
                        exact_reference_error_A=float(abs(complex(*x) - ref)),
                    )
                )
        raw_rows.append(prior[j])
        volts.append(cv)
        terminal_rows.append(target)
    raw = np.asarray(raw_rows)
    iq = np.asarray(actual_iq)
    dd = np.asarray(actual_dd)
    branches = {}
    for key, p in ROTATIONS.items():
        branches[key] = estimate(source_corrected(raw, w, p)[:, 0], np.full(len(iq), w), iq, dd)
    # Negative index branch: same rotation, next-issued datum used instead of k-1.
    branches["wrong_index_k"] = estimate(
        source_corrected(prior[1:], w, 1.5)[:, 0], np.full(len(iq), w), iq, dd
    )
    branches["terminal_as_reference_double"] = estimate(
        source_corrected(np.asarray(terminal_rows), w, 1.5)[:, 0], np.full(len(iq), w), iq, dd
    )
    eq7 = compile_eq7()
    lhs = eq7.step(
        dict(ud=float(np.asarray(volts)[:, 0].mean()), w=w, iq=float(iq.mean())), eq7.initial_state
    )["outputs"]["lh"]
    eq7_error = abs(lhs - branches["source"]["sequential_L_H"])
    derivative = state_derivative(PMSMState(0.0, IQ, w / POLES, 0.0), PMSMInput(*target), MOTOR)
    return dict(
        periods=200,
        rk4_substeps=substeps,
        synthetic_midpoint_angle_origin_rad=offset,
        phase_distortion_native_vs_direct_max=coeff_err,
        compiler_eq3_state_index_max_V=maxcompiler,
        compiler_eq7_inductance_error_H=eq7_error,
        eq3_compiler_spec_sha256=document_hash(model.description),
        eq7_compiler_spec_sha256=document_hash(eq7.description),
        peak_terminal_voltage_V=float(np.linalg.norm(target)),
        within_source_linear_voltage_circle=bool(np.linalg.norm(target) <= VDC / math.sqrt(3)),
        synthetic_trace_sha256=document_hash(trace),
        synthetic_trace_rows=trace,
        native_vs_exact_max_A=maxerr,
        max_abs_id_A=maxid,
        max_abs_iq_departure_A=maxiq,
        max_corrected_ref_vs_terminal_V=max_reference_terminal,
        equilibrium_native_derivative_A_per_s=[derivative.id_a, derivative.iq_a],
        source_reference_epoch="k-1, effective earlier frame of 1.5Ts",
        branches=branches,
    )


def q_pair(rpm1, iq1, rpm2, iq2, offset_v=0.0):
    # 20C fixed parameters, no unknown author AC or thermal lookup inferred.
    speed = np.array([w_e(rpm1), w_e(rpm2)])
    currents = np.array([iq1, iq2])
    a = np.column_stack((currents, speed))
    truth = np.array([R, PSI])
    voltage = a @ truth + np.array([0.0, offset_v])
    rank, sv, scale = rank_info(a)
    result = dict(
        rank=rank,
        scaled_singular_values=sv.tolist(),
        dq_error_V=offset_v,
        OC1=[rpm1, iq1],
        OC2=[rpm2, iq2],
        R_ohm=None,
        psi_Wb=None,
        literal_indexed_minus_omega_psi_Wb=None,
        normalized_condition_number=None,
        status="rank_deficient",
        accepted_for_model=False,
    )
    if rank == 2:
        x = np.linalg.solve(a / scale, voltage) / scale
        # The indexed Eq9 minus sign conflicts with Eq5b/Eq11b/Eq12. Preserve
        # literal interpretation without claiming source typesetting error.
        y = np.linalg.solve(a * np.array([1.0, -1.0]), voltage)
        condition = float(sv[0] / sv[-1])
        result.update(
            R_ohm=float(x[0]),
            psi_Wb=float(x[1]),
            literal_indexed_minus_omega_psi_Wb=float(y[1]),
            normalized_condition_number=condition,
            status=(
                "nonphysical_or_ill_conditioned"
                if min(x) <= 0 or condition > 1e4
                else "well_conditioned_synthetic_only"
            ),
        )
    return result


def replay():
    return dict(
        doi=DOI,
        source_version="IEEE JESTPE 11(5) 5195-5207, CC BY 4.0",
        source_url=SOURCE,
        source_identity_scope="exact official indexed article text; original PDF bytes unavailable",
        source_transcription_sha256=sha(TEXT.encode()),
        source_parameters=dict(
            R_DC0_ohm=R,
            L_H=L,
            psi20_Wb=PSI,
            pole_pairs=POLES,
            Ts_s=TS,
            Vdc_V=VDC,
            Vdead_simulation_V=VDEAD,
        ),
        conditional_plot_scale=source_plot_scale(),
        synthetic_phase_scan=phase_grid(),
        synthetic_windows=[
            algebra_window(*p)
            for p in (
                (RPM, 200, 0.037),
                (RPM, 197, 0.037),
                (80000, 150, 0.037),
                (RPM, 20, 0.037, 20),
                (RPM, 200, 0.037, 1, -0.1),
                (RPM, 200, 0.037, 1, 0.0),
            )
        ],
        synthetic_native=native(),
        synthetic_q_pair=[
            q_pair(*p)
            for p in ((RPM, -14, RPM, -7), (RPM, -14, 15000, -7), (RPM, -14, 15000, -7.001, 0.1))
        ],
        original_raw_data=False,
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    print(json.dumps(replay(), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
