"""Independent RL/tick-clock checks for the delayed startup guard."""

import math
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_startup_guard import StartupPolicy, guarded_candidate, handover_weight
from p9_target_controller import candidate

TS, R, L, BUS = 50e-6, 0.34716, 0.00135, 10.8
PARAMS = dict(
    ts_s=TS, resistance_ohm=R, ld_h=L, lq_h=L, pm_wb=0.06548, pole_pairs=4, current_limit_a=0.88
)


def vector(abc):
    a, b, c = abc
    return complex((2 * a - b - c) / 3, (b - c) / math.sqrt(3))


def phases(v):
    return (
        v.real,
        -v.real / 2 + math.sqrt(3) * v.imag / 2,
        -v.real / 2 - math.sqrt(3) * v.imag / 2,
    )


class PWM:
    def __init__(self):
        self.previous, self.realized = 0j, 0j

    def duty_ratios(self, u, bus):
        ph = phases(u)
        common = (max(ph) + min(ph)) / 2
        return tuple(min(1, max(0, 0.5 + (p - common) / bus)) for p in ph)

    def output(self, ts, u, bus, w):
        d = self.duty_ratios(u, bus)
        return d, bus * vector(d)

    def update(self, u):
        self.realized, self.previous = (self.previous + u) / 2, u

    def get_realized_voltage(self):
        return self.realized


class TestSourcePort:
    __test__ = False
    _abc_to_complex = staticmethod(vector)

    def __init__(self):
        self.control = SimpleNamespace(pwm=PWM())
        self.config, self.diagnostics = {}, {}

    def step(self, *, i_abc_a, dc_bus_v, speed_ref_rad_s):
        pwm = self.control.pwm
        self.diagnostics["observer_u"] = pwm.get_realized_voltage()
        return pwm(TS, complex(speed_ref_rad_s), dc_bus_v, 0)


def test_delay_model_projection_and_feedback_of_issued_voltage():
    policy = StartupPolicy(TestSourcePort(), R, L, TS, 0.88, "direct", True)
    a, b = math.exp(-R * TS / L), -math.expm1(-R * TS / L) / R
    current, pending = 0j, 0j
    e = 0.6 + 0.2j
    issued = [0j, 0j]
    active = 0
    for tick in range(100):
        d = policy.step(i_abc_a=phases(current), dc_bus_v=BUS, speed_ref_rad_s=4)
        next_i = a * current + b * (pending - e)
        voltage = BUS * vector(d)
        expected_i = a * next_i + b * (voltage - e)
        obs = policy.diagnostics
        assert obs["observer_u"] == pytest.approx(sum(issued[-2:]) / 2, abs=2e-14)
        if tick:
            assert complex(obs["disturbance_alpha_v"], obs["disturbance_beta_v"]) == pytest.approx(
                e
            )
            assert obs["predicted_pending_current_a"] == pytest.approx(abs(next_i))
            assert obs["predicted_issued_current_a"] == pytest.approx(abs(expected_i))
            assert abs(expected_i) <= 0.54 + 1e-12
        active += obs["guard_active"]
        issued.append(voltage)
        current, pending = next_i, voltage
    assert active > 60


def test_alignment_handover_weights_and_reference_clocks():
    policy = StartupPolicy(TestSourcePort(), R, L, TS, 0.88, "align", False)
    assert [handover_weight(t) for t in (0, 0.004, 0.005, 0.006, 1)] == pytest.approx(
        [0, 0, 0.5, 1, 1]
    )
    for tick in range(122):
        policy.step(i_abc_a=(0, 0, 0), dc_bus_v=BUS, speed_ref_rad_s=-2)
        obs = policy.diagnostics
        assert obs["internal_speed_ref_rad_s"] == pytest.approx(-2 * handover_weight(tick * TS))
        if tick == 20:
            assert obs["align_iref_a"] == pytest.approx(0.125)
        if tick in (40, 80, 100):
            assert obs["align_iref_a"] == pytest.approx(0.25)
        if tick >= 120:
            assert obs["startup_blend"] == 1
            assert obs["v_candidate_alpha_v"] == pytest.approx(obs["v_vhz_alpha_v"])


def test_both_switches_off_matches_verified_source():
    path = os.environ.get("OEAL_MOTULATOR_ROOT")
    if not path:
        pytest.skip("set OEAL_MOTULATOR_ROOT for verified upstream parity")
    subprocess.run([sys.executable, __file__, path], check=True)


def check_verified_controller(path):
    source = candidate(path, **PARAMS, gain_policy="target_formula")
    wrapper = guarded_candidate(path, **PARAMS, startup="direct", guard_enabled=False)
    for tick in range(180):
        args = dict(
            i_abc_a=phases(complex(0.7 * math.sin(0.05 * tick), 0.36 * math.cos(0.08 * tick))),
            dc_bus_v=BUS + 0.5 * math.sin(0.04 * tick),
            speed_ref_rad_s=3 * math.sin(0.01 * tick),
        )
        assert wrapper.step(**args) == source.step(**args)
        for key, value in source.diagnostics.items():
            assert wrapper.diagnostics[key] == value


def test_already_excessive_current_and_low_bus_reports_unattained_radius():
    policy = StartupPolicy(TestSourcePort(), R, L, TS, 0.88, "direct", True)
    d = policy.step(i_abc_a=phases(3 + 0j), dc_bus_v=1.2, speed_ref_rad_s=0.0)
    assert all(0 <= value <= 1 for value in d)
    assert policy.diagnostics["guard_active"] == 1
    assert policy.diagnostics["guard_infeasible"] == 1
    assert policy.diagnostics["predicted_pending_current_a"] > 2.9
    assert policy.diagnostics["predicted_issued_current_a"] > 0.54


def test_delayed_alignment_rises_along_stationary_alpha_on_independent_rl_plant():
    policy = StartupPolicy(TestSourcePort(), R, L, TS, 0.88, "align", False)
    a, b = math.exp(-R * TS / L), -math.expm1(-R * TS / L) / R
    current, pending = 0j, 0j
    for tick in range(80):
        bus = 10.8 + math.sin(0.09 * tick)
        d = policy.step(i_abc_a=phases(current), dc_bus_v=bus, speed_ref_rad_s=-3)
        current = a * current + b * pending * bus
        pending = vector(d)
        assert abs(current.imag) < 1e-13
        assert policy.diagnostics["startup_blend"] == 0
    assert 0.225 < current.real < 0.25


if __name__ == "__main__":
    check_verified_controller(sys.argv[1])
