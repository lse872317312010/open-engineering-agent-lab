"""Predeclared image measurements on the retained MDPI 550 px renders."""
import hashlib
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
from bounds import CASES, require
from PIL import Image

HERE = Path(__file__).resolve().parent
DIGESTS = (
    "c0451c52c4ff3b565f46aaa62c8e91eff554355b36f49aaaeea6dea703be5f5c",
    "72852df512490ff13d1952827f2f069639fa7737769890d42aa7c13806b840d3",
    "d8e6e52d1104882a24795512083fc446cb640152e818380441162b063227e05e",
    "40df52b3e9ac5272e6f8e4a91e3bcf73db4a55dfdc9dca3f224104ab3598114e",
    "c7fe6e8c75b2f4ec4cee451fbbb76e6ce57ad68e99833760d77d476e43806419",
    "207db69a499f6301834cec850a9367578315661f28ffe08749657d9010424af5",
    "3645eed77139df8deb16a59a3d87e290f5dd5c71e80254f00c1f4117f70dcd24",
)
# Left, right, top, bottom, elapsed disturbance settling [ms]. Axes are common.
FRAMES = {
    14: (59, 529, 19, 390, 88), 15: (49, 526, 26, 405, 57),
    16: (49, 533, 16, 398, 100), 17: (58, 530, 20, 393, 78),
    18: (52, 529, 22, 400, 110), 19: (63, 531, 19, 389, 82),
}


def render(n):
    f = HERE/"renders"/f"zhang-{n:03}.png"
    digest = hashlib.sha256(f.read_bytes()).hexdigest()
    require(digest == DIGESTS[n-13], "render has changed")
    return dict(file="renders/"+f.name, sha256=digest,
                url="https://mdpi-res.com/machines/machines-13-00573/article_deploy/"
                    f"html/images/machines-13-00573-g{n:03}-550.jpg")


def modes(rows):
    counts = np.bincount(rows)
    chosen = []
    for v in np.argsort(-counts, kind="stable"):
        if counts[v] > 0 and all(abs(v-r) > 4 for r in chosen):
            chosen.append(int(v))
            if len(chosen) == 2:
                break
    require(len(chosen) == 2, "undetected edge modes")
    return dict(modes=chosen, histogram={str(k): int(counts[k]) for k in counts.nonzero()[0]})


def plateaus(frame, gray, threshold):
    left, right, top, bottom, _ = frame
    mid = round(bottom-50*(bottom-top)/70)
    blocks = [gray[mid-30:mid+30, int(left+lo*(right-left)):int(left+hi*(right-left))]
              for lo, hi in ((.30, .48), (.75, .985))]
    dark = np.hstack(blocks) < threshold
    seen = dark[:, dark.any(axis=0)]
    upper = modes(mid-30 + seen.argmax(axis=0))
    lower = modes(mid+29 - seen[::-1].argmax(axis=0))
    levels = sorted(upper["modes"] + lower["modes"], reverse=True)
    require(len(set(levels)) == 4, "edge peaks merged")
    return dict(columns=dark.shape[1], nonempty=seen.shape[1], upper=upper, lower=lower,
                levels_y_px=levels, approximate_rad_s=[(bottom-y)*70/(bottom-top)
                                                      for y in levels])


def late_ink(frame, gray, start_ms, stop_ms, threshold):
    left, right, top, bottom, _ = frame
    y, x = np.where(gray < threshold)
    abs_error = abs(70*(bottom-y)-50*(bottom-top))
    interior = ((x-left)*600 > (start_ms+4)*(right-left)) & (
        (x-left)*600 < stop_ms*(right-left)) & (abs_error < 7*(bottom-top))
    subsets = {}
    for tolerance in (1, 2, 3, 4, 5, 6):
        selected = interior & (2*(abs_error-70*tolerance) > 5*(bottom-top))
        subsets[str(tolerance)] = int(len(np.unique(x[selected])))
    main = interior & (2*(abs_error-70*3) > 5*(bottom-top))
    return dict(start_exclusive_ms=start_ms+4, end_exclusive_ms=stop_ms,
                columns_beyond_5pct_by_px=subsets,
                xy_beyond_3px=np.column_stack((x[main], y[main])).tolist())


def aliases(panels, tolerance):
    """All possible integer ambiguities for four consecutive speed levels."""
    values = []
    for frame, rows in panels:
        _, _, top, bottom, _ = frame
        factor = Fraction(70, bottom-top)
        values.append([((bottom-y-tolerance)*factor, (bottom-y+tolerance)*factor) for y in rows])
    require(values, "no measured levels")
    rows = values[0]
    # Four levels imply a total span of 3 quanta. Thus the candidate
    # lowest positive index L is at most 3*v0_upper/(v3_lower-v0_upper).
    span = rows[-1][0]-rows[0][1]
    require(span > 0, "insufficient resolution")
    bound = math.floor(3*rows[0][1]/span)
    out = {}
    for index in range(1, bound+1):
        lo = max(v[0]/(index+i) for row in values for i, v in enumerate(row))
        hi = min(v[1]/(index+i) for row in values for i, v in enumerate(row))
        if lo <= hi:
            out[str(index)] = dict(quantum_interval_rad_s=[str(lo), str(hi)],
                                   midpoint_rad_s=float((lo+hi)/2))
    return out


def readings():
    panels = {}
    for fig, name in zip(FRAMES, CASES, strict=True):
        source = render(fig)
        gray = np.asarray(Image.open(HERE/source["file"]).convert("L"))
        frame = FRAMES[fig]
        left, right, top, bottom, duration = frame
        require(gray.shape[1] == 550 and all(np.mean(v < 205) > .98 for v in (
            *(gray[i-1:i+2, left:right].min(axis=0) for i in (top, bottom)),
            *(gray[top:bottom, i-1:i+2].min(axis=1) for i in (left, right)))), "frame drift")
        scans = {}
        for cut in (96, 128, 160):
            scans[str(cut)] = dict(
                edges=plateaus(frame, gray, cut),
                reference=late_ink(frame, gray, CASES[name][1], 290, cut),
                disturbance=late_ink(frame, gray, 300+duration, 590, cut))
        panels[str(fig)] = dict(case=name, source=source, frame=list(frame[:4]),
                                reference_ms=CASES[name][1], disturbance_ms=duration, scans=scans)
    rows = [(frame, panels[str(n)]["scans"]["128"]["edges"]["levels_y_px"])
            for n, frame in FRAMES.items()]
    fits = {str(t): dict(fig14=aliases(rows[:1], t), all=aliases(rows, t))
            for t in (1, Fraction(3, 2), 2)}
    probes = fits["1"]["fig14"]
    for index, probe in probes.items():
        distances = {}
        for n, (frame, levels) in zip(FRAMES, rows, strict=True):
            _, _, top, bottom, _ = frame
            distances[str(n)] = max(abs(bottom-y - probe["midpoint_rad_s"]*(int(index)+i)
                                        * (bottom-top)/70) for i, y in enumerate(levels))
        probe["max_distance_px"] = distances
    return dict(wiring=render(13), panels=panels, candidate_sets=fits,
                calibration="Fig. 14 only, gray<128 and one-pixel height allowance. "
                            "Simulate every midpoint. Other panels are never fit inputs.",
                cautions="Assumes four distinct edge modes represent consecutive positive "
                         "levels with no zero offset. Stroke widths, overdraw, noise and "
                         "rasterization prevent identification of any encoder or clock. "
                         "Late ink is a union over both channels, not classified samples.")
