"""Offline ideal rotating-vector witness: sensing and application angle epochs."""
import json
import math
from fractions import Fraction

from oeal.transforms import inverse_park, park

FCLK = 50_000_000
OSR = 64
IQ = 10.0
VQ = 4.0
READY_MARGIN_TICKS = 50  # illustrative 1 us, not measured compute time
PERIODS = {"20k": Fraction(2500), "100k_double": Fraction(250),
           "120k_double": Fraction(625, 3)}


def kernel():
    weights = [1]
    for _ in range(3):
        result = [0] * (len(weights) + OSR - 1)
        for i, count in enumerate(weights):
            for j in range(OSR):
                result[i + j] += count
        weights = result
    return weights


def fir_check(omega, ready, weights):
    den = sum(weights)
    a = b = 0.0
    for index, weight in enumerate(weights):
        angle = omega * float(ready - index) / FCLK
        u, v = inverse_park(0.0, IQ, angle)
        a += weight * u / den
        b += weight * v / den
    return a, b


def case(period, rpm, weights):
    omega = rpm * 10 * 2 * math.pi / 60
    center_offset = Fraction(3 * (OSR - 1), 2)
    z = omega / (2 * FCLK)
    gain = (math.sin(OSR * z) / (OSR * math.sin(z))) ** 3 if z else 1.0
    age_min = math.inf
    age_max = max_d = matched_d = roundtrip = v_wrong = v_correct = 0.0
    filter_error = ready_d = sar_matched_d = sar_wrong_d = 0.0
    samples = 0
    for phase in range(OSR):
        for index in range(1, 193):
            edge = period * index
            ready = phase + OSR * ((edge - READY_MARGIN_TICKS - phase) // OSR)
            assert edge - ready >= READY_MARGIN_TICKS
            center = ready - center_offset
            t_center = float(center) / FCLK
            theta_current = omega * t_center
            theta_apply = omega * float(edge) / FCLK
            a, b = inverse_park(0.0, IQ * gain, theta_current)
            if index == 1 and phase in (0, 17, 63):
                native = fir_check(omega, ready, weights)
                filter_error = max(filter_error, math.hypot(native[0] - a, native[1] - b))
            d, q = park(a, b, theta_current)
            assert abs(q - IQ * gain) < 1e-10
            matched_d = max(matched_d, abs(d))
            # Same filter output, using the angle at output-ready instead of the kernel center.
            d_ready, _ = park(a, b, omega * float(ready) / FCLK)
            ready_d = max(ready_d, abs(d_ready))
            # Ideal SAR comparator at a fixed illustrative 3.6-us sensing-to-load interval.
            theta_sar = omega * float(edge - 180) / FCLK
            sar = inverse_park(0.0, IQ, theta_sar)
            ds, _ = park(*sar, theta_sar)
            ds_wrong, _ = park(*sar, theta_apply)
            sar_matched_d = max(sar_matched_d, abs(ds))
            sar_wrong_d = max(sar_wrong_d, abs(ds_wrong))
            stale_d, stale_q = park(a, b, theta_apply)
            max_d = max(max_d, abs(stale_d))
            old_a, old_b = inverse_park(stale_d, stale_q, theta_apply)
            roundtrip = max(roundtrip, math.hypot(old_a - a, old_b - b))
            old_u = inverse_park(0.0, VQ, theta_current)
            actual_d, _ = park(*old_u, theta_apply)
            v_wrong = max(v_wrong, abs(actual_d))
            new_u = inverse_park(0.0, VQ, theta_apply)
            actual_d, _ = park(*new_u, theta_apply)
            v_correct = max(v_correct, abs(actual_d))
            age = float(edge - center) / FCLK * 1e6
            age_min = min(age_min, age)
            age_max = max(age_max, age)
            samples += 1
    assert filter_error < 1e-10
    assert matched_d < 1e-10 and roundtrip < 1e-10 and v_correct < 1e-10
    assert sar_matched_d < 1e-10
    if abs(rpm) == 7000:
        assert max_d > 0.15 and v_wrong > 0.05 and ready_d > 0.1 and sar_wrong_d > 0.2
    else:
        assert max(max_d, v_wrong, ready_d, sar_wrong_d) < 1e-10
    return {"rpm": rpm, "n": samples, "age_min_us": age_min, "age_max_us": age_max,
            "matched_d_A": matched_d, "wrong_park_peak_d_A": max_d,
            "ready_angle_peak_d_A": ready_d, "sar_matched_d_A": sar_matched_d,
            "sar_wrong_peak_d_A": sar_wrong_d,
            "wrong_roundtrip_error_A": roundtrip, "wrong_inverse_park_peak_d_V": v_wrong,
            "matched_inverse_park_d_V": v_correct, "fir_gain": gain,
            "fir_vs_analytic_error_A": filter_error}


def main():
    weights = kernel()
    assert sum(weights) == OSR ** 3
    assert Fraction(sum(i * w for i, w in enumerate(weights)), sum(weights)) == Fraction(189, 2)
    results = {name: [case(p, rpm, weights) for rpm in (7000, -7000, 0)]
               for name, p in PERIODS.items()}
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
