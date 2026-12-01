"""Independent DC sign, thermal balance, delayed measurements, and live-field port checks."""

import csv
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_coupled_bridge as bridge

from oeal.transforms import inverse_clarke


def test_unilateral_supply_regen_and_closed_form_charge_balance():
    dt = 12e-6
    for current, expected_active in ((0.75, True), (-0.65, False)):
        v0 = 10.8
        vmid = bridge.dc_midpoint(v0, current, dt)
        source = max(0, (10.8 - vmid) / 1.0)
        assert (source > 0) == expected_active
        v1 = v0 + dt * (source - current) / 80e-6
        assert vmid == pytest.approx((v0 + v1) / 2)
        assert dt * (10.8 * source - source**2 - vmid * current) == pytest.approx(
            40e-6 * (v1**2 - v0**2), abs=1e-17
        )


@pytest.mark.parametrize("freeze", [False, True])
def test_thermal_midpoint_with_heat_and_case_conduction(freeze):
    dt, i2, w0, c0 = 0.002, 1.7, 40.0, 1.0
    r0 = 0.34716 if freeze else None
    w, c, r = bridge.thermal_midpoint(w0, c0, i2, dt, r0)
    assert r == pytest.approx(0.34716 if freeze else 0.3 * (1 + 0.00393 * w))
    q_wc, q_ca = (w - c) / 0.8, c / 2
    assert 60 * (2 * w - 2 * w0) / dt == pytest.approx(i2 * r - q_wc, abs=1e-8)
    assert 200 * (2 * c - 2 * c0) / dt == pytest.approx(q_wc - q_ca, abs=1e-8)
    assert w < w0 and c > c0


def test_current_bus_temperature_are_actually_used_at_motor_port(monkeypatch):
    # Independently integrate a stationary isotropic R-L load during each test gate interval.
    def state(ab):
        return SimpleNamespace(
            current_ab_a=np.asarray(ab),
            field=SimpleNamespace(current_abc_a=np.asarray(inverse_clarke(*ab))),
        )

    calls = []

    def load(table, s, start, dt, u, torque, tangent, *, resistance):
        calls.append((u.copy(), resistance))
        k = dt / (2 * 0.00135)
        ab = ((1 - k * resistance) * s.current_ab_a + 2 * k * u) / (1 + k * resistance)
        return state(ab), 0.0, 0.0

    monkeypatch.setattr(bridge, "field_step", load)

    def simulate(frozen, fixed_sensor):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(bridge.EDGE_COLUMNS)
        dev = bridge.CoupledBridge(
            None, writer, 65.0, freeze_resistance=frozen, fixed_bus_reading=fixed_sensor
        )
        s = state([0.0, 0.0])
        dt = 7e-6
        accepted = []
        for n in range(25):
            read_v = dev.sampled_voltage()
            assert read_v == (10.8 if fixed_sensor else dev.bus)
            s, _, _, _ = dev.advance(None, s, n, n * dt, dt, (1, 0, 0), 0, None)
            accepted.append(calls[-1])
        rows = list(csv.DictReader(io.StringIO(stream.getvalue())))
        for row, (actual_voltage, actual_r) in zip(rows, accepted, strict=True):
            assert actual_voltage[0] == pytest.approx(2 / 3 * float(row["bus_mid_v"]), abs=1e-10)
            assert actual_voltage[1] == 0
            expected_r = (
                0.34716 if frozen else 0.3 * (1 + 0.00393 * (float(row["winding_mid_c"]) - 25))
            )
            assert actual_r == pytest.approx(expected_r, abs=1e-12)
            assert float(row["copper_w"]) > 0
        result = dev.summary()
        assert result["bus_v"] < 10.8 and result["winding_c"] < 65.0
        assert result["max_dc_balance_j"] < 1e-15 and result["max_thermal_balance_j"] < 1e-10
        return s.current_ab_a, result

    dynamic, coupled = simulate(False, False)
    frozen, fixed_r = simulate(True, False)
    same_plant, fixed_sensor = simulate(False, True)
    assert fixed_r["resistance_ohm"] == pytest.approx(0.34716)
    assert coupled["resistance_ohm"] < fixed_r["resistance_ohm"]
    assert dynamic[0] > frozen[0]
    np.testing.assert_array_equal(dynamic, same_plant)
    assert fixed_sensor["controller_bus_v"] == 10.8
