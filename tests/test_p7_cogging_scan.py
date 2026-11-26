import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_cogging_review import energy_gradient  # noqa: E402
from p7_cogging_scan import filled_copy  # noqa: E402


def test_virtual_work_has_mechanical_radian_scale_and_correct_sign():
    angle = np.arange(0, 15.01, 0.5)
    energy = 5 + 1.5 * np.cos(24 * np.deg2rad(angle)) / 24
    np.testing.assert_allclose(
        energy_gradient(energy, 0.5), 1500 * np.sin(24 * np.deg2rad(angle[2:-2])), atol=0.11
    )
    np.testing.assert_allclose(energy_gradient(np.ones(21), 0.5), 0, atol=1e-10)


def test_slot_control_fails_closed_with_unexpected_number_of_labels(tmp_path):
    path = tmp_path / "case.fem"
    text = (
        '<BlockName> = "Stator-0 Iron"\n<BlockName> = "Js0+"\n'
        "[NumBlockLabels] = 1\n0 0 2 0.1 1 0 11 34 0\n"
    )
    path.write_text(text)
    with pytest.raises(ValueError, match="24 copper"):
        filled_copy(path)
    assert path.read_text() == text


def test_time_average_interpolates_both_crossings_and_excludes_partial_periods():
    from p7_cogging_windows import windows

    angle = np.array([14, 16, 32, 45, 47])
    records = windows(angle, 0.1 * angle, 2 * angle - 100, -40, 15)
    assert [(r["start_deg"], r["end_deg"]) for r in records] == [(15, 30), (30, 45)]
    np.testing.assert_allclose([r["mean_mnm"] for r in records], [-55, -25])
    np.testing.assert_allclose([r["instant_error_rms_mnm"] for r in records], np.sqrt(300))
