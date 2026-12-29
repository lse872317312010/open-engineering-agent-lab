"""Kahsay §5. Two independent no-load windows of Fig. 12 on the ideal torque port."""

import json
import math

import numpy as np

from benchmarks.track_e import kahsay as k
from benchmarks.track_e.joint import ideal_joint
from benchmarks.track_e.swarm.kahsay.closed import kahsay_loop as loop
from oeal.multiphysics import joint_rhs, joint_terms, rk4

DOI = k.DOI
IMAGE = (
    "https://mdpi-res.com/energies/energies-18-01914/article_deploy/html/images/"
    "energies-18-01914-g012.png"
)
SHA = "73a38dbd5eef5d8474d6b5819163c45614767daaaf5a45acb1e3ad989d76cd29"
# Fig. 12b. Upper edge of the green (4x) trace in columns x=814..852 inclusive.
TOP = tuple(
    map(
        int,
        (
            "108 122 137 151 164 176 189 200 210 219 227 235 242 250 256 262 "
            "270 275 281 286 291 296 299 302 306 308 310 313 315 316 318 319 "
            "320 320 321 321 321 321 321"
        ).split(),
    )
)
BOTTOM = tuple(
    map(
        int,
        (
            "138 153 167 180 191 201 211 221 229 236 243 250 257 264 270 276 "
            "281 287 292 296 300 303 306 309 311 314 315 317 318 319 320 321 "
            "321 322 322 322 322 323 322"
        ).split(),
    )
)
# Each tuple is (zero ordinate, pixels/unit, startup top rows, reversal bottom rows).
INK = {
    "motor": (571.25, 27.75, (537, 522, 510, 499), (627, 653, 678, 702)),
    "shaft": (559.5, 44.0, (517, 496, 476, 460), (638, 667, 700, 738)),
}
LIMIT = 2.5
ON, TAU, TICKS = 2.4, 0.20, 1200
T2 = (*k.T2_CASES, 4 * k.T2_CASES[0])
# The one-pole branch is a held-out sensitivity from the old Fig. 9b area estimate.
CASES = {f"{name}_{i}x": (name, t2) for name in ("start", "reverse") for i, t2 in enumerate(T2, 1)}
CASES.update(
    {
        name: (name, T2[-1])
        for name in (
            "positive",
            "bare",
            "limit",
            "request",
            "windup",
            "drawn",
            "direct",
            "brake",
            "aided",
        )
    }
)
CAPPED = ("limit", "request", "windup", "drawn", "direct")
OPEN = ("brake", "aided")
PHYSICAL = [
    "time_s",
    "motor_rad",
    "motor_speed_rad_s",
    "load_rad",
    "load_speed_rad_s",
    "shaft_nm",
    "motor_torque_nm",
    "load_nm",
]
COLUMNS = PHYSICAL + [
    "reference_rad_s",
    "integral_nm",
    "torque_request_nm",
    "feedback_speed_rad_s",
    "feedback_shaft_nm",
    "rate_term_nm",
    "enabled",
]


def spec():
    inputs = dict(
        doi=DOI,
        url=k.URL,
        source="§2 Eq.1 and Figs.3–4, Table 5 f7, §5 Table 6 and Fig.12",
        figure=dict(
            url=IMAGE,
            sha256=SHA,
            dimensions=[1000, 815],
            cc_by="4.0",
            load_speed=[618.5, 79.625, 198.75, 252.5],
            first_x=814,
            green_top=TOP,
            green_bottom=BOTTOM,
            torque=INK,
            edge_budget_px=2,
            shaft_4x_negative="frame contact, bound only",
            positive_text_pu=dict(motor=[1.2, None, 2.1, 2.5], shaft=[1.1, None, 1.7, None]),
        ),
        T1_s=k.T1,
        T2_s=T2,
        Tc_s=k.TC,
        clock_s=k.DT,
        ticks=TICKS,
        reverse_at_s=ON,
        unit_bases="artificial 1 rad/s, 1 N m. Trace SI numbers coincide with p.u.",
        law="F7 (kp,ki,k1,k4). u=kp(r-w1)+I-k1*m-k4*d. Positive load opposes w2.",
        gains=k.F7,
        conditional_observer=[k.A, k.P],
        ports="Eq.1 uses accepted torque in T1 h'. Request substitutes pre-limit command. "
        "Drawn uses torque in m' with an assumed 1/s multiplier. Direct uses true m and d.",
        command="0→0.5 or 0.5→−0.5. Positive keeps 0.5. Bare reverses without shaping.",
        limiter="Freeze the integral when error drives further into clipping except in windup. "
        "The reported +2.5 peak is only a hypothesis for a symmetric cap.",
        observer_source="10.15199/48.2025.06.19, pp.114-115. Not identified in target.",
        scenarios=CASES,
        cap_pu=LIMIT,
        limited=CAPPED,
        open_loop=OPEN,
        tau_s=TAU,
        reference="Fig.9b area hypothesis. Fig.12 data excluded from command selection.",
        assumptions="Isolated no-load windows from rest or +0.5 equilibrium. "
        "Unquantized 0.5 ms speed samples, ideal held torque, conditional integration. "
        "The forced brake witnesses use -2.5 and loads 0 or +0.65 only.",
        gap="Actual command profile, prehistory, torque processing, losses, actuator "
        "limits, observer equations, gains and synchronized laboratory samples unavailable.",
    )
    return json.loads(json.dumps(inputs, allow_nan=False))


def _bound(px, speed=0.0, preload=0.0, aid=0.0):
    # T * (w0 - w2) <= T * initial_budget + U*A + aid*B for me >= -U, mL <= aid.
    t2 = T2[-1]
    total = k.T1 + t2
    w = math.sqrt(total / (k.T1 * t2 * k.TC))
    x = np.arange(814, 814 + len(TOP))
    t = (x + px - 618.5) / 79.625 - ON
    ceiling = (198.75 + px - np.array(TOP)) / 252.5
    s = np.sin(w * t) / w
    a, b = t - s, t + k.T1 / t2 * s
    short = total * (k.REF - speed - preload / (t2 * w) - ceiling)
    need = (short - aid * b) / a
    j = int(need.argmax())
    return dict(
        px=px,
        min_reverse_torque_pu=float(max(0.0, need[j])),
        witness_x=int(x[j]),
        latest_elapsed_s=float(t[j]),
        speed_ceiling_pu=float(ceiling[j]),
        min_extra_aid_for_cap_pu=max(float(np.max((short - LIMIT * a) / b)) - aid, 0.0),
        min_extra_initial_speed_budget_pu=max(
            float(np.max(short - LIMIT * a - aid * b) / total), 0.0
        ),
    )


def _sample(mode, t2):
    initial = 0.0 if mode == "start" else k.REF
    motor, joint = ideal_joint(k.T1, t2, 1 / k.TC)
    state = np.array([0.0, initial, 0.0, initial])
    obs = np.array([initial, 0.0, 0.0])
    integ = 0.0
    kp, ki, k1, k4 = k.F7
    columns = PHYSICAL if mode in OPEN else COLUMNS
    rows = np.empty((TICKS + 1, len(columns)))
    load = k.LOAD if mode == "aided" else 0.0

    def derivative(_, x):
        return joint_rhs(x, motor, joint, torque, load)

    for n in range(TICKS + 1):
        dt = n * k.DT
        t = (ON if initial else 0.0) + dt
        _, _, slip, shaft = joint_terms(state, joint)
        if mode in OPEN:
            torque = -LIMIT
            fields = []
        else:
            half = loop.speed_request(dt, 0.0 if mode == "bare" else TAU) / loop.OMEGA
            ref = half if not initial else k.REF - (0.0 if mode == "positive" else 2 * half)
            h, m, d = (state[1], shaft, slip / k.TC) if mode == "direct" else obs
            err = ref - state[1]
            request = kp * err + integ - k1 * m - k4 * d
            torque = max(-LIMIT, min(LIMIT, request)) if mode in CAPPED else request
            enabled = mode == "windup" or (request - torque) * err <= 0.0
            fields = [ref, integ, request, h, m, k4 * d, float(enabled)]
        rows[n] = [t, *state, shaft, torque, load, *fields]
        if n == TICKS:
            break
        if mode not in OPEN:
            if enabled:
                integ += ki * k.DT * err
            if mode != "direct":
                # Undo the pre-existing host's SI-to-p.u. conversions at its boundary.
                sensed = request if mode == "request" else torque
                obs = loop.advance_observer(
                    t,
                    obs,
                    state[1] * loop.OMEGA,
                    sensed * loop.TORQUE,
                    printed=mode == "drawn",
                )
        state = rk4(derivative, t, state, k.DT)
    return list(columns), rows


def _check(left, right, budget=2e-6):
    gap = float(np.max(abs(np.asarray(left) - right)))
    if not gap < budget:
        raise ValueError(f"Kahsay port mismatch {gap}")
    return gap


def _validate(mode, t2, cols, z):
    from scipy.linalg import expm

    opened = mode in OPEN
    if (
        list(cols) != (PHYSICAL if opened else COLUMNS)
        or z.shape != (TICKS + 1, len(cols))
        or not np.isfinite(z).all()
    ):
        raise ValueError("Kahsay trace layout")
    start = mode == "start"
    dt = k.DT
    initial = 0.0 if start else k.REF
    _check(z[:, 0], np.arange(TICKS + 1) * dt + (0.0 if start else ON), 1e-12)
    _check(z[0, 1:5], np.array([0.0, initial, 0.0, initial]), 1e-13)
    q, y, v, w, s, u, load = z[:, 1:8].T
    _check(s, (q - v) / k.TC, 1e-11)
    _check(load, k.LOAD if mode == "aided" else 0.0, 1e-12)
    # Exact convolution in center-of-inertia and relative coordinates.
    total = k.T1 + t2
    omega = math.sqrt(total / (k.T1 * t2 * k.TC))
    c, b = math.cos(omega * dt), math.sin(omega * dt) / omega
    slip = y - w
    eq = (t2 * u + k.T1 * load) / total
    shaft = eq[:-1] + (s - eq)[:-1] * c + b * slip[:-1] / k.TC
    rate = c * slip[:-1] - omega**2 * b * k.TC * (s - eq)[:-1]
    impulse = k.T1 * y + t2 * w
    angle = k.T1 * q + t2 * v
    delta = (u - load)[:-1] * dt
    errors = [
        _check(s[1:], shaft),
        _check(slip[1:], rate),
        _check(np.diff(impulse), delta, 1e-11),
        _check(np.diff(angle), dt * (impulse[:-1] + delta / 2), 1e-11),
    ]
    record = dict(
        max_local_defect=max(errors),
        t2_s=t2,
        peak_torque_pu=float(u.max() if start else u.min()),
        peak_shaft_pu=float(s.max() if start else s.min()),
        min_load_speed_pu=float(w.min()),
        last_load_speed_pu=float(w[-1]),
    )
    if t2 == T2[-1] and not start:
        # Visible ink support only. No common fitted time or ordinate shift.
        x = z[:, 0] * 79.625 + 618.5
        px = abs(x[:, None] - np.arange(814, 814 + len(TOP)))
        py = (198.75 - 252.5 * w)[:, None]
        ok = (px <= 2) & (py >= np.array(TOP) - 2) & (py <= np.array(BOTTOM) + 2)
        record["load_columns_hit_2px"] = int(np.count_nonzero(ok.any(axis=0)))
    if opened:
        _check(u, -LIMIT, 1e-12)
        t = z[:, 0] - ON
        a = np.sin(omega * t) / omega
        boundary = initial - (LIMIT * (t - a) + load * (t + a * k.T1 / t2)) / total
        return record | dict(envelope_error_pu=_check(w, boundary, 2e-5))
    ref, integ, req, h, m, term, enable = z[:, 8:].T
    kp, ki, k1, k4 = k.F7
    target = k.REF if start or mode == "positive" else -k.REF
    command = (
        target
        if mode == "bare"
        else target + (initial - target) * np.exp(-(z[:, 0] - z[0, 0]) / TAU)
    )
    _check(ref, command, 1e-12)
    _check(integ[0], 0.0, 1e-12)
    _check(req, kp * (ref - y) + integ - k1 * m - term, 1e-11)
    _check(u, np.clip(req, -LIMIT, LIMIT) if mode in CAPPED else req, 1e-12)
    _check(
        enable,
        np.ones_like(u) if mode == "windup" else ((req - u) * (ref - y) <= 0.0).astype(float),
        1e-12,
    )
    _check(np.diff(integ), ki * dt * ((ref - y) * enable)[:-1], 1e-11)
    if mode == "direct":
        _check(m, s)
        _check(h, y)
        _check(term, k4 * slip / k.TC)
    else:
        _check(z[0, 11:14], np.array([initial, 0.0, 0.0]), 1e-11)
        # Held-signal exact exponential, state coordinates h, m and k4*d.
        mat = np.array(
            [
                [-270.0, -1 / k.T1, 0.0],
                [k.T1 * 24300.0, 0.0, 1 / k4],
                [k4 * k.T1 * 729000.0, 0.0, 0.0],
            ]
        )
        sensed = req if mode == "request" else u
        equilibrium = np.column_stack(
            [y, 0 * u, -k4 * u] if mode == "drawn" else [y, sensed, 0 * u]
        )
        obs = z[:, 11:14]
        prediction = equilibrium[:-1] + (obs - equilibrium)[:-1] @ expm(dt * mat).T
        record["observer_defect"] = _check(obs[1:], prediction)
    return record | dict(
        clipped_ticks=int(np.count_nonzero(u[:-1] != req[:-1])),
        frozen_ticks=int(np.count_nonzero(enable[:-1] == 0.0)),
        peak_request_pu=float(max(abs(req))),
        shaft_feedback_rms_pu=float(np.sqrt(np.mean((m - s) ** 2))),
    )


def _hidden(streams):
    # Relative observer forcing during identical accepted plant inputs.
    a, b, c = (streams[key][1] for key in ("limit", "request", "windup"))
    hits = np.flatnonzero(a[:, 6] != b[:, 6])
    if not len(hits):
        raise ValueError("missing saturation exit")
    j = int(hits[0])
    _check(a[:j, :8], b[:j, :8], 1e-12)
    _check(a[j, 1:6], b[j, 1:6], 1e-12)
    _check(a[:j, :8], c[:j, :8], 1e-12)
    _check(a[j, 1:6], c[j, 1:6], 1e-12)
    if not (a[j + 1, 2] != b[j + 1, 2] and c[j, 6] != a[j, 6]):
        raise ValueError("unexpected persistence of clipping")
    _check(a[: j + 1, 9], b[: j + 1, 9], 1e-12)
    difference = b[1 : j + 1, 12] - a[1 : j + 1, 12]
    # Step response of (3p²s+p³)/(s+p)³ under a=1. Exact held response by convolution.
    p = 90 * np.arange(j + 1) * k.DT
    step = 1 + (p * p - p - 1) * np.exp(-p)
    expected = np.convolve(np.diff(step), b[:j, 10] - a[:j, 6])[:j]
    return dict(
        first_different_accepted_tick=j,
        first_different_state_tick=j + 1,
        first_saturation_tick=int(np.flatnonzero(a[:, 6] != a[:, 10])[0]),
        peak_hidden_shaft_gap_pu=float(max(abs(difference))),
        peak_windup_integral_gap_pu=float(max(abs(a[: j + 1, 9] - c[: j + 1, 9]))),
        independent_convolution_error_pu=_check(difference, expected),
    )


def verify(streams):
    if set(streams) != set(CASES):
        raise ValueError("wrong Kahsay cases")
    cases = {key: _validate(*case, *streams[key]) for key, case in CASES.items()}
    readback = []
    for i in range(4):
        a, b = (f"{name}_{i + 1}x" for name in ("start", "reverse"))
        start, rev = streams[a][1], streams[b][1]
        # In a linear loop initialized at balance, the reversed increment is -2x startup.
        _check(rev[:, [2, 4]] + 2 * start[:, [2, 4]], k.REF, 1e-10)
        _check(rev[:, 5:7] + 2 * start[:, 5:7], 0.0, 1e-10)
        for name, (zero, scale, up, down) in INK.items():
            pos, neg = (
                cases[a]["peak_" + ("torque" if name == "motor" else name) + "_pu"],
                cases[b]["peak_" + ("torque" if name == "motor" else name) + "_pu"],
            )
            loss = name == "shaft" and i == 3
            gap = 3 * zero - 2 * up[i] - down[i]
            readback.append(
                dict(
                    multiple=i + 1,
                    signal=name,
                    start_pu=(zero - up[i]) / scale,
                    reverse_pu=None if loss else (zero - down[i]) / scale,
                    reverse_upper_pu=(zero - down[i] + 2) / scale if loss else None,
                    frame_contact=loss,
                    start_error_px=pos * scale + up[i] - zero,
                    reversal_error_px=None if loss else neg * scale + down[i] - zero,
                    symmetry_gap_px=None if loss else gap,
                    compatible_2px=None if loss else abs(gap) <= 6,
                    compatible_3px=None if loss else abs(gap) <= 9,
                )
            )
    bounds = [_bound(px) for px in (1, 2, 3, 4, 6)]
    zero, scale, _, down = INK["motor"]
    for row in bounds:
        ceiling = (down[-1] - zero + row["px"]) / scale
        row.update(
            visible_12c_peak_upper_pu=ceiling,
            exceeds_visible_12c_peak=row["min_reverse_torque_pu"] > ceiling,
        )
    return dict(
        cases=cases,
        checked_ink_columns=len(TOP),
        uncensored_peak_count=sum(1 + int(not m["frame_contact"]) for m in readback),
        peak_hits_2px=sum(
            int(abs(m["start_error_px"]) <= 2)
            + int(not m["frame_contact"] and abs(m["reversal_error_px"]) <= 2)
            for m in readback
        ),
        motor_symmetry_hits_2px=sum(
            m["compatible_2px"] for m in readback if m["signal"] == "motor"
        ),
        figure12=readback,
        hidden=_hidden(streams),
        aided_2px=_bound(2, aid=k.LOAD),
        edge_sensitivity="Compare Fig.12b and 12c readings at equal pixel budgets.",
        required_peak=bounds,
        cap_rejected_at_2px=bounds[1]["min_reverse_torque_pu"] > LIMIT,
        scope="Conditional ideal torque and local reset windows, no hardware inference.",
    )


def run():
    streams = {key: _sample(*case) for key, case in CASES.items()}
    return verify(streams), streams
