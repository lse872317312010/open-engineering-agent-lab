"""All-current torque ratio bounds via exact integer polynomial coefficients."""

import csv
from fractions import Fraction as Q
from math import lcm


def _product(*polynomials):
    coefficients = [1]
    for p in polynomials:
        result = [0] * (len(coefficients) + len(p) - 1)
        for i, x in enumerate(coefficients):
            for j, y in enumerate(p):
                result[i + j] += x * y
        coefficients = result
    return coefficients


def _ratio(k, n):
    # r/(1−2r²), where r = −id/Is. Only r < 1/√2 is possible for scheme 1.
    x, d = 2 * k * n, n * n + k * k
    return Q(x * d, d * d - 2 * x * x) if 2 * x * x < d * d else None


def _angular(n):
    # Homogeneous coordinates for t in [i/n, (i+1)/n].
    for i in range(n):
        h, k = (n, n), (i, i + 1)
        hh, kk = _product(h, h), _product(k, k)
        x = [2 * v for v in _product(h, k)]
        y = [a - b for a, b in zip(hh, kk, strict=True)]
        d = [a + b for a, b in zip(hh, kk, strict=True)]
        terms = (
            _product(y, d, d, d),
            _product(y, y, d, d),
            _product(x, y, d, d),
            _product(x, y, y, d),
            _product(x, y, y, y),
            _product(d, d, d, d),
        )
        yield _ratio(i, n), _ratio(i + 1, n), list(zip(*terms, strict=True))


def _bounds(fit, baseline_ld, fixed_pairs, angular, bins):
    baseline = Q(str(baseline_ld))
    a, b, c, d, e, ld = (Q(str(v)) for v in (fit.a, fit.b, fit.c, fit.d, fit.e, fit.ld))
    peak = fit.limit
    if not (
        type(peak) is int
        and peak > 0
        and a < 0
        and d < 0
        and e + d * peak > 0
        and b * e < d * (c - baseline)
    ):
        raise ValueError("decreasing freeze ratio not established")
    # Include every paired freeze on the fitted curve plus measured/nominal pairs.
    ratios = []
    for lq, flux in fixed_pairs:
        if Q(str(flux)) <= 0 or Q(str(lq)) <= baseline:
            raise ValueError("invalid fixed parameters")
        ratios.append((Q(str(lq)) - baseline) / Q(str(flux)))
    ratios.extend([(c - baseline) / e, (a * peak**2 + b * peak + c - baseline) / (e + d * peak)])
    if min(ratios) <= 0:
        raise ValueError("scheme 1 requires positive saliency and flux")
    scale = lcm(*(v.denominator for v in (a, b, c, d, e, ld)))
    a, b, c, d, e, ld = (int(v * scale) for v in (a, b, c, d, e, ld))
    den = 4 * bins
    for i in range(bins):
        p = ((3 * bins + i) * peak, (3 * bins + i + 1) * peak)
        h = (den, den)
        allowed_lo, allowed_hi = min(ratios) * p[0] / den, max(ratios) * p[1] / den
        levels = zip(
            _product(h, h, h), _product(p, h, h), _product(p, p, h), _product(p, p, p), strict=True
        )
        for power, (h3, ph2, p2h, p3) in enumerate(levels):
            # The positive common factor scale*h3 cancels. Compare fractions
            # by cross multiplication. No floating-point angular optimization.
            low = high = None
            for cell, (left, right, terms) in enumerate(angular):
                allowed = (
                    left is not None
                    and left <= allowed_hi
                    and (right is None or right >= allowed_lo)
                )
                for z, (y, yy, xy, xyy, xyyy, divisor) in enumerate(terms):
                    num = (
                        e * h3 * y + ph2 * (d * yy + (c - ld) * xy) + b * p2h * xyy + a * p3 * xyyy
                    )
                    if divisor <= 0:
                        raise ValueError("nonpositive denominator coefficient")
                    if high is None or num * high[1] > high[0] * divisor:
                        high = num, divisor, cell, z
                    if allowed and (low is None or num * low[1] < low[0] * divisor):
                        low = num, divisor, cell, z
            if low is None or low[0] <= 0 or high is None:
                raise ValueError("no positive lower bound on scheme 1")
            bound = Q(high[0] * low[1], high[1] * low[0])
            yield (i, power, *low[2:], *high[2:], bound)


def certify(inputs, fits, identification, output):
    if min(inputs["angle_bins"], inputs["current_bins"]) <= 0:
        raise ValueError("positive partition sizes required")
    angular = list(_angular(inputs["angle_bins"]))
    result = {}
    with (output / "bounds.csv").open("x", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            (
                "motor",
                "ld_h",
                "baseline_ld_h",
                "current_bin",
                "s_power",
                "min_cell",
                "min_z_power",
                "max_cell",
                "max_z_power",
                "ratio_num",
                "ratio_den",
            )
        )
        for (motor, name), fit in fits.items():
            rating = inputs["table1"][motor - 1]
            pairs = [(rating["nominal_lq_h"], rating["nominal_flux_wb"])]
            if motor == 1:
                pairs.append((identification["figure6_lq_h"], identification["figure3_flux_wb"]))
            for calibration in ("identified", "nominal"):
                ld1 = fits[motor, calibration].ld
                maximum = Q(0)
                for *indices, ratio in _bounds(fit, ld1, pairs, angular, inputs["current_bins"]):
                    writer.writerow(
                        (motor, fit.ld, ld1, *indices, ratio.numerator, ratio.denominator)
                    )
                    maximum = max(maximum, ratio)
                # Round upwards to one millionth of a percentage point.
                suffix = "" if calibration == name else "_mixed"
                result[f"m{motor}_{name}{suffix}"] = -((1 - maximum) * 10**8 // 1) / 10**6
    return result
