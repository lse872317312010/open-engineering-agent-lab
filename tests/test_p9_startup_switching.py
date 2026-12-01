"""Independent carrier-clock, volt-second, copper-heat, and protection checks."""

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from itertools import groupby, pairwise
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_startup_switching as switched
from p9_target_controller import _read_upstream

TS, BUS, N, R = 50e-6, 10.8, 4096, 0.34716


def center_pulses(duty):
    # Integer coordinates in a 2*N tick carrier. A leg is high between its edges.
    widths = [round(float(d) * N) for d in duty]
    edges = sorted(
        {0, 2 * N, *(N - w for w in widths if 0 < w < N), *(N + w for w in widths if 0 < w < N)}
    )
    result = []
    for start, end in pairwise(edges):
        gates = tuple(int(2 * (N - w) < start + end < 2 * (N + w)) for w in widths)
        result.append((gates, (end - start) / (2 * N) * TS))
    return result


def test_known_carrier_edge_times_and_conservation():
    # Exact pulse widths 1/4, 1/2, 3/4 yield mirrored edges at odd eighths.
    def half(dt, duty):
        gates = np.array([(0, 0, 0), (0, 0, 1), (0, 1, 1), (1, 1, 1)])
        if half.calls:
            gates = gates[::-1]
        half.calls += 1
        return np.full(4, dt / 4), gates

    half.calls = 0
    duty = (1 / 4, 1 / 2, 3 / 4)
    spans, mean = switched.dwells(half, duty)
    assert spans == center_pulses(duty)
    assert np.array_equal(mean, duty)
    with pytest.raises(ValueError, match="quantized per-phase duty"):
        switched.dwells(lambda dt, _: ([dt], [(1, 1, 1)]), duty)


def test_real_pinned_carrier_matches_pulse_geometry():
    path = os.environ.get("OEAL_MOTULATOR_ROOT")
    if not path:
        pytest.skip("set OEAL_MOTULATOR_ROOT for live carrier comparison")
    subprocess.run([sys.executable, __file__, path], check=True)


def check_pinned_carrier(path):
    _read_upstream(path)
    from motulator.common.model import CarrierComparison

    carrier = CarrierComparison(N=N, return_complex=False)
    for d in ((0.00013, 0.500123, 0.99984), (0.5, 0.5, 0.5), (0, 1, 0), (0, 0, 0), (1, 1, 1)):
        spans, mean = switched.dwells(carrier, d)
        expected = center_pulses(d)
        assert [s[0] for s in spans] == [s[0] for s in expected]
        np.testing.assert_allclose(
            [s[1] for s in spans], [s[1] for s in expected], atol=1e-19, rtol=0
        )
        np.testing.assert_allclose(mean, np.rint(N * np.asarray(d)) / N, atol=2e-14, rtol=0)


@pytest.mark.parametrize("case", ["nominal", "blind_positive"])
@pytest.mark.parametrize("arm", ["target_gain", "alignment_guard"])
def test_released_edge_evidence(case, arm):
    location = os.environ.get("OEAL_P9_SWITCHED_RESULTS")
    if not location:
        pytest.skip("set OEAL_P9_SWITCHED_RESULTS to audit the complete generated traces")
    root = Path(location)
    report = json.loads((root / "switching.json").read_bytes())
    assert report["sampled_trip_a"] == 0.95
    (run,) = (r for r in report["runs"] if r["case"] == case and r["arm"] == arm)

    def read(name, sha_field):
        path = root / run[name]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == run[sha_field]
        with path.open(newline="") as stream:
            return list(csv.DictReader(stream, delimiter="\t"))

    rows = read("waveform", "waveform_sha256")
    edges = read("edges_path", "edges_sha256")

    def phase_values(row, prefix, suffix):
        return np.array([float(row[prefix + phase + suffix]) for phase in "abc"])

    i_old = phase_values(rows[0], "i_", "_a")
    peak, energy, last_end, first_over = 0, 0, 0, None
    peak_time, duty_error = None, 0
    edge_groups = groupby(edges, key=lambda r: int(r["tick"]))
    for k, ((tick, group), state) in enumerate(zip(edge_groups, rows[1:], strict=True)):
        assert k == tick == int(state["tick"]) - 1
        prev_d = phase_values(rows[k], "requested_duty_", "")
        np.testing.assert_array_equal(prev_d, phase_values(state, "applied_duty_", ""))
        duty_error = max(duty_error, max(abs(np.rint(N * prev_d) / N - prev_d)))
        dv = 0j
        for edge, (gates, duration) in zip(group, center_pulses(prev_d), strict=True):
            start, end = float(edge["start_s"]), float(edge["end_s"])
            assert abs(start - last_end) < 1e-15 and abs(end - start - duration) < 2e-15
            assert edge["gate_abc"] == "".join(map(str, gates))
            a, b, c = gates
            v = BUS * complex((2 * a - b - c) / 3, (b - c) / math.sqrt(3))
            assert abs(v - complex(float(edge["v_alpha_v"]), float(edge["v_beta_v"]))) < 1e-13
            dv += v * (end - start)
            i = phase_values(edge, "i", "_a")
            assert abs(sum(i)) < 1e-12
            energy += R * (end - start) * (float(i @ i) + float(i_old @ i_old)) / 2
            if peak_time is None or max(abs(i)) > peak:
                peak, peak_time = max(abs(i)), end
            if first_over is None and max(abs(i)) >= 0.95:
                first_over = end
            i_old, last_end = i, end
        assert abs(last_end - (k + 1) * TS) < 3e-15
        assert abs(dv / TS - complex(float(state["v_alpha_v"]), float(state["v_beta_v"]))) < 3e-11
        np.testing.assert_array_equal(i_old, phase_values(state, "i_", "_a"))
    sampled = np.max([[abs(float(r["i_" + p + "_a"])) for p in "abc"] for r in rows], axis=1)
    assert len(edges) == run["dwell_count"]
    assert run["bridge_observed_s"] == last_end
    assert run["max_duty_quantization"] == pytest.approx(duty_error, abs=3e-16)
    assert duty_error <= 0.5 / N
    assert run["copper_energy_j"] == pytest.approx(energy, rel=1e-11, abs=1e-20)
    assert run["sampled_peak_a"] == pytest.approx(max(sampled))
    assert run["edge_peak_a"] == pytest.approx(peak)
    assert run["edge_peak_time_s"] == peak_time
    assert run["first_edge_ge_trip_s"] == first_over
    assert max(sampled[:-1]) < 0.95
    if run["status"] == "sampled_overcurrent":
        assert first_over <= last_end and sampled[-1] >= 0.95
        assert run["event"]["detected_ms"] == pytest.approx(last_end * 1000)
    else:
        assert run["status"] == "completed" and sampled[-1] < 0.95
        assert last_end == pytest.approx(0.030)


if __name__ == "__main__":
    check_pinned_carrier(sys.argv[1])
