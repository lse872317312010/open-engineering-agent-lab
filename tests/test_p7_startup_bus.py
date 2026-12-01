import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_braking_chopper import BrakingChopper  # noqa: E402
from p7_startup_bus import StartupBus  # noqa: E402


def test_finite_source_and_return_paths_have_separate_power_terms():
    link = StartupBus(10.8, 0.95, 1, True, True, 80, 5)
    dt = 5e-6
    for demand in [0.5] * 40 + [-1.0] * 400:
        v0 = link.v
        row = link.commit(dt, demand)
        assert row["source_a"] >= 0 and row["sink_a"] >= 0
        assert row["source_a"] * row["sink_a"] == 0
        assert (link.v - v0) * 1e-4 == pytest.approx(
            dt * (row["source_a"] - row["sink_a"] - demand), abs=1e-16
        )
        assert row["balance_j"] == pytest.approx(0, abs=1e-13)
    assert row["sink_j"] > 0 and row["source_r_j"] > 0
    assert link.sampled_voltage() == row["bus_v"]


def test_latched_sample_drives_next_tick_and_fixed_reading_is_independent():
    link = StartupBus(10.8, 0.95, 1, True, False, 80, 5)
    assert not link.detect(0, np.array([0.94, 0]))
    assert not link.detect(1, np.array([0.95, 0]))
    assert link.detect(2, np.zeros(2))
    link.commit(5e-6, -0.5)
    assert link.v > 10.8 and link.sampled_voltage() == 10.8


def test_chopper_latches_pending_command_until_due_and_releases_with_hysteresis():
    chopper = BrakingChopper(14, 13, 8, 2)
    for tick, voltage in enumerate([13.99, 14, 13.4, 12.5, 13.1, 13]):
        chopper.sample(tick, voltage)
        chopper.sample(tick, voltage)
    assert [event[:2] for event in chopper.events] == [(1, "detect"), (3, "on"), (5, "off")]
    with pytest.raises(ValueError, match="discontinuous"):
        chopper.sample(7, 14)


@pytest.mark.parametrize("regen", [0.8, -1.5])
def test_active_brake_resistor_closes_charge_and_energy_on_both_source_branches(regen):
    brake = BrakingChopper(14, 13, 8, 0)
    bus = StartupBus(10.8, 0.95, 1, False, True, 80, 5, brake)
    brake.sample(0, 14)
    for _ in range(35):
        start = bus.v
        row = bus.commit(5e-6, regen)
        assert bus.cap * (bus.v - start) == pytest.approx(
            5e-6 * (row["source_a"] - regen - row["discharge_a"]), abs=1e-16
        )
        assert row["balance_j"] == pytest.approx(0, abs=1e-14)
    assert row["discharge_j"] > 0
    assert (row["source_a"] > 0) == (regen > 0)


@pytest.mark.parametrize("on,off,ohm,delay", [(13, 14, 8, 0), (14, 13, 0, 0), (14, 13, 8, -1)])
def test_invalid_chopper_inputs(on, off, ohm, delay):
    with pytest.raises(ValueError):
        BrakingChopper(on, off, ohm, delay)


def test_protection_offset_only_applies_to_hysteresis_measurement():
    chopper = BrakingChopper(14, 13, 8, 0, -0.2)
    bus = StartupBus(10.8, 0.95, 1, False, True, 80, 5, chopper, capacitance_uf=80)
    bus.v = 14.1
    bus.detect(0, np.zeros(2))
    assert not chopper.active and bus.sampled_voltage() == 14.1
    for tick, voltage in [(1, 14.3), (2, 13.1)]:
        bus.v = voltage
        bus.detect(tick, np.zeros(2))
    assert chopper.events == [(1, "detect", 14.3), (1, "on", 14.3), (2, "off", 13.1)]
    bus.v = 14
    row = bus.commit(10e-6, -0.8)
    assert row["bus_v"] == pytest.approx(14.1)
    assert row["capacitor_j"] == pytest.approx(80e-6 * (14.1**2 - 10.8**2) / 2)


@pytest.mark.parametrize("cap", [0, -80, float("nan"), float("inf")])
def test_invalid_capacitance(cap):
    with pytest.raises(ValueError, match="capacitance"):
        StartupBus(10.8, 0.95, 1, False, True, 80, 5, capacitance_uf=cap)


def test_invalid_overvoltage_measurement_offset():
    with pytest.raises(ValueError, match="offset"):
        BrakingChopper(14, 13, 8, 0, float("nan"))


def test_filter_integrates_a_linear_ramp_and_adc_splits_exactly():
    from p7_protection_frontend import ProtectionFrontend

    front = ProtectionFrontend(10, 50e-6, 12.5, 25, 0.1)
    brake = BrakingChopper(14, 13, 8, 4)
    parts = []
    for dt in front.pieces(0, 100e-6, brake):
        parts.append(dt)
        front.advance(dt, 1, 80e-6)
    assert parts == pytest.approx([12.5e-6, 50e-6, 37.5e-6])
    assert [s[0] for s in front.adc] == pytest.approx([12.5e-6, 62.5e-6])
    gain = 1 - np.exp(-4)
    expected = 10 + 0.1 * gain + (100e-6 - 25e-6 * gain) / 80e-6
    assert front.filtered == pytest.approx(expected, abs=1e-12)
    assert front.terminal == pytest.approx(11.35)
    assert front.heat == pytest.approx(1e-5)


def test_series_resistance_closes_terminal_charge_and_source_energy():
    from p7_protection_frontend import ProtectionFrontend

    front = ProtectionFrontend(10.8, 50e-6, 0, 0, 0.1)
    bus = StartupBus(
        10.8,
        0.95,
        1,
        False,
        True,
        80,
        5,
        BrakingChopper(14, 13, 8, 4),
        capacitance_uf=80,
        frontend=front,
    )
    for demand in [1.0, -1.0, 1.0, -2.0]:
        old = front.cap_v
        row = bus.commit(1e-6, demand)
        assert row["bus_start_v"] == pytest.approx(old + 0.1 * row["cap_a"])
        assert row["filtered_v"] == row["bus_v"]
        assert row["balance_j"] == pytest.approx(0, abs=1e-14)
        assert row["mid_bus_v"] == pytest.approx((row["bus_start_v"] + row["bus_v"]) / 2)


def test_common_stop_time_keeps_the_same_endpoint_for_different_gate_cutoffs():
    from p7_protection_frontend import ProtectionFrontend

    for cutoff in (0.00135, 0.00145, 0.032):
        clock = ProtectionFrontend(10.8, 50e-6, 37.5, 75, 0.1)
        bus = StartupBus(
            10.8,
            0.95,
            1,
            False,
            True,
            640,
            5,
            BrakingChopper(14, 13, 8, 2),
            capacitance_uf=80,
            frontend=clock,
            end_s=0.032,
        )
        # Pretend the ADC boundaries preceding the cutoff have already been visited.
        clock.adc = [None] * round(cutoff / clock.period)
        bus.chopper.last_tick = len(clock.adc) - 1
        parts = list(bus.tail_parts(cutoff))
        assert sum(h for _, h in parts) == pytest.approx(0.032 - cutoff, abs=1e-12)
        if parts:
            assert sum(parts[-1]) == pytest.approx(0.032, abs=1e-12)
        else:
            assert cutoff == 0.032


def test_legacy_freewheel_observation_window_stays_two_milliseconds():
    bus = StartupBus(10.8, 0.95, 1, False, True, 80, 5)
    parts = list(bus.tail_parts(0.00135))
    assert len(parts) == 400
    assert sum(parts[-1]) == pytest.approx(0.00335)


def test_commanded_coast_carries_heat_and_preserves_protection_priority(tmp_path, monkeypatch):
    import csv
    from types import SimpleNamespace

    from p7_protection_frontend import ProtectionFrontend

    ts = 50e-6
    currents = np.array([0.1, -0.1, 0.0])
    state = SimpleNamespace(
        field=SimpleNamespace(current_abc_a=currents, torque_nm=0.0),
        theta_rad=0.0,
        speed_rad_s=10.0,
    )
    thermal = SimpleNamespace(interval_s=2 * ts)
    heats = []

    def heat_step(energy):
        heats.append(energy.copy())
        return dict(winding_temp_c=[25.0] * 3, balance_j=0.0)

    thermal.step = heat_step
    thermal.resistance_ohm = lambda: 0.3 + 0.001 * len(heats)
    monkeypatch.setattr(
        "p7_startup_bus.diode_step", lambda *args: (state, (1, -1, 0), [0.0, 12.0, 6.0])
    )
    case = dict(load_schedule=[[0, 0.0]], sample_period_s=ts)
    for reason in ("commanded", "overcurrent"):
        directory = tmp_path / reason
        directory.mkdir()
        bus = StartupBus(
            10.8,
            0.95,
            1,
            False,
            True,
            5,
            5,
            BrakingChopper(14, 13, 8, 2),
            frontend=ProtectionFrontend(10.8, ts, 0, 0, 0),
            end_s=5 * ts,
            commanded_off_tick=1,
        )
        # At a coincident command/protection edge, the prior overcurrent sample takes priority.
        assert not bus.detect(0, [2.0, 0.0] if reason == "overcurrent" else [0.0, 0.0])
        assert bus.detect(1, [0.0, 0.0])
        assert bus.hit == (0 if reason == "overcurrent" else None)
        assert sum(bus.field_parts(0, ts, 1)) == ts
        heats.clear()
        pending = np.array([1.0, 2.0, 3.0]) * 1e-8
        first = pending.copy()
        info = bus.finish(
            directory, case, None, state, 1, True, 0.3, thermal=thermal, energy=pending
        )
        assert info["gate_off_reason"] == reason
        assert info["commanded_off_tick"] == info["off_tick"] == 1
        assert np.allclose(heats[0], first + ts * 0.3 * currents**2, atol=1e-16, rtol=0)
        assert np.allclose(heats[1], 2 * ts * 0.301 * currents**2, atol=1e-16, rtol=0)
        assert np.allclose(
            info["pending_phase_copper_j"], ts * 0.302 * currents**2, atol=1e-16, rtol=0
        )
        with (directory / "freewheel.csv").open() as f:
            tail = list(csv.DictReader(f))
        assert [tail[-1]["diode_" + p] for p in "abc"] == ["1", "-1", "0"]
        assert float(tail[-1]["resistance_ohm"]) == pytest.approx(0.302)


def test_commanded_cutoff_must_precede_end_on_control_grid():
    for tick in (-1, 0, 5, 1.5):
        with pytest.raises(ValueError, match="commanded gate-off"):
            StartupBus(10.8, 0.95, 1, False, True, 5, 5, commanded_off_tick=tick)


def test_report_distinguishes_pending_oc_from_a_new_hit_at_the_command_edge():
    from p7_braking_performance import check_gate_edge

    cfg = dict(threshold_a=0.95, commanded_off_tick=2, off_tick=2)
    check_gate_edge(cfg | dict(gate_off_reason="overcurrent", detect_tick=1), 2, [0.3, 1.0], 1.1)
    check_gate_edge(cfg | dict(gate_off_reason="commanded", detect_tick=2), 2, [0.3, 0.9], 1.1)
    with pytest.raises(ValueError, match="reason"):
        check_gate_edge(
            cfg | dict(gate_off_reason="overcurrent", detect_tick=2), 2, [0.3, 0.9], 1.1
        )
    check_gate_edge(dict(threshold_a=0.95, detect_tick=1, off_tick=None), None, [0.3, 1.0])
    with pytest.raises(ValueError, match="overcurrent"):
        check_gate_edge(dict(threshold_a=0.95, detect_tick=0, off_tick=None), None, [1.1, 1.0])
