"""Liu Figs. 3d–6d. Register the red pulse and replay a dense speed window.

Read raster values before comparing simulated signals. The red stroke lies on
top of other strokes near the load. Its extent is a coarse visual diagnostic,
with no assumption about author samples between the rendered pixels.
"""
import hashlib
import math

import numpy as np
from PIL import Image

from diagnostics import HZ
from probe import read_csv, require, sha

BASE = "https://mdpi-res.com/energies/energies-17-02974/article_deploy/html/images/"
# Fig., filename, publisher suffix and hash of the exact copy in the first bundle.
FILES = {
    3: ("liu-003b.png", "003b", "ab4cbaa3cf922345868d82475bca49d4b00a90a132b2426b83aac67549d1b601"),
    4: ("liu-004b.png", "004b", "7fa4271fe1b15e319e43a55b43b62486405cd4d6a7f5e2590e362def749b8f17"),
    5: ("liu-005.jpg", "005", "b16e432e8a6d1a75044f32527b510e1a1f6dd302f01be48568ee4625aafe0e61"),
    6: ("liu-006.jpg", "006", "25ad1cbd68d576139c901c93fbb93eb65072dc42350bd72e8bc89d07b4b0e79c"),
}
# x left/right and y top/bottom in pixels, time limits, rpm bounds, load time.
FRAMES = {
    3: (353., 543., 5., 113., 5., 10., -10., 40., 8.),
    4: (352., 543., 5., 113.5, 5., 10., -5., 20., 8.),
    5: (341., 501.5, 256., 347.5, 8., 19., -25., 5., 13.),
    6: (340.5, 501., 255.5, 347., 8., 19., -15., 3., 13.),
}
COLUMNS = ("time_s ref_rad_s state_rad_s feedback_rad_s speed_error_rad_s speed_error_rpm"
           ).split()
COUNT = 8020  # 401 whole carriers, including the 20 ms and 40 ms checkpoints.


def panel(image, frame, *, shift=0):
    xl, xr, yt, yb, start, end, low, high, event = frame
    a, b, c, d = map(round, (xl, xr, yt, yb))
    gray = image.max(axis=2)
    lines = [gray[y-1:y+2, a:b].min(axis=0) for y in (c, d)]
    lines += [gray[c:d, x-1:x+2].min(axis=1) for x in (a, b)]
    require(all(np.mean(line < 215) > .95 for line in lines), "panel frame")
    x = round(xl+(event-start)*(xr-xl)/(end-start)) + shift
    scale = (high-low)/(yb-yt)
    zero = yt+high/scale
    red = image[:, :, 0]-image[:, :, 1:].max(axis=2)
    y0 = round(zero)-5
    baseline = np.nonzero(red[y0:y0+11, x-19:x-5] > 15)[0]+y0
    require(len(baseline) >= 10 and abs(np.median(baseline)-zero) < 1.5, "zero reference")
    # Positive speed error for opposing load increase, negative for unloading.
    direction = -1 if event == 8 else 1
    cuts = {}
    for threshold in (15, 30, 45):
        ys, xs = np.where(red[c+1:d, x-3:x+4] > threshold)
        ys, xs = ys+c+1, xs+x-3
        select = (ys-zero)*direction > 6
        require(np.sum(select) >= 30, "missing shock pulse")
        y = int(max(ys[select]) if direction > 0 else min(ys[select]))
        tx = float(np.median(xs[ys == y]))
        cuts[str(threshold)] = dict(pixels=int(np.sum(select)), peak_xy=[tx, y],
                                    extent_rpm=high-(y-yt)*scale)
    rpm = [row["extent_rpm"] for row in cuts.values()]
    # A reading range, not a confidence interval. Keep edge censoring explicit.
    lo, hi = min(rpm)-3*scale, max(rpm)+3*scale
    return dict(frame_xyxy_px=[xl, yt, xr, yb], time_s=[start, end], speed_rpm=[low, high],
                load_s=event, load_x_px=x, zero_y_px=zero,
                red_zero_y_px=float(np.median(baseline)), rpm_per_pixel=scale,
                seconds_per_pixel=(end-start)/(xr-xl), chroma_thresholds=cuts,
                reading_rpm=[max(low, lo), min(high, hi)],
                overlaps_plot_boundary=(lo <= low or hi >= high))


def observe(folder):
    observations = {}
    for fig, (name, suffix, digest) in FILES.items():
        path = folder / "renders" / name
        require(sha(path) == digest, "unverified image")
        with Image.open(path) as source:
            image = np.asarray(source.convert("RGB"), dtype=int)
        frame = FRAMES[fig]
        obs = panel(image, frame)
        for negative in ("clock", "frame"):
            try:
                if negative == "clock":
                    panel(image, frame, shift=8)
                else:
                    panel(image, (frame[0]+6, *frame[1:]))
            except ValueError as err:
                cause = str(err)
                require(cause == "panel frame" if negative == "frame" else
                        cause in ("zero reference", "missing shock pulse"), "bad negative")
                obs[negative+"_negative"] = cause
            else:
                raise ValueError("missed panel negative")
        obs.update(url=BASE+"energies-17-02974-g"+suffix+"-550.jpg",
                   raster="renders/"+name, sha256=digest)
        observations[str(fig)] = obs
    return observations


def replay_peak(run, rows, mode, obs):
    """Restart on the carrier boundary at the disturbance with all memories."""
    import liu_restart
    from benchmarks.track_e import liu
    cols = run["trace"]["columns"]
    event = int(run["load_step_s"]*HZ)
    ticks = np.rint(rows[:, 0]*HZ).astype(int)
    start = np.searchsorted(ticks, event)
    require(ticks[start] == event, "missing event state")
    seed = {col: [v] for col, v in zip(cols, rows[start].tolist(), strict=True)}
    span = range(event, event+COUNT)
    seed["time_s"] = [k/HZ for k in span]
    seed["load_nm"] *= COUNT
    ref = [liu.reference(run["case"], k) for k in span]
    seed["ref_rad"], seed["ref_rad_s"], seed["ref_rad_s2"] = zip(*ref, strict=True)
    _, rebuilt = liu_restart.run_mode(run, seed, mode)
    keep = (ticks >= event) & (ticks < event + COUNT)
    j = ticks[keep]-event
    require(all(t in j for t in (0, 4000, 8000)), "missing checkpoints")
    require(all(np.array_equal(rebuilt[c][j], rows[keep, cols.index(c)])
                for c in liu_restart.COLUMNS), "speed window differs")
    err = rebuilt["ref_rad_s"]-rebuilt["measured_speed_rad_s"]
    require(np.array_equal(err[j], rows[keep, cols.index("speed_error_rad_s")]),
            "error column mismatch")
    rpm = err*60/math.tau
    y = np.column_stack([rebuilt[c] for c in ("time_s", "ref_rad_s", "speed_rad_s",
                                               "measured_speed_rad_s")] + [err, rpm])
    k = int(np.argmax(abs(rpm)))
    require(0 < k < COUNT-1, "peak on boundary")
    expected = obs["chroma_thresholds"]["30"]["extent_rpm"]
    scale = obs["rpm_per_pixel"]
    nominal, wrong = (rpm[k]-expected)/scale, (err[k]-expected)/scale
    require(abs(wrong) > 20, "rpm vs rad/s negative")
    samples = sorted({*range(0, COUNT, 40), k-1, k, k+1, COUNT-1})
    return dict(ticks=COUNT, replayed_checkpoints=len(j), peak_tick=event+k,
                peak_rpm=float(rpm[k]), time_s=float(y[k, 0]),
                peak_minus_red_px=float(nominal), wrong_units_minus_red_px=float(wrong),
                full_samples_f64le_sha256=hashlib.sha256(y.astype("<f8").tobytes()).hexdigest(),
                columns=COLUMNS, samples=y[samples].tolist())


def compare(folder, old, runs):
    figures = observe(folder)
    for fig, obs in figures.items():
        key = f"t{int(fig)-2}_modified"
        before, after = old["runs"][key], runs[key]
        direct = read_csv(folder/"liu-switch/liu", before)
        secant = np.array(after["trace"]["samples"])
        obs["direct"] = replay_peak(before, direct, "pulse", obs)
        obs["secant"] = replay_peak(after, secant, "pulse_secant", obs)
        obs["secant_minus_direct_rpm"] = obs["secant"]["peak_rpm"]-obs["direct"]["peak_rpm"]
    return figures
