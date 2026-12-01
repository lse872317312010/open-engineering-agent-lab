import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_gate_release_audit import energy_ledger, verify_prefix  # noqa: E402


def test_prefix_keeps_thermal_rows_on_boundary_and_detects_changed_rows(tmp_path):
    a, b = tmp_path / "short", tmp_path / "long"
    a.write_text("time_s,value\n0.0939,3\n0.09400000000001,4\n0.0941,9\n")
    b.write_text("time_s,value\n0.0939,3\n0.09400000000001,4\n0.0941,0\n")
    assert verify_prefix(a, b, "time_s", 0.094)["rows"] == 2
    b.write_text(b.read_text().replace("01,4", "01,3"))
    with pytest.raises(ValueError, match="mismatch"):
        verify_prefix(a, b, "time_s", 0.094)


def test_freewheel_audit_detects_capacitor_kcl_and_diode_direction():
    initial = dict(
        end_s=0.094, bus_v=10.8, cap_v=10.8, torque_nm=0.0, **{f"i_{p}_a": 0.0 for p in "abc"}
    )
    bus = dict(
        tail_us=5.0,
        capacitance_uf=80.0,
        frontend={"esr_ohm": 0.1},
        source_v=10.8,
        source_ohm=1.0,
        chopper={"ohm": 8.0},
    )
    config = {"bridge": {"diode_drop_v": 0.5}}
    r = initial | dict(
        end_s=0.094005,
        dwell_s=0.000005,
        mid_bus_v=10.8,
        bridge_a=0.0,
        source_a=0.0,
        sink_a=0.0,
        chopper_on=0,
        discharge_a=0.0,
        cap_a=1.0,
        **{f"diode_{p}": 0 for p in "abc"},
        **{f"pole_{p}_v": 3.0 for p in "abc"},
    )
    with pytest.raises(ValueError, match="capacitor KCL"):
        energy_ledger(initial, [r], [], bus, config)
    r.update(i_a_a=0.1, i_b_a=-0.1, diode_a=-1, diode_b=1)
    with pytest.raises(ValueError, match="inadmissible diode"):
        energy_ledger(initial, [r], [], bus, config)
