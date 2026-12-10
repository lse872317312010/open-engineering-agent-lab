"""Prepare clock-aligned engineering curves; the NPZ files retain every unrounded sample."""

import json

import numpy as np
from p9_target_loop import sha

SCALES = dict(
    t_s=1e6,
    speed_rad_s=1e6,
    speed_ref_rad_s=1e6,
    encoder_speed_rad_s=1e6,
    iq_reference_a=1e5,
    id_a=1e5,
    iq_a=1e5,
    i_a_a=1e5,
    i_b_a=1e5,
    i_c_a=1e5,
    torque_nm=1e6,
    load_nm=1e6,
    v_alpha_v=1e5,
    v_beta_v=1e5,
    recon_alpha_v=1e5,
    recon_beta_v=1e5,
    bus_v=1e5,
    winding_c=1e7,
    case_c=1e7,
    resistance_ohm=1e8,
    flux_alpha_wb=1e7,
    flux_beta_wb=1e7,
    copper_power_w=1e7,
    theta_rad=1e7,
    applied_duty_a=1e6,
    pole_duty_a=1e6,
    requested_duty_a=1e6,
)
# Align control quantities to the physical interval or measurement they describe.
# e.g. the voltage estimate logged in row k+1 reconstructs interval k-1 ending at row k.
NEXT_ROW = {
    "encoder_speed_rad_s",
    "iq_reference_a",
    "requested_duty_a",
    "recon_alpha_v",
    "recon_beta_v",
}


def wave_record(w, *, dense=False):
    n = len(w["t_s"])
    idx = {0, n - 1, *range(0, n, 52)}
    error = abs(w["speed_rad_s"] - w["speed_ref_rad_s"])
    for a in range(0, n, 400):
        b = min(n, a + 400)
        for channel in (error, w["iq_a"]):
            window = channel[a:b]
            idx.update((a + int(window.argmin()), a + int(window.argmax())))
    idx.update(t for t in (480, 600, 601, 1000, 1001) if t < n)
    if n > 601:
        idx.add(601 + int(error[601:].argmax()))
    idx = list(range(n)) if dense else sorted(idx)
    waves = {}
    for key, scale in SCALES.items():
        if key == "copper_power_w":
            vals = np.r_[np.nan, np.diff(w["copper_j"]) / 50e-6]
        elif key in w:
            vals = w[key]
        else:
            continue
        if key in NEXT_ROW:
            vals = np.r_[vals[1:], np.nan]
        prev = 0
        deltas = []
        for v in vals[idx]:
            if not np.isfinite(v):
                deltas.append(None)
                continue
            num = round(float(v) * scale)
            deltas.append(num - prev)
            prev = num
        waves[key] = deltas
    return waves


def edge_window(e, tick):
    k = e["tick"]
    left, right = np.searchsorted(k, [tick, tick + 1])
    if left == right:
        raise ValueError("missing PWM period")
    us = (e["end_s"][left:right] - tick * 50e-6) * 1e6
    out = dict(tick=int(tick), us=[0, *np.round(us, 7).tolist()])
    for k in ("command_bits", "blank_bits", "pole_bits"):
        out[k] = e[k][left:right].astype(int).tolist()
    for k, init in (("ia_a", 0.0), ("ib_a", 0.0), ("ic_a", 0.0), ("bus_v", 10.8)):
        out[k] = [float(e[k][left - 1]) if left else init, *np.round(e[k][left:right], 7).tolist()]
    return out


def trace(folder, *, dense=False):
    s = json.loads((folder / "score.json").read_bytes())
    for kind in ("edges", "signals"):
        if sha(folder / (kind + ".npz")) != s[kind + "_sha256"]:
            raise ValueError("waveform checksum mismatch")
    with (
        np.load(folder / "signals.npz", allow_pickle=False) as w,
        np.load(folder / "edges.npz", allow_pickle=False) as e,
    ):
        wave = wave_record(w, dense=dense)
        n = len(w["t_s"]) - 1
        start = min(601, n)
        peak = start + int(np.argmax(abs(w["speed_rad_s"][start:] - w["speed_ref_rad_s"][start:])))
        edges = {
            name: edge_window(e, int(k))
            for name, k in (("grade", max(0, peak - 1)), ("steady", min(2500, n - 1)))
        }
    return dict(score=s, wave=wave, edges=edges)
