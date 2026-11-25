"""Exercise the field table frame, zero sequence, interpolation and coordinate guard."""

import json
import math
import sys
from itertools import product
from pathlib import Path

import pytest

from oeal.transforms import inverse_clarke, inverse_park

pytest.importorskip("skfem")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p7_local_field_table as ft  # noqa: E402


def test_table_transforms_flux_and_rejects_uncharacterized_states(tmp_path):
    zero = 0.31

    def frame(angle):
        return zero + ft.POLE_PAIRS * math.radians(angle)

    def flux(angle, d, q):
        return inverse_clarke(*inverse_park(0.07 + 0.002 * d, 0.001 * q, frame(angle)), 0.003)

    points = []
    for angle, d, q in product(ft.ANGLES_DEG, ft.ID_A, ft.IQ_A):
        points.append(dict(angle_deg=angle, id_a=d, iq_a=q,
                           current_abc_a=inverse_clarke(*inverse_park(d, q, frame(angle))),
                           flux_abc_wb=flux(angle, d, q), torque_nm=angle + d * q,
                           gap_r_t=0.2, gap_t_t=-0.1))
    path = tmp_path / "table.json"
    data = dict(schema="oeal.local-field.v1", grid=ft.GRID, model_sha256=ft.MODELS[ft.GRID],
                electrical_zero_rad=zero, xfemm_sha256="fixture", points=points)
    path.write_text(json.dumps(data))
    tab = ft.LocalFieldTable(path, zero)
    for angle, d, q in [(0.37, -0.2, -0.78), (1., 0.6, 0.8)]:
        sample = tab.sample(inverse_park(d, q, frame(angle)), math.radians(angle))
        assert sample.flux_abc_wb == pytest.approx(flux(angle, d, q), abs=1e-14)
        assert sample.torque_nm == pytest.approx(angle + d * q)
    for angle, d, q in [(1.001, 0., 0.), (0.5, -0.61, 0.), (0.5, 0., 0.81)]:
        with pytest.raises(ValueError, match="outside"):
            tab.sample(inverse_park(d, q, frame(angle)), math.radians(angle))
    with pytest.raises(ValueError, match="zero"):
        ft.LocalFieldTable(path, -zero)
    data["points"][0]["current_abc_a"] = [0., 0., 0.]
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="excitation"):
        ft.LocalFieldTable(path, zero)


def test_local_request_applies_offset_to_sensor_only_and_holds_tail(monkeypatch):
    import p7_local_drive as drive

    def base(kit, request):
        assert set(request) == {"schema", "profile", "load_mnm", "bandwidth_rad_s", "target_mnm"}
        return {"control_ticks": 16, "thermal_ticks": 2,
                "sensor_mechanical_bias_samples_deg": [-0.027] + [-0.015] * 15}

    monkeypatch.setattr(drive, "protocol", base)
    req = dict(schema=drive.REQUEST, ticks=20, angle_deg=0.28, speed_rad_s=0.4, load_mnm=42,
               target_mnm=-120, bandwidth_rad_s=4500, profile="early")
    original = drive.configure(None, req)
    adjusted = drive.configure(None, req | {"encoder_offset_deg": 0.015})
    assert original["sensor_mechanical_bias_samples_deg"][-1] == -0.015
    assert adjusted["sensor_mechanical_bias_samples_deg"] == pytest.approx([-0.012] + [0.] * 19)
    assert adjusted["initial_theta_mechanical_rad"] == original["initial_theta_mechanical_rad"]
    with pytest.raises(ValueError):
        drive.configure(None, req | {"encoder_offset_deg": float("nan")})
