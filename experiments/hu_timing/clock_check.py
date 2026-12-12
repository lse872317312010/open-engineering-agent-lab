"""Independent vectorized reconstruction of release, conversion, latches and ownership."""

import numpy as np

COUNT = 40860
BASE = 50000 * np.arange(COUNT, dtype=np.int64)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def reference(profile):
    require(profile in ("fixed", "adc", "late", "joint", "early"), "profile")
    k = np.arange(COUNT)
    cost = np.full(COUNT, 12000, dtype=np.int32)
    if profile in ("late", "joint", "early"):
        refresh = np.arange(20, COUNT, 20)
        cost[refresh] = np.resize([24000, 25000, 28000, 32000], len(refresh))
        for start in (1220, 1720, 7220, 7720):
            cost[(k % 13620 - start) % 13620 < 4] = 32000
    offset = np.zeros_like(cost)
    if profile in ("adc", "joint", "early"):
        offset[1:] = 1250 * np.random.default_rng(37641).integers(-2, 3, COUNT)[1:]
    advance = np.where((profile == "early") & (k > 0), 10000, 0).astype(np.int32)
    slack = 25000 - cost + advance
    return dict(
        jitter_ns=offset,
        compute_ns=cost,
        release_ns=-advance,
        slack_ns=slack,
        adc_time_ns=np.maximum(0, BASE - 25000 + offset),
        missed=(slack <= 0).astype("u1"),
    )


def schedule(profile, z):
    for key, v in reference(profile).items():
        require(np.array_equal(z[key], v), "schedule " + key)
    start = BASE + z["release_ns"]
    ready = start + z["compute_ns"]
    require(np.all(ready < BASE + 50000), "second deadline")
    require(np.all(z["adc_time_ns"][1:] + 2500 <= start[1:]), "ADC not ready")
    require(np.all(ready[:-1] <= start[1:]), "tasks overlap")
    require(np.array_equal(z["missed"], ready >= BASE + 25000), "tie policy")


def owners(z):
    k = np.arange(COUNT)
    late = z["missed"].astype(bool)
    require(np.array_equal(z["word_tick"][::2], k - 1), "U2 tick")
    require(np.all(z["word_slot"][::2] == 2), "U2 slot")
    require(np.array_equal(z["word_tick"][1::2], k - late), "U1 tick")
    require(np.array_equal(z["word_slot"][1::2], 1 + late), "U1 slot")
    for p in "abc":
        v = z["compare_" + p]
        require(np.array_equal(v[2::2], z["u2" + p][:-1]), "U2 applied")
        require(np.array_equal(v[1::2], np.where(late, v[::2], z["u1" + p])), "U1 applied")
