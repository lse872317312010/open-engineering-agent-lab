"""Pin checking, source parity, mechanical/electrical scaling and causal voltage feedback."""

import math
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_target_controller import candidate

PARAMETERS = dict(
    ts_s=50e-6,
    resistance_ohm=0.34716,
    ld_h=0.00135,
    lq_h=0.00135,
    pm_wb=0.06548,
    pole_pairs=4,
    current_limit_a=0.88,
)


def test_refuses_wrong_source_tree(tmp_path):
    example = tmp_path / "examples/drive/obs_vhz/plot_obs_vhz_ctrl_pmsm_2kw.py"
    example.parent.mkdir(parents=True)
    example.write_text("raise AssertionError('unverified code executed')\n")
    with pytest.raises(ValueError, match="source digest"):
        candidate(tmp_path, **PARAMETERS)


@pytest.mark.parametrize("policy", ["paper", "target_formula"])
def test_pinned_source_tick_with_only_electrical_measurements(policy):
    path = os.environ.get("OEAL_MOTULATOR_ROOT")
    if not path:
        pytest.skip("set OEAL_MOTULATOR_ROOT to run comparison with verified source")
    # Other benchmarks exercise newer, incompatible motulator versions in this pytest process.
    subprocess.run([sys.executable, __file__, path, policy], check=True)


def check_electrical_port(path, policy):
    adapted = candidate(path, **PARAMETERS, gain_policy=policy)
    native = candidate(path, **PARAMETERS, gain_policy=policy).control

    # This harness has no mechanics, field LUT or truth state accessible to the source controller.
    model = SimpleNamespace(machine=SimpleNamespace(), converter=SimpleNamespace())
    model.machine.meas_currents = lambda: currents
    model.converter.meas_dc_voltage = lambda: bus
    native.ref.w_m = lambda t: 4 * mechanical_reference
    alpha = complex(-0.5, math.sqrt(3) / 2)
    limited_voltages = [0j, 0j]
    expected_gain = (
        3.0
        if policy == "paper"
        else 2 * math.pi * 50 / (1.5 * 4 * PARAMETERS["pm_wb"] ** 2 / PARAMETERS["lq_h"])
    )
    assert adapted.config["k_omega_per_nm_s"] == pytest.approx(expected_gain)
    assert adapted.config["initial_assumed_electrical_angle_rad"] == 0

    for k in range(64):
        a = 0.25 * math.sin(0.09 * k)
        b = 0.19 * math.sin(0.11 * k)
        currents = (a, b, -a - b)
        bus = 10.8 + math.sin(0.03 * k)
        mechanical_reference = 1.8 * math.cos(0.12 * k)
        fbk = native.get_feedback_signals(model)
        ref = native.output(fbk)
        native.update(fbk, ref)
        duty = adapted.step(i_abc_a=currents, dc_bus_v=bus, speed_ref_rad_s=mechanical_reference)
        assert duty == pytest.approx(ref.d_abc, abs=2e-15)
        obs = adapted.diagnostics
        reconstructed = complex(obs["observer_u_alpha_v"], obs["observer_u_beta_v"])
        assert reconstructed == pytest.approx(sum(limited_voltages[-2:]) / 2, abs=3e-15)
        limited_voltages.append(
            2 * bus / 3 * (duty[0] + alpha * duty[1] + alpha.conjugate() * duty[2])
        )
        if k == 0:
            assert obs["w_s_elec_rad_s"] == pytest.approx(4 * mechanical_reference)
    with pytest.raises(TypeError):
        adapted.step(i_abc_a=currents, dc_bus_v=bus, speed_ref_rad_s=0, theta_m=0)


if __name__ == "__main__":
    check_electrical_port(sys.argv[1], sys.argv[2])
