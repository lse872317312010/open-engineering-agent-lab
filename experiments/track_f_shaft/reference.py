"""Reconstruct controls, input histories and guard witnesses without the producer maps."""

from itertools import product
from math import ceil, cos, sqrt, tau, ulp

import numpy as np

from experiments.track_f.wrobel.reference import mechanical

from . import cause, control, interval, reach

STAND = dict(t1_s=.203, t2_s=.203, tc_s=.0026)
NOMINAL = dict(t1_s=.25, t2_s=.3, tc_s=.01)
LIMIT = np.array([.8, .8, .6])
SIGNS = list(product((-.2, .2), repeat=6))
# Affects only the diagnostic ID. Limits, raw peaks, budgets and actions stay unrounded.
VERTEX_TIE_PU = 8*ulp(1.)


def _critical_vertex(peaks):
    """First lexicographic vertex within eight unit-scale ulps of the minimum margin."""
    scores = (LIMIT-np.asarray(peaks)).min(axis=1)
    # At a shared left endpoint, C + (s - C) can round differently for different loads.
    # Compare to the global minimum, never chain pairwise near-equalities.
    return int(np.flatnonzero(scores-scores.min() <= VERTEX_TIE_PU)[0])


def verify_vertices(expected, saved):
    """The canonical ID and its row key are discrete, even for a tied extremum."""
    fields = ("mode", "tick", "stage", "critical_vertex")
    for ix, (a, b) in enumerate(zip(expected, saved, strict=True)):
        if any(a[c] != b[c] for c in fields):
            raise ValueError(f"wrong critical vertex or window key at row {ix}")


def _transition(table):
    return np.column_stack([mechanical(table, v[:4], v[4], .005) for v in np.eye(5)])


def _recover(y, motors, loads=(0., 0.)):
    # Known first motor reading leaves only the initial load speed and torque unknown.
    def solve(w2, shaft):
        first = mechanical(STAND, [y[0], w2, shaft, loads[0]], motors[0], .005)
        first[3] = loads[1]
        last = mechanical(STAND, first, motors[1], .005)
        return np.array([first[0], last[0]]), last[:3]

    zero = solve(0., 0.)[0]
    basis = np.column_stack((solve(1., 0.)[0]-zero, solve(0., 1.)[0]-zero))
    return solve(*np.linalg.solve(basis, y[1:]-zero))[1]


def _corners():
    # Absolute extremes of affine functions on independent boxes occur at vertices.
    def errors(history, sensor):
        point = _recover(sensor, [0., 0.], history[:2])
        out = [point]
        for load in history[2:]:
            point = mechanical(STAND, [*point, load], 0., .005)[:3]
            out.append(point)
        return out

    offsets = np.array([errors(d, [0.]*3) for d in SIGNS])
    response = np.array([errors([0.]*6, y) for y in product((-1., 1.), repeat=3)])
    return offsets, abs(offsets).max(axis=0), abs(response).max(axis=0)


def _predictions(x, q, ref, transition, radius, request=None):
    u, v = np.array(reach.PAIRS).T
    actions = [u, v, v] if q is None else [np.full(25, q), u, v, v]
    steps = [np.tile(x, (25, 1))]
    for action in actions:
        steps.append(np.column_stack((steps[-1], action))@transition.T)
    paths = np.stack(steps, axis=1)[:, :, :3]
    endpoint = abs(paths[:, 1:])
    center = np.min(LIMIT-endpoint, axis=(1, 2))
    if radius is None:
        bound = endpoint
    else:
        edge = abs(paths)+radius
        bound = np.maximum(edge[:, 1:], edge[:, :-1])
        m = abs(np.array(actions).T)
        offset = (m+.2)/2
        peak = (bound[:, :, 2]+offset)/cos(.0025*sqrt(2/(.203*.0026)))-offset
        bound[:, :, 0] += (.0025/.203)*(peak+m)
        bound[:, :, 1] += (.0025/.203)*(peak+.2)
        bound[:, :, 2] = peak
    slack = (LIMIT-bound).min(axis=1)
    feasible = np.flatnonzero(slack.min(axis=1) >= (1e-6 if radius is not None else 0.))
    if not len(feasible):
        return None, float(slack.min(axis=1).max())
    cost = .03*(u*u+2*v*v)
    for w, w2, m in paths[:, -3:].transpose(1, 2, 0):
        cost += 3*(w-ref)**2+6*(w2-ref)**2+.5*m*m
    candidates = feasible.tolist()
    if request is not None:
        retain = [i for i in candidates if u[i] == request[0]]
        scores = slack.min(axis=1)
        test = request[2]
        if ([test[c] for c in ("proposed_pu", "proposed_second_pu", "continuations", "switched")]
                != [*request[:2], len(retain), int(not retain)] or
                not np.allclose([test[c] for c in ("plan_margin_pu", "best_same_u_pu",
                                                   "best_any_pu")],
                                [scores[reach.PAIRS.index(request[:2])],
                                 max(scores[u == request[0]]), max(scores)], rtol=0, atol=2e-11)):
            raise ValueError("invalid handover condition")
        candidates = retain or candidates
    j = min(candidates, key=lambda i: (cost[i], u[i], v[i]))
    fields = dict(command_pu=u[j], second_pu=v[j], feasible_pairs=len(feasible),
                  center_pairs=int(sum(center >= 0)), cost=cost[j], next_shaft_pu=paths[j, 1, 2],
                  speed_margin_pu=min(slack[j, :2]), shaft_margin_pu=slack[j, 2],
                  center_margin_pu=center[j])
    return fields, (paths[j], [a[j] for a in actions], bound[j])


def _meter_budget(j, after, bound, radius, sensitivity):
    """Conditional on these readings and the frozen plan. No noise data assumed."""
    # Each of three motor readings may have an independent additive error ±epsilon.
    # Propagate its induced endpoint box through the same positive interpolation bound.
    slope = np.maximum(sensitivity[j], sensitivity[j+1])
    slope[2] /= cos(.0025*sqrt(2/(.203*.0026)))
    slope[:2] += .0025/.203*slope[2]
    sufficient = (LIMIT-bound-1e-6)/slope
    # Exact endpoint support with free state two holds ago, including past load effects.
    # This contact requires no claim about reaching that state from an earlier history.
    contact = (LIMIT-abs(after)-radius[j+1])/sensitivity[j+1]
    if not 0 < sufficient.min() <= contact.min():
        raise ValueError("indeterminate sensor margin")
    return dict(sensor_sufficient_pu=sufficient.min(), sensor_contact_pu=contact.min(),
                contact_state=int(np.argmin(contact)))


def _witness(mode, k, plan, offsets, radius, sensitivity):
    """Check the continuous peak of every selected hold at all 64 load vertices."""
    path, actions, bounds = plan
    for j, action in enumerate(actions):
        peaks = []
        for ix, loads in enumerate(SIGNS):
            start = path[j]+offsets[ix, j]
            at, times = interval._hold(start, action, loads[j+2])
            peaks.append(np.max(np.abs([at(t) for t in times]), axis=0))
        worst = np.max(peaks, axis=0)
        if np.any(worst > bounds[j]+2e-12) or min(LIMIT-worst) < 1e-6:
            raise ValueError("hold outside conservative envelope")
        row = dict(mode=mode, tick=k, stage=j+1, start_s=(k+j)*.005, end_s=(k+j+1)*.005,
                   planned_pu=action, critical_vertex=_critical_vertex(peaks))
        row.update(_meter_budget(j, path[j+1], bounds[j], radius, sensitivity))
        for i, field in enumerate(cause.STATE[:3]):
            row[f"forecast_{field}_pu"] = path[j+1, i]
            row[f"corner_peak_{field}_pu"] = worst[i]
            row[f"bound_{field}_pu"] = bounds[j, i]
        yield row


def _observer(bank, prior, applied, measured, matched):
    # Scalar injection via Eq. (15)-(18), keeping the benchmark a,p and one Euler step.
    t, r, tc = (.203, .203, .0026) if matched else (.25, .30, .01)
    w, w2, s, d = bank.T
    e = measured-w
    rates = np.column_stack(((applied-s)/t+112*e, (s-d+112*t*(tc*r*35**2-1)*e)/r,
                             (w-w2+(1+t/r-t*tc*(4*.8**2+2)*35**2)*e)/tc, -t*r*tc*35**4*e))
    return bank+.005*rates, .97*prior+.03*abs(e)+1e-9


def check(traces, stops, params):
    """Check every decision and every native hold including the failed prefixes."""
    gap, selected, raw = 0., 0, 0
    offsets, radius, sensitivity = _corners()
    views, windows = {}, []

    def close(a, b, tol=2e-11):
        nonlocal gap
        delta = float(np.max(np.abs(np.subtract(a, b))))
        if not delta <= tol:
            raise ValueError("control, forecast or SI signal mismatch")
        gap = max(gap, delta)

    close(params["radius_pu"], radius)
    close(params["motor_l1_gain"], sensitivity)
    close([params["load_box_pu"], params["reserve_pu"]], [.2, 1e-6], 0.)
    omega = tau*1450/60
    torque = .0044*omega/.203
    close([params["speed_base_rad_s"], params["torque_base_nm"]], [omega, torque])
    for i, mode in enumerate(control.MODES):
        model = _transition(NOMINAL if mode in ("legacy_d1", "legacy_d0",
                                                "truth_nominal") else STAND)
        delayed = mode != "legacy_d0"
        active = mode == "handover"
        start = raw
        bank = np.array([[0., 0., m, m] for m in (-.3, 0., .3)])
        prior, plant = np.full(3, .01), np.zeros(3)
        q = integral = 0.
        y, motors = [0., 0.], [0., 0.]
        for k in range(240):
            ref = 0. if k < 8 else .2 if k < 140 else -.1
            load = 0. if k < 80 else .15 if k < 170 else -.075
            y.append(plant[0])
            if mode == "pi":
                err = ref-plant[0]
                signal = 5.28*err+integral
                command = max(-1., min(1., ceil(2*signal-.5)/2))
                if not ((signal > 1 and err > 0) or (signal < -1 and err < 0)):
                    integral += .099*err
            else:
                if mode.startswith("truth_"):
                    x = [*plant, load]
                elif mode in ("guard", "causal", "handover"):
                    x = [*_recover(y[-3:], motors[-2:]), 0.]
                else:
                    x = (1/prior)@bank/sum(1/prior)
                request = None
                if active:
                    # Equal history to date, so the independently checked legacy proposal applies.
                    test, original = traces["monitor"][k], traces["decisions"][k]
                    close([test["mode"], test["tick"], test["time_s"]], [i, k, .005*k], 0.)
                    close([q, plant[0]], [traces["native"][k]["applied_pu"],
                                          traces["contrasts"][k]["pre_w1_pu"]], 0.)
                    request = (original["command_pu"], original["second_pu"], test)
                    active = not test["switched"]
                    if not active and k+1 != len(traces["monitor"]):
                        raise ValueError("monitor continued after handover")
                guarded = mode in ("guard", "handover")
                choice, plan = _predictions(x, q if delayed else None, ref, model,
                                            radius if guarded else None, request)
                if choice is None:
                    halt = stops[mode]
                    pending = [q] if delayed else []
                    if mode == "legacy_d1":
                        pi = control.MODES.index("pi")
                        pending.insert(0, next(r["command_pu"] for r in traces["native"]
                                               if r["mode"] == pi and r["tick"] == k-1))
                    if ([halt[c] for c in ("tick", "time_s", "feasible_pairs", "target_pu",
                                           "load_pu")] != [k, k*.005, 0, ref, load]
                            or halt["unserved_queue_pu"] != pending):
                        raise ValueError("wrong refusal event")
                    close(halt["estimate_pu"], x)
                    close(halt["best_margin_pu"], plan)
                    break
                decision = traces["decisions"][selected]
                selected += 1
                close([decision[c] for c in ("mode", "tick", "time_s")], [i, k, k*.005], 0.)
                close([decision[f"est_{s}_pu"] for s in cause.STATE], x)
                close([decision[c] for c in choice], list(choice.values()))
                if guarded:
                    windows.extend(_witness(i, k, plan, offsets, radius, sensitivity))
                command = choice["command_pu"]
            applied = q if delayed else command
            if mode in ("legacy_d1", "legacy_d0", "predictor_only", "matched_bank"):
                bank, prior = _observer(bank, prior, applied, plant[0], mode == "matched_bank")
            r = traces["native"][raw]
            raw += 1
            close([r[c] for c in ("mode", "tick", "time_s", "next_time_s", "target_pu",
                                   "load_pu", "command_pu", "applied_pu")],
                  [i, k, k*.005, (k+1)*.005, ref, load, command, applied], 0.)
            plant = np.array([r[f"{n}_pu"] for n in cause.STATE[:3]])
            w, w2, s = plant
            close([r[c] for c in ("motor_rad_s", "load_rad_s", "twist_rad", "shaft_nm",
                                   "speed_margin_pu", "shaft_margin_pu")],
                  [omega*w, omega*w2, .0026*omega*s, torque*s, .8-max(abs(w), abs(w2)), .6-abs(s)])
            motors.append(applied)
            q = command
        else:
            if mode in stops:
                raise ValueError("unexpected refusal")
        views[mode] = interval.audit(traces["native"][start:raw])
    if (raw != len(traces["native"]) or selected != len(traces["decisions"])
            or len(windows) != 1920 or set(stops) != set(control.MODES[:4])):
        raise ValueError("incomplete or excess records")
    if "windows" in traces:
        verify_vertices(windows, traces["windows"])
    return dict(max_signal_residual=gap, decisions=selected, native_holds=raw,
                guard_vertex_holds=len(windows)*len(SIGNS), continuous=views), windows
