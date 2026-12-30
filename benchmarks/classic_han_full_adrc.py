"""Han Eq.26 combined nonlinear ADRC, conditional normalized Eq.19 plant."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_han_td_reachability import fhan
from oeal.multiphysics import rk4

SOURCE_SHA = "998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51"
DURATION = 8.0
B, GAMMA, R0, R, C = 1.0, 1.0, 20.0, 20.0, 1.0
SCOPE_BOUND = 1000.0


def fal(e, alpha, delta):
    return e / delta ** (1 - alpha) if abs(e) <= delta else math.copysign(abs(e) ** alpha, e)


def alternative_fhan(x, v, r, h, variant):
    """Independent piecewise clamp algebra; same explicit d hypotheses."""
    d = h * r * r if variant == "printed" else h * h * r
    y = x + h * v
    if abs(y) <= d:
        a = h * v + y
    else:
        a = h * v + math.copysign((math.sqrt(d * d + 8 * d * abs(y)) - d) / 2, y)
    return -r * max(-1.0, min(1.0, a / d))


def td(v1, v2, reference, h, variant, oracle=False):
    func = alternative_fhan if oracle else fhan
    return v1 + h * v2, v2 + h * func(v1 - reference, v2, R0, h, variant)


def eso(z, y, u, h, b0, oracle=False):
    e = z[0] - y
    b2 = 1 / (2 * math.sqrt(h))
    b3 = 2 / (25 * h**1.2)
    if oracle:
        f1 = e * (h ** (-0.5)) if abs(e) <= h else math.copysign(math.sqrt(abs(e)), e)
        f2 = e * (h ** (-0.75)) if abs(e) <= h else math.copysign(abs(e) ** 0.25, e)
        # exploit beta01=1, so z1_next=y+h*z2 exactly.
        return (y + h * z[1], z[1] + h * z[2] + h * b0 * u - b2 * f1, z[2] - b3 * f2)
    return (
        z[0] + h * z[1] - e,
        z[1] + h * (z[2] + b0 * u) - b2 * fal(e, 0.5, h),
        z[2] - b3 * fal(e, 0.25, h),
    )


def controller(
    state, y, reference, prev_u, h, b0, h1, variant, ordering, limit, feedback, oracle=False
):
    v1, v2, *z = state
    vn = td(v1, v2, reference, h, variant, oracle)
    fn = alternative_fhan if oracle else fhan

    def command(v, zstate):
        e1, e2 = v[0] - zstate[0], v[1] - zstate[1]
        return -(fn(e1, C * e2, R, h1, variant) + zstate[2]) / b0

    def restrict(u):
        return max(-limit, min(limit, u)) if limit is not None else u

    if ordering == "listed":
        # Printed order: observer receives the previous held input, then new
        # updated TD and ESO states generate the current command.
        zn = eso(z, y, prev_u, h, b0, oracle)
        raw = command(vn, zn)
        applied = restrict(raw)
    elif ordering == "predict":
        # Alternative explicit old-state command and forward predictor using
        # the actual current-period applied input (or negative raw-port branch).
        raw = command((v1, v2), z)
        applied = restrict(raw)
        zn = eso(z, y, applied if feedback == "actual" else raw, h, b0, oracle)
    else:
        raise ValueError("unknown clock ordering")
    return (*vn, *zn), raw, applied


def disturbance_segments(t, h):
    """Source F(t)=gamma sign(sin((.001/h)*t)); split known sign events."""
    zero_span = math.pi * h / 0.001
    end = t + h
    next_zero = (math.floor(t / zero_span) + 1) * zero_span
    bounds = [t]
    if t + 1e-15 < next_zero < end - 1e-15:
        bounds.append(next_zero)
    bounds.append(end)
    return [
        (a, b, GAMMA * math.copysign(1.0, math.sin(0.001 / h * (a + b) / 2)))
        for a, b in zip(bounds, bounds[1:], strict=False)
    ]


def case(variant, ordering, b0=1.0, h=0.002, h1_factor=4, limit=None, feedback="actual"):
    state = (0.0,) * 5
    oracle_state = state
    x = np.zeros(2)
    exact = np.zeros(2)
    same_input_exact = np.zeros(2)
    same_input_max = np.zeros(2)
    closed_loop_plant_max = np.zeros(2)
    closed_loop_controller_max = np.zeros(5)
    local_controller_max = np.zeros(5)
    previous = previous_oracle = 0.0
    rows = []
    peak_oracle_state = peak_oracle_cmd = peak_plant_error = peak_local_error = 0.0
    terminated = False
    clipped = 0
    physical_steps = 0
    for k in range(round(DURATION / h)):
        t = k * h
        target = 1.0 if t >= 0.2 else 0.0
        # Independent local transition on identical measured state and inputs.
        nxt, raw, u = controller(
            state,
            float(x[0]),
            target,
            previous,
            h,
            b0,
            h1_factor * h,
            variant,
            ordering,
            limit,
            feedback,
        )
        local, local_raw, _ = controller(
            state,
            float(x[0]),
            target,
            previous,
            h,
            b0,
            h1_factor * h,
            variant,
            ordering,
            limit,
            feedback,
            oracle=True,
        )
        local_controller_max = np.maximum(local_controller_max, np.abs(np.asarray(nxt) - local))
        peak_local_error = max(
            peak_local_error,
            max(abs(a - b) for a, b in zip(nxt, local, strict=True)),
            abs(raw - local_raw),
        )
        oracle_state, oraw, ou = controller(
            oracle_state,
            float(exact[0]),
            target,
            previous_oracle,
            h,
            b0,
            h1_factor * h,
            variant,
            ordering,
            limit,
            feedback,
            oracle=True,
        )
        state = nxt
        previous = u
        previous_oracle = ou
        closed_loop_controller_max = np.maximum(
            closed_loop_controller_max, np.abs(np.asarray(state) - oracle_state)
        )
        peak_oracle_state = max(
            peak_oracle_state, max(abs(a - b) for a, b in zip(state, oracle_state, strict=True))
        )
        peak_oracle_cmd = max(peak_oracle_cmd, abs(u - ou))
        clipped += int(raw != u)
        for a, b, f in disturbance_segments(t, h):
            dt = b - a
            acc = f + B * u
            x = rk4(lambda _, q, acc=acc: np.array([q[1], acc]), a, x, dt)
            same_input_exact = np.asarray(
                [
                    same_input_exact[0] + same_input_exact[1] * dt + 0.5 * acc * dt * dt,
                    same_input_exact[1] + acc * dt,
                ]
            )
            same_input_max = np.maximum(same_input_max, np.abs(x - same_input_exact))
            ref_acc = f + B * ou
            exact = np.asarray(
                [exact[0] + exact[1] * dt + 0.5 * ref_acc * dt * dt, exact[1] + ref_acc * dt]
            )
            physical_steps += 1
        closed_loop_plant_max = np.maximum(closed_loop_plant_max, np.abs(x - exact))
        peak_plant_error = max(peak_plant_error, float(np.max(np.abs(x - exact))))
        final_f = disturbance_segments(t, h)[-1][2]
        # z3 is an updated state, compare to held effective disturbance with
        # the explicit applied input (a conditional epoch relation).
        effective = final_f + (B - b0) * u
        rows.append(
            (
                t + h,
                target,
                float(x[0]),
                float(x[1]),
                state[0],
                state[1],
                state[4],
                raw,
                u,
                effective,
            )
        )
        if max(abs(v) for v in (*state, *x, *oracle_state, *exact)) > SCOPE_BOUND:
            terminated = True
            break
    a = np.array(rows)
    errors = a[:, 2] - a[:, 1]
    td_errors = a[:, 2] - a[:, 4]
    tail = a[:, 0] >= DURATION - 1
    return dict(
        variant=variant,
        ordering=ordering,
        b0=b0,
        h_s=h,
        h1_factor=h1_factor,
        limit=limit,
        feedback=feedback,
        ticks=len(rows),
        native_steps=physical_steps,
        terminated_scope_exceeded=terminated,
        clipped_ticks=clipped,
        tracking_rms=float(np.sqrt(np.mean(errors**2))),
        td_tracking_rms=float(np.sqrt(np.mean(td_errors**2))),
        terminal_rms=float(np.sqrt(np.mean(errors[tail] ** 2))) if np.any(tail) else None,
        peak_abs_error=float(np.max(np.abs(errors))),
        peak_abs_control=float(np.max(np.abs(a[:, 8]))),
        peak_raw_control=float(np.max(np.abs(a[:, 7]))),
        effective_disturbance_rms=float(np.sqrt(np.mean((a[:, 6] - a[:, 9]) ** 2))),
        independent_local_max=peak_local_error,
        local_controller_by_component_max=local_controller_max.tolist(),
        closed_loop_controller_by_component_max=closed_loop_controller_max.tolist(),
        closed_loop_plant_position_speed_max=closed_loop_plant_max.tolist(),
        same_input_plant_position_speed_max=same_input_max.tolist(),
        executed_time_s=float(a[-1, 0]),
        independent_closed_loop_state_max=peak_oracle_state,
        independent_command_max=peak_oracle_cmd,
        independent_plant_state_max=peak_plant_error,
        final_position=float(a[-1, 2]),
        final_td_position=float(a[-1, 4]),
    )


def run(source_pdf):
    if hashlib.sha256(Path(source_pdf).read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("wrong source PDF")
    cases = [
        case(v, o, b0)
        for v in ("printed", "dimensional")
        for o in ("listed", "predict")
        for b0 in (0.5, 1.0, 1.5)
    ]
    cases += [
        case("dimensional", "predict", 1.0, h1_factor=20),
        case("dimensional", "predict", 1.0, h=0.001),
        case("dimensional", "predict", 1.0, limit=2.0, feedback="actual"),
        case("dimensional", "predict", 1.0, limit=2.0, feedback="raw"),
    ]
    return dict(
        doi="10.1109/TIE.2008.2011621",
        source_sha256=SOURCE_SHA,
        source="Eq11, Eq18, Eq19, Eq22/23, Eq26 and Fig2",
        assumed=dict(
            plant_b=B,
            disturbance_gamma=GAMMA,
            reference_step=1.0,
            step_s=0.2,
            r0=R0,
            r=R,
            c=C,
            duration_s=DURATION,
        ),
        scope=(
            "conditional complete nonlinear ADRC normalized plant, not author numerical trajectory"
        ),
        cases=cases,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    Path(args.out).write_text(json.dumps(run(args.source_pdf), indent=2, sort_keys=True) + "\n")
