"""Rescore the fixed thermal workflow from its input watts and raw circuit samples."""

import json
import math

import numpy as np
from heat import DT, GATE, RJC, TICKS, Foster, check, evaluate, fit, load_points
from history import absmax, registry, transfer
from spice import compare
from study import CIRCUITS, POINTS, artifacts, identity, verdict

# Floating point differences in NNLS weights and matrix products may vary across CPUs.
# These limits are in addition to, never instead of, the registered gates.
REFIT_ABS_Z = 2e-8
HOST_ABS_K = 2e-6


def same(actual, expected, path="", tol=2e-12):
    if isinstance(expected, dict):
        check(isinstance(actual, dict) and actual.keys() == expected.keys(), "keys " + path)
        for k, v in expected.items():
            same(actual[k], v, path + "/" + k, tol)
    elif isinstance(expected, list):
        check(isinstance(actual, list) and len(actual) == len(expected), "count " + path)
        for i, v in enumerate(expected):
            same(actual[i], v, path + "/" + str(i), tol)
    elif isinstance(expected, float):
        check(
            type(actual) is float and math.isfinite(actual) and abs(actual - expected) <= tol,
            "numeric disagreement " + path,
        )
    else:
        check(type(actual) is type(expected) and actual == expected, "mismatch " + path)


def network(curve):
    cells = curve["branches"]
    return Foster([b["tau_s"] for b in cells], [b["weight"] for b in cells])


def check_net(net, ref):
    t = np.geomspace(1e-5, 1.0, 1001)
    for d in (0, 0.01, 0.02, 0.05, 0.1, 0.3, 0.5, 1.0):
        check(absmax(net.z(t, d) - ref.z(t, d)) <= REFIT_ABS_Z, "refit or reference pulse mismatch")


def check_waves(path, computed, row):
    with np.load(path, allow_pickle=False) as data:
        check(set(data.files) == computed.keys() and len(data.files) == 4, "thermal column set")
        for name, column in computed.items():
            a = data[name]
            check(
                a.dtype.str == "<f8"
                and a.shape == (TICKS,)
                and np.isfinite(a).all()
                and absmax(a - column) <= 2e-12,
                "thermal endpoints " + name,
            )
        y, lo = data["upper_k"], data["lower_k"]
        check(
            absmax(y - 6 * lo) <= GATE["superposition_abs_k"]
            and absmax(y - data["upper_series_k"] - data["upper_switch_k"])
            <= GATE["superposition_abs_k"],
            "per-tick allocation",
        )
        check(
            row["at_tick"] == int(y.argmax()) and row["endpoint_s"] == (1 + row["at_tick"]) * DT,
            "incorrect hot sample",
        )


def external(current, ref):
    same(current["summary"]["gates"], ref["summary"]["gates"])
    for k, v in identity().items():
        same(ref[k], v, k)
    check_net(network(current["curve"]), network(ref["curve"]))
    same(current["curve"]["checks"], ref["curve"]["checks"])
    for a, b in zip(current["curve"]["samples"], ref["curve"]["samples"], strict=True):
        same(a["passed"], b["passed"])
    for a, b in zip(current["rows"], ref["rows"], strict=True):
        for k in ("key", "source", "checks", "at_tick", "peak_w_tick", "passed", "trace"):
            same(a[k], b[k], k)
        for k in ("device_j", "switching_j", "conduction_j", "worst_rms_rad_s"):
            same(a[k], b[k], k)
        for k in (
            "peak_upper_k",
            "peak_lower_k",
            "final_upper_k",
            "final_lower_k",
            "peak_sw_part_k",
            "peak_series_part_k",
        ):
            same(a[k], b[k], k, HOST_ABS_K)
    for key in CIRCUITS:
        same(current["spice"][key]["passed"], ref["spice"][key]["passed"])


def verify(out, folder=None, expect=None):
    check(not (out / "failure.json").exists(), "incomplete run")
    study = json.loads((out / "review.json").read_bytes())
    for k, v in identity().items():
        same(study[k], v, k)
    check(
        study["environment"]["numpy"] == "2.2.6"
        and study["environment"]["scipy"] == "1.15.3"
        and study["environment"]["ngspice"] == "41",
        "engine version",
    )
    same(study["artifacts"], artifacts(out))
    data = load_points(POINTS)
    net = network(study["curve"])
    fresh = fit(data)
    check_net(net, fresh)
    curve = evaluate(data, net)
    same(study["curve"], curve)
    same(json.loads((out / "curve.json").read_bytes()), curve)
    check(abs(sum(b["r_k_w"] for b in net.branches()) - RJC) < 1e-12, "Rth normalization")
    sources = {"step": np.ones(2000)}
    rows = []
    for r, spec in registry():
        row, cols, total = transfer(net, r, spec, folder)
        check_waves(out / "waves" / row["trace"], cols, row)
        if r["key"] in CIRCUITS:
            sources[r["key"]] = total[:1024]
        rows.append(row)
    same(study["rows"], rows)
    same(json.loads((out / "drive.json").read_bytes()), rows)
    circuits = {key: compare(out / "spice" / key, net, sources[key]) for key in CIRCUITS}
    same(study["spice"], circuits)
    same(study["summary"], verdict(curve, rows, circuits))
    if expect:
        external(study, json.loads(expect.read_bytes()))
    return study
