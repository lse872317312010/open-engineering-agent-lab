"""Wang Eq13/14 and Eq22 DCV-PI source-only no-fit sensitivity comparison."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from benchmarks import wang_fig10_signed_sensitivity as prior

ROOT = Path(__file__).resolve().parents[1]
DOI = prior.DOI
PDF_SHA = prior.PDF_SHA
PINS = {
    "docs/wang-fig10-dcv-pi.md": "ff7d988739fe8e05bb7f1ef3e7579c36b7ad5437fb6bf2c51f4e3cf224c2efbf",
    "benchmarks/wang_fig10_signed_sensitivity.py": (
        "837f8e03b096bd13609de62840f66327871da1dd079f4102032bcff0885abcc5"
    ),
    "benchmarks/wang_rst_binding.py": (
        "84d2804ff4cc1c7cebc2f4bae1685ec1139af1cb327a3cfacd5776c849a95d01"
    ),
}
RS, LS, TS, FE, TARGET = .171, .003521, .0001, 200., 500.
P1 = .5464
DCV = {
    "voltage_main": (9420,),
    "voltage_inset": (9435, 9436),
    "noise_main": (9473,),
}
LEGEND = (9447, 9481)
MODES = ("half_power", "rounded_minus3dB")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gain(mode):
    if mode not in MODES:
        raise ValueError("unreviewed bandwidth definition")
    q = cmath.exp(-1j * math.tau * TARGET * TS)
    h2 = .5 if mode == MODES[0] else 10 ** (-3 / 10)
    # |g*q²/(1-q+g*q²)|²=h2, positive root without plotted-data fitting.
    c = ((1 - q) * q.conjugate() ** 2).real
    d = abs(1 - q) ** 2
    a = 1 / h2 - 1
    g = (c + math.sqrt(c * c + a * d)) / a
    k = g / (-math.expm1(-RS * TS / LS) / RS)
    poles = ((1 + cmath.sqrt(1 - 4 * g)) / 2, (1 - cmath.sqrt(1 - 4 * g)) / 2)
    if not 0 < g < 1 or max(map(abs, poles)) >= 1:
        raise ValueError("derived DCV conditional loop unstable")
    h = g * q * q / (1 - q + g * q * q)
    if abs(abs(h) ** 2 - h2) > 1e-13:
        raise ValueError("derived bandwidth differs")
    # Check strictly first descending crossing over [0,target] from
    # |1-q+gq²|²=g²+2+2g*cos(2θ)-2(1+g)*cosθ.
    # Its θ derivative = 2*sinθ*((1+g)-4g*cosθ)>0 for g<1/3.
    if g >= 1 / 3:
        raise ValueError("first-crossing proof out of declared domain")
    return dict(mode=mode, positive_loop_gain=g, controller_K_V_per_A=k,
                magnitude_at_500Hz=abs(h), max_reduced_pole_radius=max(map(abs, poles)),
                negative_root=(c-math.sqrt(c*c+a*d))/a)


def transfer(f, port, k):
    if not math.isfinite(f) or not -.5 <= f <= .5 or port not in ("voltage", "noise"):
        raise ValueError("unreviewed signed frequency or port")
    q = cmath.exp(-1j * math.tau * f)
    theta = math.tau * FE * TS
    plant_a = cmath.exp(-RS * TS / LS - 1j * theta)
    b0 = -math.expm1(-RS * TS / LS) / RS
    b = b0 * cmath.exp(-2j * theta)
    S = 1 - q
    R = k * cmath.exp(2j * theta) * (1 - plant_a * q)
    denominator = (1 - plant_a * q) * S + b * q*q * R
    full = b * q * q * (S if port == "voltage" else -R) / denominator
    g = b0*k
    D = 1 - q + g*q*q
    # Separate factorization and independent ordinary feedback quotient.
    reduced = (b*q*q*S/((1-plant_a*q)*D)
               if port == "voltage" else -g*q*q/D)
    if q == 1:
        feedback = 0j if port == "voltage" else -1+0j
    else:
        plant = b*q*q/(1-plant_a*q)
        controller = R/S
        feedback = plant/(1+plant*controller) if port == "voltage" else (
            -plant*controller/(1+plant*controller)
        )
    err = max(abs(full-reduced), abs(full-feedback))
    if err > 1e-11:
        raise ValueError("DCV full characteristic versus feedback differs")
    # Wrongly remove the canceled plant pole from voltage channel only;
    # noise channel cancels legitimately so do NOT report this negative there.
    wrong = abs(full-b*q*q*S/D) if port == "voltage" else None
    return full, err, wrong


def display(drawings, panel, f, guard):
    (x0, x1, y0, y1, f0, f1, top), _ = prior.PANELS[panel]
    x = x0 + (f-f0)/(f1-f0)*(x1-x0)
    values = []
    for i in DCV[panel]:
        d = drawings[i]
        if (d["type"] != "f" or d["color"] is not None
                or tuple(round(c, 3) for c in d["fill"]) != (0., .447, .741)):
            raise ValueError("DCV filled teal dash-dot path identity differs")
        for item in d["items"]:
            if item[0] == "re":
                r = item[1]
                if r.x0 <= x+guard and r.x1 >= x-guard:
                    values.extend((r.y0, r.y1))
            elif item[0] in ("l", "c"):
                values.extend(prior.ys([(p.x, p.y) for p in item[1:]], x-guard, x+guard))
            else:
                raise ValueError("unexpected source DCV path primitive")
    if not values:
        return None
    scale = top/(y0-y1)
    lo = max(0., (y0-max(values)-guard)*scale)
    hi = min(top, (y0-min(values)+guard)*scale)
    if lo > hi:
        raise ValueError("DCV display support outside axis")
    return [lo, hi]


def status(interval, value, top):
    if interval is None:
        return "no_vector_support_above_axis" if value > top else "no_vector_support"
    if interval[1] == top < value:
        return "axis_ceiling_not_numeric"
    return "within" if interval[0] <= value <= interval[1] else "outside"


def run(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != 1354191:
        raise ValueError("exact unlinked source required")
    with p.open("rb") as f:
        raw = f.read(1354192)
    if len(raw) != 1354191 or sha(raw) != PDF_SHA:
        raise ValueError("exact Wang source differs")
    for name, digest in PINS.items():
        prior.exact(ROOT/name, digest)
    import fitz

    gains = [gain(v) for v in MODES]
    rows = []
    with fitz.open(stream=raw, filetype="pdf") as d:
        if len(d) != 13:
            raise ValueError("reviewed source page count differs")
        paths = d[7].get_drawings()
        if len(paths) != 9485:
            raise ValueError("reviewed source geometry differs")
        for i in LEGEND:
            line = paths[i]
            if (tuple(round(c, 3) for c in line["color"]) != (.192, .522, .608)
                    or len(line["items"]) != 1 or line["items"][0][0] != "l"
                    or line["dashes"] == "[] 0"):
                raise ValueError("reviewed DCV dash-dot swatch differs")
        for panel, (axes, _) in prior.PANELS.items():
            port = "noise" if panel == "noise_main" else "voltage"
            for f in prior.FREQ:
                intervals = [display(paths, panel, f, g) for g in (.75, 1.5)]
                for g in gains:
                    k = g["controller_K_V_per_A"]
                    out, err, wrong = transfer(f, port, k)
                    mirror, _, _ = transfer(-f, port, k)
                    rows.append(dict(
                        panel=panel, bandwidth_mode=g["mode"], frequency_over_fs=f,
                        frequency_hz=f/TS, unit="A/V" if port == "voltage" else "1",
                        magnitude=abs(out), primary_interval=intervals[0],
                        wide_interval=intervals[1],
                        primary_status=status(intervals[0], abs(out), axes[-1]),
                        wide_status=status(intervals[1], abs(out), axes[-1]),
                        independent_full_feedback_error=err,
                        wrong_removed_plant_pole_error=wrong,
                        wrong_signed_frequency_magnitude_error=abs(abs(out)-abs(mirror)),
                    ))
    q = cmath.exp(-1j * math.tau * TARGET * TS)
    p1_magnitude = abs((1-P1)**3*q*q/(1-P1*q)**3)
    counts = {
        mode: {key: dict(Counter(v[key] for v in rows if v["bandwidth_mode"] == mode))
               for key in ("primary_status", "wide_status")}
        for mode in MODES
    }
    return dict(
        doi=DOI, source_pdf_sha256=PDF_SHA, source_pdf_bytes=len(raw), source_page=8,
        source_control_period_s=TS, source_electrical_hz=FE, source_bandwidth_hz=TARGET,
        source_bandwidth_definition_known=False, gains_inferred_from_plot=False,
        source_2dof_nominal_pole=P1, source_2dof_magnitude_at_500Hz=p1_magnitude,
        source_2dof_magnitude_dB_at_500Hz=20*math.log10(p1_magnitude),
        runner_sha256=sha(Path(__file__).read_bytes()), code_pins=PINS,
        gains=gains, rows=rows, counts=counts, original_numerical_acceptance=False,
        independent_hardware=False, original_native_replayed=False,
        scope="conditional source nominal analytic curve, not measured current or complete paper",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().pdf), sort_keys=True, indent=2, allow_nan=False))
