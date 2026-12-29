"""Fig. 14. Invert Eqs. (19)–(20) over independently digitized dash centers."""

import csv
import math

from scipy.optimize import brentq


def scale(pixel, first, last, limits):
    return limits[0] + (pixel - first) * (limits[1] - limits[0]) / (last - first)


def _window(fit, sets, du, dq, support):
    # u = -id > 0. Scheme 1 identifies one ratio, scheme 2 one flux.
    def ratio(u, q):
        return u / (q * q - u * u)

    def flux(u, q):
        a, _, c = fit.abc(q)
        return a * u + c / u

    def residual(u, q):
        a, b, c = fit.abc(q)
        return a * u * u - b * u + c

    upper = max(q for s in sets for _, q in s) + dq
    if not (
        fit.abc(upper)[0] < 0
        and 4 * fit.a * upper**2 + 3 * fit.b * upper + 2 * (fit.c - fit.ld) > 0
        and fit.b * fit.e - fit.d * (fit.c - fit.ld) < 0
        and all(0 < u - du < u + du < q - dq for s in sets for u, q in s)
    ):
        raise ValueError("outside Fig. 14 monotonicity domain")
    black, blue, red = sets
    rlo = max(ratio(u - du, q + dq) for u, q in black)
    rhi = min(ratio(u + du, q - dq) for u, q in black)
    flo = max(flux(u + du, q - dq) for u, q in blue)
    fhi = min(flux(u - du, q + dq) for u, q in blue)
    hits = sum(residual(u + du, q - dq) <= 0 <= residual(u - du, q + dq) for u, q in red)

    def freeze_ratio(q):
        return (fit.lq(q) - fit.ld) / fit.flux(q)

    def invert(r):
        if r >= freeze_ratio(0):
            return 0
        if r <= freeze_ratio(fit.limit):
            return fit.limit
        return brentq(lambda q: freeze_ratio(q) - r, 0, fit.limit)

    low = max(support[0], invert(rhi), (fhi - fit.e) / fit.d)
    high = min(support[1], invert(rlo), (flo - fit.e) / fit.d)
    shared = low <= high and rlo <= freeze_ratio(0) and rhi >= freeze_ratio(fit.limit)
    return {
        "ratio_lo_per_a": rlo,
        "ratio_hi_per_a": rhi,
        "flux_lo_wb": flo,
        "flux_hi_wb": fhi,
        "red_hits": hits,
        "shared_q0_in_support": int(shared),
        "q0_lo_a": low,
        "q0_hi_a": high,
    }


def diagnose(inputs, fits, motor, output):
    frame = inputs["figures"]["14"]
    left, right, bottom, top = frame["frame_px"]
    pu = (frame["id_a"][1] - frame["id_a"][0]) / (right - left)
    pq = (frame["iq_a"][1] - frame["iq_a"][0]) / (bottom - top)
    sets = []
    support = motor["approx_common_iq_support_a"]
    for points in inputs["pixels"]["14"]:
        if len(points) != len({tuple(p) for p in points}):
            raise ValueError("duplicate trajectory point")
        sets.append(
            [
                (-scale(x, left, right, frame["id_a"]), scale(y, bottom, top, frame["iq_a"]))
                for x, y in points
            ]
        )
    green = sets.pop()
    arc_error = max(abs(math.hypot(u, q) - motor["rated_a"]) for u, q in green)
    sets = [[(u, q) for u, q in group if support[0] <= q <= support[1]] for group in sets]
    summary = {
        "green_max_radius_error_a": arc_error,
        "dash_counts_in_support": [len(s) for s in sets],
    }
    with (output / "fig14.csv").open("x", encoding="utf8", newline="") as stream:
        writer = None
        for (motor_id, name), fit in fits.items():
            if motor_id != 2:
                continue
            for pixels in inputs["aperture_px"]:
                window = _window(fit, sets, pixels * pu, pixels * pq, support)
                row = {"ld_h": fit.ld, "aperture_px": pixels, **window}
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
                if pixels == max(inputs["aperture_px"]):
                    summary[name] = window
    return summary
