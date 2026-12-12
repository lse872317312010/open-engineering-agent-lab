"""No board control. Decode one replay clock before entering the simulator."""

import re
from pathlib import Path

import numpy as np

COUNT = 40860
HEADER = "k,adc_time_ns,release_ns,compute_ns"
BASE = np.arange(COUNT, dtype="<i8") * 50000
LIMIT = 3 * 1024 * 1024


def example():
    rows = [HEADER, "0,0,0,12000"]
    for k in range(1, COUNT):
        adc = 50000 * k - 25000 + (137 * k) % 5001 - 2500
        duration = {219: 24999, 220: 25000, 221: 25001}.get(k % 1000, 12000)
        rows.append(f"{k},{adc},0,{duration}")
    return ("\n".join(rows) + "\n").encode()


def parse(raw):
    if len(raw) > LIMIT:
        raise ValueError("CSV exceeds 3 MiB")
    rows = raw.decode("utf-8-sig").splitlines()
    if len(rows) != COUNT + 1 or rows[0] != HEADER:
        raise ValueError(f"expected {HEADER} and {COUNT} rows")
    fields = np.empty((COUNT, 4), dtype="<i8")
    line = re.compile(r"[0-9]{1,5},[0-9]{1,10},-?[0-9]{1,5},[0-9]{1,5}")
    for k, s in enumerate(rows[1:]):
        if not line.fullmatch(s):
            raise ValueError(f"invalid integer at k={k}")
        fields[k] = [int(v) for v in s.split(",")]
    k, adc, release, duration = fields.T

    def reject(mask, why):
        bad = np.flatnonzero(mask)
        if bad.size:
            raise ValueError(f"{why} at k={bad[0]}")

    reject(k != np.arange(COUNT), "sequence")
    if adc[0] != 0 or release[0] != 0:
        raise ValueError("initial ADC/release must be 0")
    jitter = adc - BASE + 25000
    jitter[0] = 0
    reject(np.abs(jitter) > 2500, "ADC outside registered range")
    start = BASE + release
    reject((start < adc + 2500) & (k > 0), "ADC not ready")
    reject(duration <= 0, "nonpositive compute_ns")
    finish = start + duration
    reject(finish >= BASE + 50000, "U2 overrun")
    reject(np.r_[False, finish[:-1] > start[1:]], "task overlap")
    left = BASE + 25000 - finish
    return dict(
        adc_time_ns=adc.copy(),
        release_ns=release.astype("<i4"),
        compute_ns=duration.astype("<i4"),
        jitter_ns=jitter.astype("<i4"),
        slack_ns=left.astype("<i4"),
        missed=(left <= 0).astype("u1"),
    )


def summary(z):
    left = z["slack_ns"]
    bad = np.flatnonzero(left <= 0)
    avail = BASE + z["release_ns"] - z["adc_time_ns"] - 2500
    return dict(
        misses=len(bad),
        ties=int(np.count_nonzero(left == 0)),
        first_miss=int(bad[0]) if bad.size else None,
        min_slack_ns=int(left.min()),
        min_adc_margin_ns=int(avail[1:].min()),
    )


def supplied():
    return parse(Path("clock.csv").read_bytes())


def independent():
    """Re-read the frozen input using NumPy. Use absolute timestamps for all decisions."""
    data = np.loadtxt("clock.csv", delimiter=",", dtype=np.int64, skiprows=1, encoding="utf-8-sig")
    if data.shape != (COUNT, 4) or not np.array_equal(data[:, 0], np.arange(COUNT)):
        raise ValueError("clock identity")
    t = data[:, 0] * 50000
    stamp, start, cost = data[:, 1], t + data[:, 2], data[:, 3]
    end = start + cost
    delta = stamp - np.maximum(0, t - 25000)
    if (
        stamp[0] != 0
        or start[0] != 0
        or np.max(abs(delta)) > 2500
        or np.any(cost <= 0)
        or np.any(start[1:] < stamp[1:] + 2500)
        or np.any(start[1:] < end[:-1])
        or np.any(end >= t + 50000)
    ):
        raise ValueError("invalid reference timestamps")
    return dict(
        adc_time_ns=stamp,
        release_ns=start - t,
        compute_ns=cost,
        jitter_ns=delta,
        slack_ns=t + 25000 - end,
        missed=end >= t + 25000,
    )
