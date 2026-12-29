"""Stand stress transfer. Only the two original stressed prefixes are replayed."""

import csv
import hashlib
import io
from math import cos, sqrt

import numpy as np

from benchmarks import track_f_synthetic as b
from experiments.track_f.audit import bound_inputs
from experiments.track_f.wrobel.model import Mechanics
from experiments.track_f.wrobel.reference import ackermann
from experiments.track_f_engineering import drive

from . import cause

MODES = ("legacy_d1", "legacy_d0", "predictor_only", "truth_nominal", "truth_matched",
         "matched_bank", "causal", "guard", "handover", "pi")
UV = np.array(drive.PAIRS)
LIMITS = np.array([.8, .8, .6])
LOAD_BOX = max(abs(d) for _, d in drive.CASES.values())
RESERVE = 1e-6  # engineering numerical headroom, not a sensor specification


class Stand:
    """Exact held predictor and three-reading motor-only reconstruction."""

    def __init__(self, table):
        from scipy.linalg import expm

        self.t = t = table["t1_s"]
        tc = table["tc_s"]
        if t != table["t2_s"] or table != dict(t1_s=.203, t2_s=.203, tc_s=.0026,
                                                j_kg_m2=.0044, speed_rpm=1450):
            raise ValueError("the guard is specialized to the symmetric stand")
        # State [w1, w2, shaft, load]. Last column injects the held motor command.
        a, self.gain, _ = ackermann(table, dict(a=.8, p_per_s=35.))
        self.a = a
        z = expm(b.H*np.block([[a, np.array([[1/t], [0], [0], [0]])], [np.zeros((1, 5))]]))
        self.model = z[:4, :4], z[:4, 4]
        f, e, d = z[:3, :3], z[:3, 3], z[:3, 4]
        obs = np.stack([np.eye(3)[0], f[0], (f@f)[0]])
        self.condition = float(np.linalg.cond(obs))
        self.lift = np.linalg.solve(obs.T, (f@f).T).T

        def response(p):
            end = np.column_stack((f@p, p))
            measured = np.array([[0., 0.], [p[0], 0.], end[0]])
            return end-self.lift@measured

        self.drive = response(d)
        # Past loads affect the reconstructed initial state. Every future hold
        # introduces a fresh, independently bounded unknown, including the queue.
        columns, gain = response(e), self.lift
        radius, sensitivity = [], []
        for _ in range(5):
            radius.append(LOAD_BOX*abs(columns).sum(axis=1))
            sensitivity.append(abs(gain).sum(axis=1))
            columns, gain = np.column_stack((f@columns, e)), f@gain
        self.radius = np.array(radius)
        self.gain_l1 = np.array(sensitivity)
        self.sec = 1/cos(.5*b.H*sqrt(2/(t*tc)))

    def estimate(self, speeds, applied):
        # No current or future load, load speed, shaft measurement or preview.
        return np.r_[self.lift@speeds+self.drive@applied, 0.]

    def envelope(self, path, actions):
        """Magnitude bounds throughout every hold, not just at its endpoints."""
        endpoints = abs(path[:, :, :3])+self.radius
        bound = np.maximum(endpoints[:, :-1], endpoints[:, 1:])
        # Sine interpolation around (u+load)/2 has positive weights summing to [1,sec].
        shaft = self.sec*bound[:, :, 2]+(self.sec-1)*(abs(actions)+LOAD_BOX)/2
        bound[:, :, 2] = shaft
        # Integrate the derivative bound from the nearer endpoint.
        bound[:, :, 0] += .5*b.H/self.t*(abs(actions)+shaft)
        bound[:, :, 1] += .5*b.H/self.t*(LOAD_BOX+shaft)
        return bound


def select(x, target, pending, model, guard=None, proposal=None):
    phi, gain = model
    actions = UV[:, [0, 1, 1]]
    if pending is not None:
        actions = np.column_stack((np.full(len(UV), pending), actions))
    paths = [np.tile(x, (len(UV), 1))]
    for torque in actions.T:
        paths.append(paths[-1]@phi.T+torque[:, None]*gain)
    path = np.stack(paths, axis=1)
    y = path[:, -3:]
    cost = (3*(y[:, :, 0]-target)**2+6*(y[:, :, 1]-target)**2+.5*y[:, :, 2]**2).sum(axis=1)
    cost += .03*(UV[:, 0]**2+2*UV[:, 1]**2)
    center = (LIMITS-abs(path[:, 1:, :3])).min(axis=1)
    margin = (LIMITS-guard.envelope(path, actions)).min(axis=1) if guard else center
    ok = np.flatnonzero(margin.min(axis=1) >= (RESERVE if guard else 0.))
    if not len(ok):
        return dict(feasible_pairs=0, best_margin_pu=float(margin.min(axis=1).max()))
    candidates = ok
    diagnostics = {}
    if proposal is not None:
        # Only u is committed. Retain it whenever any conservative continuation v exists.
        mask = UV[:, 0] == proposal[0]
        keep = ok[mask[ok]]
        if len(keep):
            candidates = keep
        diagnostics["monitor"] = dict(proposed_pu=proposal[0], proposed_second_pu=proposal[1],
            plan_margin_pu=min(margin[drive.PAIRS.index(proposal)]),
            best_same_u_pu=margin[mask].min(axis=1).max(), continuations=len(keep),
            best_any_pu=margin.min(axis=1).max(), switched=int(not len(keep)))
    j = candidates[np.argmin(cost[candidates])]
    return dict(feasible_pairs=len(ok), center_pairs=int(sum(center.min(axis=1) >= 0.)),
                command_pu=UV[j, 0], second_pu=UV[j, 1], cost=cost[j],
                next_shaft_pu=path[j, 1, 2], speed_margin_pu=min(margin[j, :2]),
                shaft_margin_pu=margin[j, 2], center_margin_pu=min(center[j]), **diagnostics)


def _closed(mode, rig, stand, monitor):
    model = b.transition() if mode == "truth_nominal" else stand.model
    a, gain = (stand.a, stand.gain) if mode == "matched_bank" else (b.A, b.observation_gain())
    input_vector = np.array([1/stand.t, 0., 0., 0.]) if mode == "matched_bank" else b.B
    banks = np.array([[0., 0., v, v] for v in (-.3, 0., .3)])
    costs = np.full(3, .01)
    si, pending, integral = np.zeros(4), 0., 0.
    readings = applied = [0., 0.]  # zero rest before k=0
    supervising = mode == "handover"
    nominal = b.transition()
    amp, step = drive.CASES["stress"]
    rows, decisions = [], []
    for k in range(drive.N):
        target = 0. if k < 8 else amp if k < 140 else -amp/2
        load = 0. if k < 80 else step if k < 170 else -step/2
        motor = si[1]/rig.speed
        key = dict(mode=MODES.index(mode), tick=k, time_s=k*b.H)
        if mode == "pi":
            error = target-motor
            raw = drive.KP*error+integral
            command = min(b.MOVES, key=lambda m: abs(raw-m))
            if not (abs(raw) > 1 and raw*error > 0):
                integral += drive.KI*b.H*error
        else:
            proposal = None
            if supervising or mode in ("predictor_only", "matched_bank"):
                bank = np.average(banks, weights=1/costs, axis=0)
                innovation = motor-banks[:, 0]
                costs = .97*costs+.03*abs(innovation)+1e-9
                banks += b.H*(banks@a.T+pending*input_vector+innovation[:, None]*gain)
            if supervising:
                old = select(bank, target, pending, nominal)
                if not old["feasible_pairs"]:
                    raise ValueError("legacy refusal before planned handover")
                proposal = old["command_pu"], old["second_pu"]
            if mode.startswith("truth_"):
                x = rig.from_si(si, load)  # privileged diagnostic, current load held
            elif mode in ("causal", "guard", "handover"):
                x = stand.estimate([*readings, motor], applied)
            else:
                x = bank
            guard = stand if mode in ("guard", "handover") else None
            choice = select(x, target, pending, model, guard, proposal)
            state = {f"est_{var}_pu": y for var, y in zip(cause.STATE, x, strict=True)}
            if not choice["feasible_pairs"]:
                return rows, decisions, dict(**key, **choice, target_pu=target, load_pu=load,
                                             estimate_pu=x.tolist(), unserved_queue_pu=[pending])
            if supervising:
                trial = choice.pop("monitor")
                monitor.append(key | trial)
                supervising = not trial["switched"]
            decisions.append(key | state | choice)
            command = choice["command_pu"]
        for _ in range(10):
            si = rig.advance(si, pending, load, b.H/10)
        fields = {c[2:]: y for c, y in drive._post("s", si, load, rig).items()}
        rows.append(dict(**key, next_time_s=(k+1)*b.H, target_pu=target, load_pu=load,
                         command_pu=command, applied_pu=pending, **fields))
        readings, applied = [readings[1], motor], [applied[1], pending]
        pending = command
    return rows, decisions, None


def _legacy(raw, delay):
    """Project archived signals and check the shared selector on the original states."""
    model = b.transition()
    rows, decisions = [], []
    for r in raw:
        key = dict(mode=MODES.index(f"legacy_d{delay}"), tick=r["tick"], time_s=r["time_s"])
        fields = {k[4:]: v for k, v in r.items() if k.startswith("mpc_")}
        est = {k: v for k, v in fields.items() if k.startswith("est_")}
        choice = select(list(est.values()), r["target_pu"], fields["applied_pu"] if delay else None,
                        model)
        for k in ("command_pu", "second_pu", "cost", "feasible_pairs"):
            if abs(choice[k]-fields[k]) > 2e-12:
                raise ValueError("original MPC decision changed")
        decisions.append(key | est | choice)
        cols = ("command_pu", "applied_pu", "w1_pu", "w2_pu", "shaft_pu", "motor_rad_s",
                "load_rad_s", "twist_rad", "shaft_nm", "speed_margin_pu", "shaft_margin_pu")
        rows.append(dict(**key, next_time_s=r["next_time_s"], target_pu=r["target_pu"],
                         load_pu=r["load_pu"], **{c: fields[c] for c in cols}))
    return rows, decisions


def run():
    table = bound_inputs("wrobel")[2]["stand"]
    rig, stand = Mechanics(table), Stand(table)
    native, decisions, stops, prefixes, monitor = [], [], {}, {}, []
    for mode in MODES:
        if mode.startswith("legacy"):
            delay = int(mode[-1])
            raw, summary = drive._trial(1, delay, rig)
            prefixes[delay] = raw
            rows, chosen = _legacy(raw, delay)
            stop = summary["rejection"]
        else:
            rows, chosen, stop = _closed(mode, rig, stand, monitor)
        if stop:
            stops[mode] = stop
        native.extend(rows)
        decisions.extend(chosen)
    for r, pi in zip(prefixes[1], rows[:len(prefixes[1])], strict=True):
        if any(pi[c] != r["pi_"+c] for c in ("command_pu", "applied_pu", "w1_pu",
                                              "w2_pu", "shaft_pu")):
            raise ValueError("PI continuation changed the original prefix")
    contrasts, protocol = cause.run(prefixes[1], stops["legacy_d1"])
    subset_hashes = {}
    for delay, prefix in prefixes.items():
        text = io.StringIO()
        writer = csv.DictWriter(text, fieldnames=prefix[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(prefix)
        subset_hashes[f"legacy_d{delay}"] = hashlib.sha256(text.getvalue().encode()).hexdigest()
    params = dict(order=list(MODES), stand=table, speed_base_rad_s=rig.speed,
                  torque_base_nm=rig.torque,
                  shaft_stiffness_nm_per_rad=rig.joint.stiffness_nm_per_rad,
                  prefix_sha256=subset_hashes, tick_s=b.H, native_substeps=10,
                  command_levels_pu=list(b.MOVES), limit_pu=LIMITS.tolist(),
                  state_order=list(cause.STATE), T1_T2_Tc_nominal_s=[b.T1, b.T2, b.TC],
                  unserved_queue_order=dict(legacy_d1=["pi", "mpc"], legacy_d0=[],
                                            predictor_only=["mpc"], truth_nominal=["mpc"]),
                  scheduled_ticks=drive.N, target_pu_at_tick={"0": 0., "8": .2, "140": -.1},
                  load_pu_at_tick={"0": 0., "80": .15, "170": -.075},
                  observer_a_p=[.8, 35.], bank_initial_torque_pu=[-.3, 0., .3],
                  initial_cost_forgetting_additive=[.01, .97, 1e-9], pi_kp_ki=[drive.KP, drive.KI],
                  cost_w1_w2_shaft_drive=[3., 6., .5, .03], forecast_and_free_horizons=[3, 2],
                  load_box_pu=LOAD_BOX, reserve_pu=RESERVE, radius_pu=stand.radius.tolist(),
                  cond_observability=stand.condition, motor_l1_gain=stand.gain_l1.tolist())
    traces = dict(native=native, decisions=decisions, contrasts=contrasts, monitor=monitor)
    return traces, stops, params, protocol
