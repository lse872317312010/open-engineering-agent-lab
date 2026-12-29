"""Liu, Eqs. 8 and 11–12. Fork archived OEAL states at the four load edges."""

import math
import sys
from dataclasses import asdict, replace

import numpy as np

from benchmarks.track_e import liu as law
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import _advance_stationary, average_svpwm, decoupling_voltage
from oeal.models import PMSMState
from oeal.transforms import inverse_park

DOI = "10.3390/en17122974"
ARCHIVE = "d191aa50af85ce493f841635bb9c9b8fb48f27862913f56c176f4a855c812527"
CSV_SHA = (
    "65d3df44262b463c8bb60ad661c398f998fe4e270b854baa555390ff43bfab85",
    "97dde0a48b193947cfe47d392ef4f5a6c3e03f8fa282c9ddedaf31bb2e1547c6",
    "23e04b278a4d58c0e055a9884786a6a05de5eff1f094a289d8a8a7012f666503",
    "c83a509438a2947f68a3ca2a526d41741e80c9a85023ca47afd60682ff6d36ae",
)
# Prior simulation outputs. Pre-update state at a fresh carrier, not author data.
SEEDS = (
    (
        -5.189454233220932e-05,
        0.08633816881372348,
        -6.388163921611584,
        -3.6931648867560027,
        0.33380000000682497,
        -6.387077933104657,
        -1.2835111441811493,
        -0.0022478575213981822,
        0.537754195090469,
        -3.6931329457014006,
    ),
    (
        3.133309173465342e-05,
        0.015465194396517747,
        -6.385745828924918,
        -3.69316353069913,
        1.0178000000050242,
        -6.383288517069984,
        -0.9958754030414055,
        -0.0027897985250706996,
        -0.40554635038725473,
        -3.693131601900046,
    ),
    (
        -1.0163699455355943e-07,
        3.489659110948958,
        0.002643861352231271,
        1.1962051552118863e-05,
        0.07800000133420831,
        0.002738861609395765,
        -1111.2740731350236,
        -7.378814807012749e-06,
        5.227624943478018,
        1.1948717456975345e-05,
    ),
    (
        -3.870014990426559e-08,
        2.931508325206165,
        -0.0015865992085240472,
        1.0558653538307589e-05,
        -0.1619999990943192,
        -0.0020667872572037596,
        -908.948078754126,
        -3.1537877331268327e-06,
        4.408361425964239,
        1.0566639019601772e-05,
    ),
)
COLS = (
    "time_s load_nm ref_rad ref_rad_s ref_rad_s2 id_a iq_a speed_rad_s angle_rad "
    "measured_speed_rad_s z_rad_s2 speed_hat_rad_s rho_hat_rad_s2 iq_ref_a integral_d_v "
    "integral_q_v vd_v vq_v duty_a duty_b duty_c iq_limited_a current_limited voltage_limited "
    "position_error_rad speed_error_rad_s"
).split()
HZ, H, CARRIER, COUNT = 200000, 5e-6, 20, 32000
CAP = 3.6 / (3 * 0.314)
CASES = {f"t{i}_{p}": (i, p, 4.0) for i in range(1, 5) for p in ("measured", "request")}
CASES.update({f"t1_cap_{p}": (1, p, CAP) for p in ("measured", "request", "accepted")})


def _require(ok, why):
    if not ok:
        raise ValueError("Liu " + why)


def _plant(case):
    j, f, b = law.MULTIPLIERS[(case - 1) % 2]
    return replace(
        law.NOM, inertia_kg_m2=0.003 * j, flux_linkage_wb=0.314 * f, viscous_friction_nms=0.0009 * b
    )


def spec():
    return dict(
        doi=DOI,
        url=law.URL,
        source="§4, Tables 2–7, Eqs. 1–5, 8, 11–12, 14 and Fig. 2",
        scope="Modified STA. Forked OEAL snapshots. Reference limits switched on at fork only.",
        archive_sha256=ARCHIVE,
        seed_columns=COLS[5:9] + COLS[10:13] + COLS[14:16] + ["previous_angle_rad"],
        seeds=[
            dict(
                case=c,
                time_s=8 if c <= 2 else 13,
                state=list(v),
                archive_member=f"OEAL-E-Crosschecks/liu/native/liu/t{c}_modified.csv",
                member_sha256=CSV_SHA[c - 1],
                motor=asdict(_plant(c)),
                retained_prefix_over_4a_witness=c > 2,
            )
            for c, v in enumerate(SEEDS, 1)
        ],
        branches={
            k: dict(case=i, observer_iq=p, reference_limit_a=a) for k, (i, p, a) in CASES.items()
        },
        law=dict(L=law.L, b=list(law.B), a=list(law.OBS["modified"]), alpha=314.0, beta=0.3),
        period_s=H,
        carrier_hz=10000,
        ticks=COUNT,
        bus_v=300.0,
        nominal=asdict(law.NOM),
        bandwidth_hz=500.0,
        kp_v_per_a=law.KP,
        ki_v_per_as=law.KI,
        schedule="Pre-update. Opposing load, centered pulses latched every 20 ticks.",
        estimator_port="Only observer current changes. Sensor feedback remains the 5 us secant.",
        integration="32000 sampled states. No interval after final sample.",
        references="Tests 1/2 sine, 0 to 3 Nm. Tests 3/4 5 s edge spacing, 3 to 0.5 Nm.",
        limits="Table 2 ratings are hypothetical dq reference caps only.",
        observer="Eq. 8 measured, Fig. 2 raw request or after-limit request. Euler. Secant speed.",
        target="One sample above printed absolute peak plus .005 deg excludes nearest rounding.",
        table_peak_deg=[9.81, 5.71, 5.83, 3.38],
        settling_band_deg=0.1,
        prefix="Sparse rows cannot certify prior clipping inactivity.",
    )


def _schedule():
    # The archived script pre-dates package imports. Scope its sibling alias.
    from experiments.track_e_crosschecks.source.legacy.audit import repeat

    _require("repeat" not in sys.modules, "legacy import conflict")
    sys.modules["repeat"] = repeat
    try:
        from experiments.track_e_crosschecks.source.legacy.audit import liu_pwm

        _require(liu_pwm.N == CARRIER and liu_pwm.BUS == 300.0, "carrier")
        return liu_pwm.schedule
    finally:
        del sys.modules["repeat"]


def simulate(case, port, limit, count=COUNT):
    """Advance only the post-fork intervals between retained samples."""
    schedule = _schedule()
    _require((case, port, limit) in CASES.values() and 2 <= count <= COUNT, "branch")
    start, load = (8 * HZ, 3.0) if case <= 2 else (13 * HZ, 0.5)
    seed, motor = SEEDS[case - 1], _plant(case)
    state, memory, pi, last = PMSMState(*seed[:4]), seed[4:7], CurrentPIState(*seed[7:9]), seed[9]
    gains = replace(law.PI, current_limit_a=limit)
    rows = np.empty((count, len(COLS)))
    for k in range(count):
        p = k % CARRIER
        ref = law.reference(case, start + k)
        angle = state.mechanical_angle_rad
        secant = (angle - last) / H
        sensed = replace(state, mechanical_speed_rad_s=secant)
        q, rates = law.control(sensed, ref, memory, "modified", fig2=port == "request")
        vd, vq = decoupling_voltage(law.NOM, sensed)
        cmd = current_control_step(
            gains,
            pi,
            reference_d_a=0.0,
            reference_q_a=q,
            measured_d_a=state.id_a,
            measured_q_a=state.iq_a,
            period_s=H,
            feedforward_d_v=vd,
            feedforward_q_v=vq,
        )
        if port == "accepted":
            _, rates = law.control(replace(sensed, iq_a=cmd.reference_q_a), ref, memory, "modified")
        if p == 0:
            _, _, duty = average_svpwm(*inverse_park(cmd.vd_v, cmd.vq_v, 2 * angle), 300.0)
            spans = schedule(duty)
        rows[k] = (
            (start + k) / HZ,
            load,
            *ref,
            *state.as_array(),
            secant,
            *memory,
            q,
            pi.integral_d_v,
            pi.integral_q_v,
            cmd.vd_v,
            cmd.vq_v,
            *duty,
            cmd.reference_q_a,
            cmd.current_reference_limited,
            cmd.voltage_limited,
            ref[0] - angle,
            ref[1] - secant,
        )
        if k == count - 1:
            break
        for lo, hi, _, u, v in spans:
            if hi > p and lo < p + 1:
                state = _advance_stationary(
                    motor, state, u, v, load, H * (min(hi, p + 1) - max(lo, p))
                )
        memory = tuple(x + H * dx for x, dx in zip(memory, rates, strict=True))
        last, pi = angle, cmd.next_state
    return rows


def _rotor(x, case):
    """Reconstruct switch volt-seconds and their first moment from the latched duties."""
    d = x[:, 18:21]
    p = (np.arange(len(d)) % 20)[:, None]
    lo, hi = (np.clip(10 * (1 + s * d) - p, 0, 1) for s in (-1, 1))
    phase = np.exp(2j * math.pi * np.arange(3) / 3)
    mean_v = 200 * (hi - lo) @ phase
    correction = (H / 0.05) * 100 * (hi - lo) * (1 - hi - lo) @ phase
    rot = np.exp(2j * x[:, 8])
    current = (x[:, 5] + 1j * x[:, 6]) * rot
    j, f, b = (0.0045, 0.2826, 0.0018) if case % 2 else (0.009, 0.3454, 0.0054)
    w = x[:, 7]

    def avg(v):
        return (v[1:] + v[:-1]) / 2

    flux = (
        np.diff(0.05 * current + f * rot) / H + 1.5 * (avg(current) + correction[:-1]) - mean_v[:-1]
    )
    iq = avg(x[:, 6]) + (correction[:-1] * rot[:-1].conj()).imag
    torque = j * np.diff(w) / H + b * avg(w) + x[:-1, 1] - 3 * f * iq
    defects = dict(
        flux_v=float(np.max(abs(flux))),
        momentum_nm=float(np.max(abs(torque))),
        speed_rad_s=float(np.max(abs(np.diff(x[:, 8]) / H - avg(w)))),
    )
    _require(max(defects.values()) < 5e-6, "switching balance")
    return defects, iq


def _control(x, case, port, limit):
    seed = SEEDS[case - 1]
    _require(np.array_equal(x[0, [5, 6, 7, 8, 10, 11, 12, 14, 15]], seed[:9]), "wrong seed")
    start, load = (8, 3.0) if case < 3 else (13, 0.5)
    _require(
        np.array_equal(x[:, 0], (start * HZ + np.arange(len(x))) / HZ) and np.all(x[:, 1] == load),
        "time or load",
    )
    ref = np.array([law.reference(case, start * HZ + k) for k in range(len(x))])
    _require(np.array_equal(x[:, 2:5], ref), "reference")
    angle, s, z, h, r, q = x[:, 8:14].T
    i = x[:, 5] + 1j * x[:, 6]
    e, v = ref[:, 0] - angle, ref[:, 1] - s
    accepted = np.clip(q, -limit, limit)
    _require(
        np.array_equal(accepted, x[:, 21])
        and np.array_equal(q != accepted, x[:, 22])
        and not x[:, 23].any(),
        "limit flags",
    )
    sig = dict(measured=i.imag, request=q, accepted=accepted)[port]
    obs = s - h
    dh = 314 * sig - 0.3 * s + r + 100 * np.sign(obs) * np.sqrt(abs(obs)) + 30 * obs
    integral = x[:, 14] + 1j * x[:, 15]
    delta = accepted * 1j - i
    trial = integral + 1500 * math.pi * H * delta
    drive = trial + 50 * math.pi * delta + 2j * s * (0.05 * i + 0.314)
    _require(np.max(abs(drive)) < 300 / math.sqrt(3), "unexpected voltage saturation")
    phasor = np.exp(2j * math.pi * np.arange(3) / 3)
    abc = (np.exp(2j * angle[::20]) * drive[::20])[:, None] * phasor.conj()
    duties = 0.5 + (abc.real - (abc.real.max(1) + abc.real.min(1))[:, None] / 2) / 300
    diffs = [
        s - np.diff(angle, prepend=seed[-1]) / H,
        e - x[:, 24],
        v - x[:, 25],
        q
        - (
            25 * np.cbrt(160000 * e)
            + 300 * np.sign(v) * np.sqrt(abs(v))
            + z
            + ref[:, 2]
            + 0.3 * s
            - r
        )
        / 314,
        np.diff(z) - H * (920 * np.sign(e) + 440 * np.sign(v))[:-1],
        np.diff(h) - H * dh[:-1],
        np.diff(r) - H * (300 * np.sign(obs) + 50 * obs)[:-1],
        integral[1:] - trial[:-1],
        drive - x[:, 16] - 1j * x[:, 17],
        x[:, 18:21] - np.repeat(duties, 20, axis=0)[: len(x)],
    ]
    maximum = max(float(np.max(abs(v))) for v in diffs)
    _require(maximum < 1e-9, "control or port")
    return maximum


def _budget(x, iq):
    """Positive rotor displacement kernel over 600 carriers after first raw cap encounter."""
    k = int(np.flatnonzero(x[:, 13] > CAP)[0])
    n = 12000
    h = np.arange(n, -1, -1) / HZ
    a = -np.expm1(-0.4 * h) / 0.4
    b = (h - a) / 0.4
    weights = -np.diff(b) / b[0]
    _require(np.min(weights) > 0, "rotor kernel")
    free = x[k, 8] + a[0] * x[k, 7] - 3 * b[0] / 0.0045
    scale = 0.8478 * b[0] / 0.0045
    actual = (x[k + n, 8] - free) / scale
    predicted = float(weights @ iq[k : k + n])
    _require(abs(actual - predicted) < 1e-7, "weighted current balance")
    ref = x[k + n, 2]
    return dict(
        start_tick=k,
        stop_tick=k + n,
        raw_mean_a=float(weights @ x[k : k + n, 13]),
        accepted_mean_a=float(weights @ x[k : k + n, 21]),
        actual_mean_a=float(actual),
        independent_mean_a=predicted,
        required_mean_a=float((ref - math.radians(9.815) - free) / scale),
        if_actual_at_most_cap_floor_deg=math.degrees(ref - free - CAP * scale),
    )


def _first(mask):
    indices = np.flatnonzero(mask)
    return int(indices[0]) if len(indices) else None


def verify(streams):
    _require(streams.keys() == CASES.keys(), "stream set")
    records = {}
    for key, (case, port, limit) in CASES.items():
        columns, x = streams[key]
        _require(
            list(columns) == COLS and x.shape == (COUNT, len(COLS)) and np.isfinite(x).all(),
            "stream shape",
        )
        controller = _control(x, case, port, limit)
        defects, iq = _rotor(x, case)
        signed = np.rad2deg(x[:, 24])
        idx = int(np.argmax(abs(signed)))
        target, settle = law.TABLES[case - 1][2]
        first = _first(abs(signed) > target + 0.005)
        records[key] = dict(
            table=case + 3,
            printed_peak_deg=target,
            printed_settling_s=settle,
            signed_peak_deg=float(signed[idx]),
            window_peak_deg=float(abs(signed[idx])),
            peak_tick=idx,
            first_above_rounding_tick=first,
            nearest_rounding_excluded=first is not None,
            settling_s=None,
            last_outside_band_tick=int(np.flatnonzero(abs(signed) > 0.1)[-1]),
            right_censored=bool(abs(signed[-1]) > 0.1),
            clipped_ticks=int(x[:, 22].sum()),
            first_clip_tick=_first(x[:, 22]),
            peak_abs_request_a=float(np.max(abs(x[:, 13]))),
            peak_abs_measured_a=float(np.max(abs(x[:, 6]))),
            control_max_defect=controller,
            balances=defects,
            weighted_q=_budget(x, iq) if case == 1 else None,
        )
    a, b = (streams["t1_cap_" + p][1] for p in ("request", "accepted"))
    seen = {COLS[i]: _first(a[:, i] != b[:, i]) for i in (11, 12, 13, 21, 18, 6, 7, 8)}
    return dict(
        runs=records,
        cap_port_first_divergence_ticks=seen,
        time_origin="Tick 0 = load edge. Finite peak and censoring only.",
        scope="Conditional implementation only. No inferred author limiter or sensor.",
    )


def run():
    streams = {k: (COLS.copy(), simulate(*conf)) for k, conf in CASES.items()}
    return verify(streams), streams
