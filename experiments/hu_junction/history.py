"""Read only registered natural records. Never resample or relabel a forced-control case."""

import io
import json
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from heat import DRIVE, DT, GATE, ROOT, TICKS, audit_tail, check, power_array, sha, verified

REPLAY = ROOT.parent / "hu_replay"
SCENARIOS = ((40423, 1), (67391, 1), (91753, 1), (67391, -1))
ARMS = ("pi", "hu_dual")
RESOLUTIONS = (1, 2, 4, 8)


def matrix():
    return {
        f"s{seed}-typ45-003750-{'f' if sign > 0 else 'r'}-{arm}-{n}": (seed, sign, arm, n)
        for (seed, sign), arm, n in product(SCENARIOS, ARMS, RESOLUTIONS)
    }


def check_records(rows):
    keys = {r["key"] for r in rows}
    expected = matrix()
    check(
        len(keys) == len(rows) and keys == expected.keys(), "natural matrix incomplete or repeated"
    )
    for r in rows:
        key = r["key"]
        check(
            (r["seed"], r["direction"], r["inner"], r["n"]) == expected[key]
            and r["initial_mdeg"] == 3750
            and r["arm"] == "feedback"
            and r["outer"] == "pi"
            and r["trace"] == key + ".npz"
            and r["resistance"] == "typ45",
            "selection " + key,
        )


def registry():
    def source(key):
        data = (REPLAY / "evidence" / (key + ".json")).read_bytes()
        return json.loads(verified(data, DRIVE[key + "_sha256"], "upstream " + key))

    review, index = source("review"), source("index")
    check(
        review["schema"] == "oeal.hu.replay.v1"
        and len(review["records"]) == 104
        and index["review_sha256"] == DRIVE["review_sha256"],
        "wrong experiment",
    )
    native = {
        p["arms"][arm]["cases"][name]
        for block in review["blocks"]
        for p in block["pairs"]
        for arm in ARMS
        for name in ("A", "D")
    }
    rows = [s["row"] for s in review["records"] if s["row"]["key"] in native]
    check_records(rows)
    for r in rows:
        spec = index["files"][r["trace"]]
        check(
            spec["sha256"] == r["sha256"] and 0 < spec["size"] <= 12_000_000,
            "source entry " + r["key"],
        )
        path = Path(spec["path"])
        check(
            not path.is_absolute()
            and ".." not in path.parts
            and path.parts[0] in {"hu_margin", "hu_angle", "hu_refinement"},
            "unexpected file",
        )
    return [(r, index["files"][r["trace"]]) for r in rows]


def fetch(out, jobs):
    """Use the parent's immutable download primitives, including resume and no-clobber."""
    import importlib.util

    location = REPLAY / "fetch_waves.py"
    verified(
        location.read_bytes(),
        "d8a14afee02ec6b1419b102b9d91f7122bc7a709b53b58c60fc1225b30bf4a9c",
        "hu_replay fetch_waves",
    )
    module = importlib.util.spec_from_file_location("fetch_waves", location)
    api = importlib.util.module_from_spec(module)
    module.loader.exec_module(api)
    out.mkdir(parents=True, exist_ok=True)

    def restore(item):
        row, spec = item
        path = out / row["trace"]
        url = api.SOURCE + DRIVE["parent"] + "/experiments/" + spec["path"]
        data = path.read_bytes() if path.exists() else api.download(url, spec["size"])
        check(len(data) == spec["size"], "length " + path.name)
        api.write_new(path, verified(data, spec["sha256"], path.name))
        return path.name

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, name in enumerate(pool.map(restore, registry())):
            print(i + 1, name, flush=True)


def verify_column(x, spec):
    check(
        x.shape == (TICKS,) and [x.dtype.str, x.size, sha(x.tobytes())] == spec,
        "shift, length, type or column hash mismatch",
    )


def check_watts(x):
    check(power_array(x).size == TICKS, "power must cover the 2.043 s record")


def read_power(r, spec, folder):
    path = folder / r["trace"] if folder else ROOT.parent / spec["path"]
    data = verified(path.read_bytes(), r["sha256"], path.name)
    check(len(data) == spec["size"], "trace length")
    with np.load(io.BytesIO(data), allow_pickle=False) as a:
        channels = {}
        for k in ("switch_w", "series_w", "junction_c", "adc_time_ns", "release_ns", "compute_ns"):
            channels[k] = a[k]
            verify_column(channels[k], r["arrays"][k])
        check(
            np.array_equal(a["owner"], np.arange(TICKS))
            and (a["slot"] == 1).all()
            and (np.diff(channels["adc_time_ns"]) > 0).all(),
            "clock history",
        )
    sw, series, tj = (channels[k] for k in ("switch_w", "series_w", "junction_c"))
    check_watts(sw)
    check_watts(series)
    check(
        float(tj.max()) == r["peak_junction_c"] and float(tj[-1]) == r["final_junction_c"],
        "P6 junction mismatch",
    )
    return sw, series, tj


def absmax(x):
    return float(np.max(np.abs(x)))


def transfer(net, r, spec, folder=None):
    """The upper/lower functions apply to the hottest of six quasi-ideal cases."""
    sw, series, tj = read_power(r, spec, folder)
    total = sw + series
    hot = net.filter(total)
    at = int(hot.argmax())
    eq, sw_only, series_only = (net.filter(x) for x in (total / DRIVE["devices"], sw, series))
    ref = net.convolve(total)
    fft = absmax(hot - ref)
    tail_error = absmax(hot - audit_tail(net, total))
    split = max(absmax(hot - sw_only - series_only), absmax(hot - DRIVE["devices"] * eq))
    energy = dict(
        conduction_j=float(DT * series.sum()),
        switching_j=float(DT * sw.sum()),
        device_j=float(DT * total.sum()),
    )
    balance = max(abs(energy[k] - r[k]) for k in energy)
    checks = dict(
        energy=balance <= GATE["energy_abs_j"],
        plateau_fft=fft <= GATE["fft_abs_k"],
        superposition=split <= GATE["superposition_abs_k"],
        positive=bool(np.isfinite(hot).all() and (hot >= eq).all() and (eq >= 0).all()),
    )
    meta = {
        k: r[k]
        for k in (
            "key",
            "seed",
            "direction",
            "inner",
            "n",
            "initial_mdeg",
            "trace",
            "peak_junction_c",
            "final_junction_c",
            "worst_rms_rad_s",
        )
    }
    row = dict(
        meta,
        source=spec,
        **energy,
        duration_s=DT * TICKS,
        mean_w=float(total.mean()),
        peak_w=float(total.max()),
        peak_w_tick=int(total.argmax()),
        at_tick=at,
        endpoint_s=(at + 1) * DT,
        peak_upper_k=float(hot[at]),
        peak_lower_k=float(eq.max()),
        peak_sw_part_k=float(sw_only[at]),
        peak_series_part_k=float(series_only[at]),
        final_upper_k=float(hot[-1]),
        final_lower_k=float(eq[-1]),
        parent_at_c=float(tj[at]),
        energy_error_j=balance,
        fft_error_k=fft,
        diagnostic_tail_error_k=tail_error,
        fft_error_tick=int(np.argmax(np.abs(hot - ref))),
        superposition_error_k=split,
        checks=checks,
        passed=all(checks.values()),
    )
    return (
        row,
        dict(upper_k=hot, lower_k=eq, upper_switch_k=sw_only, upper_series_k=series_only),
        total,
    )
