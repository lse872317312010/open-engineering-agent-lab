"""Wang et al. 10.3390/app15105476. Conditional encoder transport in OEAL current FOC.

The paper specifies neither this scheduling policy nor how to use these readings for
commutation. No missing ADRC gains, observer states or robot data are synthesized.
"""

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import partial
from importlib.metadata import version
from pathlib import Path

import numpy as np
from benchmarks.track_e import evidence, wang
from oeal.agent_tools import record_ledger_object
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, decoupling_voltage
from oeal.ir import document_hash
from oeal.model_view import _node, _param
from oeal.models import MotorParameters, PMSMState
from oeal.multiphysics import (
    JOINT_COLUMNS,
    InverterParameters,
    JointParameters,
    ThermalParameters,
    coupled_rhs,
    joint_terms,
    rk4,
    run_joint,
)
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import DEFAULT, MOTOR, stream
from oeal.transforms import inverse_park, park

import wang_figures

HERE = Path(__file__).resolve().parent
M = MotorParameters(**(MOTOR | wang.PHASE))
J = JointParameters(ratio=wang.N)
C = FOCConfig(**DEFAULT)
T = ThermalParameters()
INV = InverterParameters()
NS = 10**9
H = round(wang.PERIOD*NS)  # Fig. 5 data interval, assumed here for the measurement path
L = round(wang.LINK_S*NS)  # One transmission
U = round(C.control_period_s*NS)
TICKS = round(C.duration_s/C.control_period_s)
STEP = round(C.step_time_s/C.control_period_s)
N = wang.N
P = wang.PITCH
ARCSEC = 360*3600/math.tau

STATES = JOINT_COLUMNS[:10]
PACKETS = (
    "time_s motor_sample_s motor_arrival_s output_sample_s output_arrival_s "
    "motor_true_rad output_true_rad motor_packet_rad output_packet_rad"
).split()
DISPATCH = (
    "time_s motor_used_s output_used_s motor_age_s output_age_s theta_hat_rad omega_hat_rad_s "
    "motor_error_rad speed_error_rad_s code_speed_error_rad_s z3rate_jump_per_beta3_rad "
    "true_e_rad read_e_rad rounding_rad cross_frame_rad within_frame_rad stale_frame_rad "
    "sampled_id_a sampled_iq_a command_alpha_v command_beta_v held_alpha_v held_beta_v"
).split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def peak(arr):
    return float(np.max(np.abs(arr)))


@dataclass(frozen=True)
class Policy:
    """Two channels. Phase and latency are exact integer ns relative to frame start."""

    motor_ns: int = 0
    output_ns: int = 0
    latency_ns: int = L
    paired: bool = True
    coded: bool = True

    @property
    def phase(self):
        return self.motor_ns, self.output_ns


POLICIES = {
    "clock": Policy(latency_ns=0, coded=False),
    "coded": Policy(latency_ns=0),
    "parallel": Policy(),
    "mo_latest": Policy(output_ns=L, paired=False),
    "mo_paired": Policy(output_ns=L),
    "om_latest": Policy(motor_ns=L, paired=False),
    "om_paired": Policy(motor_ns=L),
}


def quantize(a, coded):
    return round(a/P)*P if coded else a


class Link:
    """Capture on the native RK4 grid. Release FIFO packets before same-time PI reads."""

    def __init__(self, policy):
        self.policy = policy
        # Frames -2 and -1 are a synthetic history at rest for the first secant.
        self.true = [{-2: 0., -1: 0.}, {-2: 0., -1: 0.}]
        self.available = [-1, -1]
        self.initial_e = {-1: 0.}
        self.prev = 0.

    def event(self, ns, x):
        k, offset = divmod(ns, H)
        if offset == 0:
            self.initial_e[k] = x[2]-N*x[4]
        for i, phase in enumerate(self.policy.phase):
            if offset == phase:
                self.true[i][k] = x[2+2*i]
            if offset == phase+self.policy.latency_ns:
                require(k in self.true[i] and k == self.available[i]+1, "packet order")
                self.available[i] = k

    def packet(self, i, k):
        return quantize(self.true[i][k], self.policy.coded)

    def packet_rows(self):
        rows = []
        for k in range(TICKS*U//H):
            times = []
            for phase in self.policy.phase:
                stamp = k*H+phase
                times.extend([stamp/NS, (stamp+self.policy.latency_ns)/NS])
            rows.append([k*H/NS, *times, self.true[0][k], self.true[1][k],
                         self.packet(0, k), self.packet(1, k)])
        return np.asarray(rows)

    def read(self, ns, x):
        k = min(self.available)
        km, kr = (k, k) if self.policy.paired else self.available
        m, r = self.true
        tm, tr = km*H+self.policy.motor_ns, kr*H+self.policy.output_ns
        theta, out = self.packet(0, km), self.packet(1, kr)
        speed = (theta-self.packet(0, km-1))/wang.PERIOD
        clean = (m[km]-m[km-1])/wang.PERIOD
        jump = theta-self.prev
        self.prev = theta
        now, mixed = x[2]-N*x[4], m[km]-N*r[kr]
        observed, paired, start = theta-N*out, m[k]-N*r[k], self.initial_e[k]
        return [ns/NS, tm/NS, tr/NS, (ns-tm)/NS, (ns-tr)/NS, theta, speed, theta-x[2],
                speed-x[3], speed-clean, jump, now, observed, observed-mixed, mixed-paired,
                paired-start, start-now]


def simulate(policy=None, refine=1):
    """Narrow scheduling adapter to native current PI + coupled RHS + native RK4."""
    require(C.delay_samples == 1 and INV.ripple_fraction == 0 and C.id_reference_a == 0,
            "fixture assumes one-tick vector hold, constant bus, zero d reference")
    h = round(C.integration_step_s*NS)//refine
    require(h > 0 and U % h == 0 and TICKS*U % H == 0 and H % U == 0, "clock grid")
    if policy:
        require(all(p >= 0 and p % h == 0 and p+policy.latency_ns < H
                    for p in policy.phase) and policy.latency_ns >= 0
                and policy.latency_ns % h == 0, "unaligned or overlapping packet")
    link = Link(policy) if policy else None
    nsub = U//h
    dt = C.control_period_s/nsub
    x = np.array([0.]*6+[T.ambient_c]*3)
    bw = C.bandwidth_per_s
    ki = M.stator_resistance_ohm*bw
    gains = CurrentPIParameters(M.d_inductance_h*bw, ki, M.q_inductance_h*bw, ki,
                                C.vdc_v/math.sqrt(3), C.current_limit_a, C.tracking_rate_per_s)
    pi, held = CurrentPIState(), (0., 0.)
    states, dispatch = [], []
    for tick in range(TICKS+1):
        t = tick*C.control_period_s
        require(x[6] < T.stop_winding_c and x[8] < T.stop_board_c, "thermal trip")
        states.append([t, *x])
        if tick == TICKS:
            break
        if link:
            link.event(tick*U, x)
            read = link.read(tick*U, x)
            angle, speed = read[5:7]
            # Ideal stationary current, transformed by the stale mechanical angle.
            iab = inverse_park(x[0], x[1], M.pole_pairs*x[2])
            d, q = park(*iab, M.pole_pairs*angle)
        else:
            d, q, angle, speed = x[:4]
        fd, fq = decoupling_voltage(M, PMSMState(d, q, speed, angle))
        command = current_control_step(
            gains, pi, measured_d_a=d, measured_q_a=q, period_s=C.control_period_s,
            reference_d_a=0, reference_q_a=C.iq_reference_a if tick >= STEP else 0,
            feedforward_d_v=fd, feedforward_q_v=fq,
        )
        pi = command.next_state
        pending = inverse_park(command.vd_v, command.vq_v, M.pole_pairs*angle)
        if link:
            dispatch.append([*read, d, q, *pending, *held])
        rhs = partial(coupled_rhs, motor=M, joint=J, thermal=T, control=C, inverter=INV,
                      alpha=held[0], beta=held[1], load_nm=0.)
        for j in range(nsub):
            if link and j:
                link.event(tick*U+j*h, x)
            x = rk4(rhs, t+j*dt, x, dt)
        held = pending
    return np.asarray(states), np.asarray(dispatch), link.packet_rows() if link else None


def hermite(x, pos, offset):
    """Independent angle check from bounding control positions and velocities."""
    a = offset/U
    start = np.arange(0, TICKS, H//U)
    left, r = x[start], x[start+1]
    return ((1+2*a)*(1-a)**2*left[:, pos]+a*a*(3-2*a)*r[:, pos]
            + C.control_period_s*a*(1-a)*((1-a)*left[:, pos+1]-a*r[:, pos+1]))


def inspect(policy, result, native):
    state, d, packets = result
    ns = np.arange(TICKS)*U
    x = state[:-1]
    require(packets.shape == (30, len(PACKETS)) and d.shape == (600, len(DISPATCH))
            and state.shape == (601, len(STATES)), "shape")
    np.testing.assert_allclose(d[:, 0], x[:, 0], atol=1e-16, rtol=0)
    np.testing.assert_array_equal(state[:, 0], native[:, 0])
    np.testing.assert_allclose(packets[:, 0], np.arange(len(packets))/1000, atol=1e-16, rtol=0)

    # Independent newest-eligible timestamp via exact integer quotients.
    stamps = np.array(policy.phase)[:, None]
    frame = (ns-stamps-policy.latency_ns)//H
    if policy.paired:
        frame[:] = frame.min(axis=0)
    sample = frame*H+stamps
    require(np.all(sample+policy.latency_ns <= ns), "future reading")
    np.testing.assert_array_equal(d[:, 1:3].T, sample/NS)
    np.testing.assert_array_equal(d[:, 3:5].T, (ns-sample)/NS)
    cross = int(np.sum(frame[0] != frame[1]))
    require(cross == (0 if policy.paired else TICKS*U//H), "unexpected unequal frame count")
    for i, phase in enumerate(policy.phase):
        stamp = np.arange(len(packets))*H+phase
        np.testing.assert_array_equal(packets[:, 1+2*i], stamp/NS)
        np.testing.assert_array_equal(packets[:, 2+2*i], (stamp+policy.latency_ns)/NS)
    capture = np.stack((hermite(state, 3, policy.motor_ns),
                        hermite(state, 5, policy.output_ns)), axis=1)
    reconstruction = peak(capture-packets[:, 5:7])
    require(reconstruction < 5e-10, "interpolated capture")
    # Resolve held samples and secant from packet rows only, including rest history.
    exact = np.vstack((np.zeros((2, 2)), packets[:, 5:7]))
    code = np.rint(exact/P)*P if policy.coded else exact
    np.testing.assert_array_equal(code[2:], packets[:, 7:9])
    m, o = frame+2
    theta, out = code[m, 0], code[o, 1]
    vel = (theta-code[m-1, 0])/wang.PERIOD
    np.testing.assert_array_equal(d[:, 5], theta)
    np.testing.assert_array_equal(d[:, 6], vel)
    np.testing.assert_array_equal(d[:, 7], theta-x[:, 3])
    np.testing.assert_array_equal(d[:, 8], vel-x[:, 4])
    np.testing.assert_array_equal(d[:, 9], vel-(exact[m, 0]-exact[m-1, 0])/wang.PERIOD)
    np.testing.assert_array_equal(d[:, 10], np.diff(theta, prepend=0.))
    np.testing.assert_array_equal(d[:, 12], theta-N*out)
    strain = np.array([joint_terms(row, J)[1] for row in x[:, 3:7]])
    e = N*(strain+J.transmission_error_rad*np.sin(x[:, 3]))
    np.testing.assert_allclose(d[:, 11], e, rtol=0, atol=1e-14)
    residual = peak(d[:, 12]-e-d[:, 13:17].sum(axis=1))
    require(residual < 1e-14 and peak(d[:, 13]) <= (1+N)*P/2+1e-14
            and peak(d[:, 9]) <= P/wang.PERIOD+1e-12, "component or rounding bound")
    require((peak(d[:, 14]) > 0) == bool(cross), "cross-frame term")
    # Complex rotation is independent of OEAL's two real Park transforms.
    rot = np.exp(1j*M.pole_pairs*(x[:, 3]-theta))
    current = x[:, 1]+1j*x[:, 2]
    measured = d[:, 17]+1j*d[:, 18]
    dq_error = peak(measured-current*rot)
    reverse = peak(measured-current*rot.conj())
    require(dq_error < 1e-13 and reverse > .1, "Park orientation")
    np.testing.assert_array_equal(d[1:, 21:23], d[:-1, 19:21])
    require(peak(d[0, 21:23]) == 0. and peak(d[:, 19:21]-d[:, 21:23]) > 1.,
            "command hold negative test")
    return dict(
        mismatched_frame_ticks=cross, maximum_motor_age_us=int(np.max(ns-sample[0])//1000),
        first_motor_read_us=int(ns[np.flatnonzero(frame[0] == 0)[0]]//1000),
        peak_abs_difference_from_direct={STATES[i]: peak(state[:, i]-native[:, i])
                                         for i in (1, 2, 3, 4, 5, 6)},
        peak_abs_e_components_arcsec={DISPATCH[i]: peak(d[:, i])*ARCSEC for i in range(13, 17)},
        peak_abs_e_error_arcsec=peak(d[:, 12]-e)*ARCSEC,
        peak_abs_speed_error_rad_s=peak(d[:, 8]), peak_abs_code_only_rad_s=peak(d[:, 9]),
        peak_abs_z3rate_jump_per_beta3_rad=peak(d[:, 10]),
        checks=dict(capture_hermite_rad=reconstruction, e_balance_rad=residual, park_a=dq_error,
                    negative_wrong_park_a=reverse,
                    negative_no_hold_v=peak(d[:, 19:21]-d[:, 21:23])),
    )


def rigid():
    """Exact schedule and secant diagnostics at the labelled speeds, interpreted as motor rpm."""
    results = {}
    for rpm in (100, 1000, wang.RATED_RPM):
        per_ns = Fraction(rpm*360*3600, 60*NS)
        step = Fraction(rpm*H*2**wang.BITS, 60*NS)
        code = [round(k*step) for k in range(step.denominator+1)]
        errors = [v-u-step for u, v in zip(code[:-1], code[1:], strict=True)]
        mean_square = sum(x*x for x in errors)/len(errors)
        fraction = step % 1
        require(sum(errors) == 0 and mean_square == fraction*(1-fraction), "secant count cycle")
        # At t=kH+U, L < U < 2L: only the first of the serial transfers has arrived.
        times = dict(mo_latest=(0, L-H), mo_paired=(-H, L-H),
                     om_latest=(L-H, 0), om_paired=(L-H, -H))
        exact = {key: (m-o)*per_ns for key, (m, o) in times.items()}
        results[str(rpm)] = dict(
            unrounded_arcsec_at_frame_plus_50us={k:float(x) for k,x in exact.items()},
            motor_code_step=str(step), frames_per_cycle=step.denominator,
            secant_error_counts=[str(x) for x in errors], mean_square_counts=str(mean_square),
            rms_speed_error_rad_s=math.sqrt(mean_square)*P/wang.PERIOD,
        )
    require(L < U < 2*L < H and results["1500"]["unrounded_arcsec_at_frame_plus_50us"] == {
        "mo_latest": 31104, "mo_paired": -1296, "om_latest": -31104, "om_paired": 1296,
    }, "rigid clock sensitivity")
    return results


def lean_audit():
    release = subprocess.check_output(["lean", "--version"], text=True).strip()
    require(release.startswith("Lean (version 4.29.0,"), "expected Lean 4.29.0")
    output = subprocess.check_output(["lean", "WangTiming.lean"], cwd=HERE, text=True,
                                     stderr=subprocess.STDOUT)
    axioms = {}
    for line in output.splitlines():
        m = re.fullmatch(r"'WangTiming\.(\w+)' (?:does not depend on any axioms|"
                         r"depends on axioms: \[([^\]]*)\])", line)
        require(m is not None and m[1] not in axioms, "unexpected Lean output")
        deps = m[2].split(", ") if m[2] else []
        require(set(deps) <= {"propext", "Classical.choice", "Quot.sound"}, "axiom mismatch")
        axioms[m[1]] = deps
    require(set(axioms) == {"esoTransfer", "jump", "components", "serial"}, "missing proof")
    return dict(status="checked", version=release, axioms=axioms, scope="conditional algebra")


def graph():
    nodes = [
        _node("joint", None, "Native coupled PMSM and reducer", "oeal.multiphysics.coupled_rhs",
              "Synthetic OEAL states on a native RK4 grid",
              [_param("N", N, "1"), _param("step", C.integration_step_s, "s", "nominal")], []),
        _node("link", None, "Conditional encoder link", "wang_timing.Link.event",
              "Independent channel capture and arrival clocks",
              [_param("period", wang.PERIOD, "s"), _param("latency", wang.LINK_S, "s",
                                                        "if transmitted")], []),
        _node("read", "link", "Packet dispatch", "wang_timing.Link.read",
              "Newest available packets or both from one frame", [], []),
        _node("pi", None, "Current PI", "oeal.current_control.current_control_step",
              "Commutation and decoupling use the selected motor channel",
              [_param("period", C.control_period_s, "s")], []),
        _node("hold", "pi", "Voltage hold", "wang_timing.simulate",
              "One full tick before applying the stationary vector", [], []),
        _node("probe", None, "Residual and observer diagnostics", wang.DOI,
              "Only motor angle and its secant feed the current loop", [], []),
    ]
    owners = {**dict.fromkeys(STATES, "joint"), **dict.fromkeys(PACKETS[1:], "link"),
              **dict.fromkeys(DISPATCH[1:7], "read"), **dict.fromkeys(DISPATCH[7:17], "probe"),
              **dict.fromkeys(DISPATCH[17:21], "pi"), **dict.fromkeys(DISPATCH[21:], "hold")}
    targets = dict(motor_angle_rad=["link", "probe"], load_angle_rad=["link", "probe"],
                   motor_packet_rad=["read"], output_packet_rad=["read"],
                   theta_hat_rad=["pi", "probe"], omega_hat_rad_s=["pi", "probe"],
                   command_alpha_v=["hold"], command_beta_v=["hold"],
                   held_alpha_v=["joint"], held_beta_v=["joint"])
    return dict(nodes=nodes, owners=owners, targets=targets)


def run_record(lean=False):
    source = evidence.provenance("wang")
    papers = wang_figures.audit()
    proof = lean_audit() if lean else dict(status="not_run")
    reference = run_joint(M, C, J, T, INV, load_nm=0.)
    native = reference["samples"][:, :len(STATES)]
    direct, _, _ = simulate()
    require(not np.any(reference["samples"][:, -1]), "direct thermal trip")
    np.testing.assert_array_equal(direct, native)
    runs = {"direct_state": dict(trace=stream(STATES, direct, "control_ticks_and_endpoint"),
                                  targets={}, source="native state for commutation and speed")}
    checks = dict(native_direct_max_abs=peak(direct-native), policies={})
    samples = {}
    for key, policy in POLICIES.items():
        result = simulate(policy)
        checks["policies"][key] = inspect(policy, result, native)
        samples[key] = result
    # Negative controls. Output arrival cannot matter unless it gates motor publication.
    np.testing.assert_array_equal(samples["parallel"][0], samples["mo_latest"][0])
    np.testing.assert_array_equal(samples["om_paired"][0], samples["om_latest"][0])
    for order in ("mo", "om"):
        first = samples[order+"_latest"]
        paired = samples[order+"_paired"]
        delta = peak(first[0][:, 1]-paired[0][:, 1])
        readout = peak(first[1][:, 12]-paired[1][:, 12])*ARCSEC
        require((delta > .001 if order == "mo" else delta == 0.) and readout > 1.,
                "publication policy lacks expected effect")
        checks[order+"_latest_vs_paired"] = dict(peak_abs_id_a=delta,
                                                 peak_abs_read_e_arcsec=readout)
    checks["refinement"] = {}
    for key in ("mo_paired", "om_latest"):
        fine = simulate(POLICIES[key], refine=2)
        samples[key+"_fine"] = fine
        inspect(POLICIES[key], fine, native)
        coarse = samples[key]
        np.testing.assert_array_equal(fine[2][:, 7:9], coarse[2][:, 7:9])
        diff = {name: peak(fine[0][:, i]-coarse[0][:, i]) for i, name in enumerate(STATES)}
        require(max(diff.values()) < 1e-9, "state refinement drift")
        checks["refinement"][key] = dict(peak_abs=diff, identical_code_packets=True)
    for key, (state, dispatch, packets) in samples.items():
        policy = POLICIES[key.removesuffix("_fine")]
        meta = dict(policy=asdict(policy), step_s=C.integration_step_s/(2 if "_fine" in key else 1))
        runs[key+"_state"] = dict(**meta, trace=stream(STATES, state, "control_ticks_and_endpoint"))
        runs[key+"_read"] = dict(**meta, trace=stream(DISPATCH, dispatch, "solver_samples"))
        runs[key+"_packets"] = dict(**meta, trace=stream(PACKETS, packets, "solver_samples"))
    settings = dict(
        **reference["parameters"], load_nm=0., angle_period_s=wang.PERIOD,
        history="rest at all negative times, rotor and output zero, thermal equilibrium",
        operator="Unwrapped angles, nearest 20-bit codes with ties to even where enabled. "
                 "Last two motor packets give a backward secant. Read before PI, hold one tick.",
        table1=dict(ratio=N, phase=wang.PHASE, bits=wang.BITS, rated_speed_rpm=wang.RATED_RPM),
        assumed_link_s=wang.LINK_S, sensor_policies={k: asdict(v) for k,v in POLICIES.items()},
        synthetic="All remaining OEAL parameters, PI, references and availability policies.")
    require(source == evidence.provenance("wang"), "source changed during run")
    scripts = ["wang_timing.py", "wang_figures.py", "WangTiming.lean", "test_wang_timing.py"]
    return dict(
        **evidence.BOUNDARY, binding="wang", doi=wang.DOI, url=wang.URL, provenance=source,
        title="Robot Joint Vibration Suppression Method Based on Improved ADRC",
        scope="Conditional packet feedback into synthetic OEAL current FOC. No author ADRC "
              "realization, figure reproduction or scientific performance validation.",
        runtime=dict(python=platform.python_version(), numpy=np.__version__,
                     pillow=version("Pillow"), jsonschema=version("jsonschema")),
        supplementary_sha256={f: hashlib.sha256((HERE/f).read_bytes()).hexdigest()
                              for f in scripts},
        lean=proof, checks=checks, rigid_motor_rpm=rigid(), independent_figures=papers,
        blockers=["Packet timestamps, bus topology, sensing, filtering and actuator conventions",
                  "Eq. 19 force to Eq. 26 acceleration conversion, vibration coefficients",
                  "Eq. 28 or Fig. 6 wiring, ESO/PI gains, TD realization, robot motion records"],
        settings=settings, settings_sha256=document_hash(settings), runs=runs, **graph(),
        raw_sha256=document_hash({k:v["trace"] for k,v in runs.items()}),
    )


def export(output, *, verify=False, lean=False):
    record = run_record(lean)
    if verify:
        evidence._contents(output, {"ledger", "wang", "summary.json"})
        evidence._contents(output/"ledger", {document_hash(record)+".json"})
    else:
        output.mkdir(parents=True, exist_ok=False)
        (output/"ledger").mkdir()
    record_ledger_object(output/"ledger", record, verify_existing=verify)
    summary = evidence.project(output, record, verify=verify)
    checks = record["checks"]
    summary.update(
        doi=wang.DOI, lean=record["lean"]["status"], direct_max_abs=checks["native_direct_max_abs"],
        sensitivity={key: checks[key] for key in ("mo_latest_vs_paired","om_latest_vs_paired")},
        motor_rpm_1500_arcsec=record["rigid_motor_rpm"]["1500"]["unrounded_arcsec_at_frame_plus_50us"],
        visible_spans={k: dict(unit=v["unit"], spans={name: c["span"] for name,c in
            v["readings"]["threshold_30_gap_0"]["visible"].items()})
            for k,v in record["independent_figures"]["figures"].items()})
    path = output/"summary.json"
    if verify:
        require(document_hash(read_json(path)) == document_hash(summary), "wrong summary")
    else:
        _write_json(path, summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="target directory")
    parser.add_argument("--verify", action="store_true", help="recompute and compare, read only")
    parser.add_argument("--lean", action="store_true", help="include Lean 4.29.0 checks")
    args = parser.parse_args()
    print(json.dumps(export(args.output, verify=args.verify, lean=args.lean),
                     indent=2, allow_nan=False))
