"""Inject #117 Loop.issue at the command boundary of the unchanged #138 trace."""

import math

import numpy as np
from basis import CFG, NUM, POLICIES, require
from scipy.linalg import eigvals


class CommandPort:
    """Pass only user feedback and the previous request to the frozen controller."""

    def __init__(self, producer, loop, release):
        self.provider = producer
        self.inner = loop
        self.nominal = loop.nominal
        self.pi = loop.pi
        self.release = release
        self.log = []
        self.reason = 0
        self.clipped = False
        self.eq = loop.eq

    @property
    def eq(self):
        return self.inner.eq

    @eq.setter
    def eq(self, voltage):
        require(not self.log, "cannot update bias during a run")
        self.inner.eq = voltage
        if hasattr(self.inner, "returner"):
            self.inner.returner = self.provider.NominalReturn(
                self.nominal, voltage, self.pi.voltage_limit_v, CFG["max_horizon_ticks"]
            )
        self.carry = self.provider.Word(voltage, voltage)

    def command(self, current, memory, error, ref):
        released = len(self.log) >= self.release
        first, second, mem, err, self.clipped, self.reason, horizon = self.inner.issue(
            current, memory, error, ref, self.carry, released, self.clipped, self.reason
        )
        self.log.append((self.clipped, self.reason, horizon))
        self.carry = second
        return first, second, mem, err


class Schedule:
    """#138 requests the physical plant first, then an independent nominal controller."""

    def __init__(self, src, t, policy, tuning):
        self.src = src
        self.hu = src.hu
        self.producer = src.producer
        self.t = t
        self.policy = policy
        self.tuning = tuning
        self.first = True
        self.port = None

    def loop(self, hz, scale, gain):
        require(hz == self.t.hz and gain == CFG["paper_gain"], "unexpected clock source")
        if self.first:
            self.first = False
            require(scale == self.t.scale, "wrong physical inductance")
            return self.src.loop(hz, scale, gain)
        require(scale == 1 and self.port is None, "only a single nominal controller allowed")
        case, tune, _ = self.tuning
        inner = self.producer.Loop(self.hu, CFG, case, 1, POLICIES[self.policy], tune)
        self.port = CommandPort(self.producer, inner, self.t.release)
        return self.port, None

    def run(self):
        from simulate import trace

        z = trace(self, self.t)
        require(len(self.port.log) == self.t.ticks, "command count")
        flags = np.asarray(self.port.log, dtype="u1")
        return dict(z, charged=flags[:, 0], trigger=flags[:, 1], horizon=flags[:, 2])


def calibration(src, hz):
    spec = src.producer.calibrate(src.hu, CFG, hz)
    _, tune, bw = spec
    v = src.verifier
    actual = v.Reference(CFG, hz, 1, "hu_dual", tune).bandwidth()
    matched = v.Reference(CFG, hz, 1, "pi", tune).bandwidth()
    error = max(abs(actual / bw - 1), abs(matched / bw - 1), abs(matched / actual - 1))
    require(error <= CFG["checks"]["bandwidth_relative"], "tuning mismatch")
    return spec, dict(
        tune_rad_s=float(tune),
        hu_hz=float(bw),
        expm_hz=float(actual),
        pi_hz=float(matched),
        relative=float(error),
        beta=-math.expm1(-tune * CFG["period_s"]),
    )


def local_limit(src, t, tuning):
    case, tune, _ = tuning
    v = src.verifier
    loop = src.producer.Loop(src.hu, CFG, case, t.scale, POLICIES["edge"], tune)
    theoretical = v.Reference(CFG, t.hz, t.scale, POLICIES["edge"], tune)
    M = loop.jacobian()
    N = theoretical.local_A
    radius = float(max(abs(eigvals(N))))
    delta = float(np.max(abs(M - N)))
    error = abs(float(max(abs(eigvals(M)))) - radius)
    require(delta <= NUM["local_jacobian_abs"] and error <= NUM["local_radius_abs"], "local law")
    return dict(
        hz=t.hz,
        scale=t.scale,
        matrix=M.tolist(),
        reference=N.tolist(),
        rho=radius,
        jacobian_abs=delta,
        radius_abs=error,
    )
