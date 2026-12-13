"""Source readings and passive thermal response. SI quantities, case-relative kelvins."""

import hashlib
import io
import json
from pathlib import Path

import numpy as np
from scipy import optimize, signal

ROOT = Path(__file__).resolve().parent
PROTOCOL = "cb4f57dbadb463073dacd7857677d8aef7364d6caabdcd41e797588449fa8ba5"
READINGS = "b42c5a4a77ca709187be2b4b7e16c708eaac0bb829a8fd5e48f98c3ac5c03998"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(data, expected, label):
    check(sha(data) == expected, "SHA-256 mismatch for " + label)
    return data


def write_json(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)
        f.write("\n")


PLAN = json.loads(verified((ROOT / "contract.json").read_bytes(), PROTOCOL, "contract"))
SRC = PLAN["source"]
READ = PLAN["sampling"]
GATE = PLAN["acceptance"]
DRIVE = PLAN["drive"]
DT, TICKS, RJC = DRIVE["tick_s"], DRIVE["ticks"], SRC["r_jc_k_w"]


def pulse_targets():
    single = [v * 10.0**e for e in READ["single_exponents"] for v in READ["single_mantissas"]]
    targets = [(0, t, "single" if i % 2 else "fit") for i, t in enumerate([*single, 1.0])]
    targets += [
        (int(d), u * 1e-6, "periodic")
        for d in READ["palette"]
        if d != "0"
        for u in READ["periodic_us"]
    ]
    rows = []
    for pct, t, name in targets:
        x = round(READ["x_at_10us"] + READ["x_per_decade"] * float(np.log10(t / 1e-5)))
        x = max(128, min(1799, x))
        actual = 1e-5 * 10.0 ** ((x - READ["x_at_10us"]) / READ["x_per_decade"])
        rows.append(dict(duty_pct=pct, nominal_s=t, set=name, x_px=x, t_s=actual))
    return rows


def sample_curve(a, x, pct):
    """Pick only from the registered color and x band. Never search near a predicted y."""
    low, high = 240, (354 if x > 1440 else 680)
    band = a[low : high + 1, x - 2 : x + 3].astype(np.int16)
    color = np.asarray(READ["palette"][str(pct)])
    match = np.max(np.abs(band - color), axis=2) <= 22
    if pct == 10:
        r, g, b = band.transpose(2, 0, 1)
        match &= (g > r) & (r == b)
    ys, xs = np.nonzero(match)
    columns = int(np.unique(xs).size)
    span = int(np.ptp(ys)) if ys.size else None
    reason, y = "ok", None
    if ys.size < 5 or columns < 3:
        reason = "obscured"
    elif span > 8:
        reason = "wide"
    else:
        y = float(np.median(ys)) + low
    return dict(reason=reason, y_px=y, hits=int(ys.size), columns=columns, span_px=span)


def ordinate(y):
    return None if y is None else 10.0 ** ((READ["y_at_unity"] - y) / READ["y_per_decade"])


def from_image(a):
    w, h = SRC["size_px"]
    check(a.dtype == np.uint8 and a.shape == (h, w, 3), "figure dimensions")
    verified(a.tobytes(), SRC["rgb_sha256"], "figure RGB")
    rows = pulse_targets()
    for s in rows:
        s.update(sample_curve(a, s["x_px"], s["duty_pct"]))
        s.update(z=ordinate(s["y_px"]))
    return rows


def extract(data):
    verified(data, SRC["pdf_sha256"], "TI PDF")
    import pypdf

    check(pypdf.__version__ == "7.3.1", "expected pypdf 7.3.1 for local extraction")
    obj = pypdf.PdfReader(io.BytesIO(data)).get_object(SRC["object"])
    check(
        obj["/Subtype"] == "/Image"
        and obj["/ColorSpace"] == "/DeviceRGB"
        and obj["/BitsPerComponent"] == 8
        and [obj["/Width"], obj["/Height"]] == SRC["size_px"],
        "unexpected image type",
    )
    w, h = SRC["size_px"]
    return from_image(np.frombuffer(obj.get_data(), np.uint8).reshape(h, w, 3))


def read_source(path):
    return extract(path.read_bytes())


def validate_samples(rows):
    ref = pulse_targets()
    check(len(rows) == len(ref), "target count")
    for s, r in zip(rows, ref, strict=True):
        check(all(s.get(k) == v for k, v in r.items()), "target order, duty, split or time")
        if s["reason"] == "ok":
            check(np.isfinite(s["z"]) and s["z"] > 0, "unusable reading")
        else:
            check(s["reason"] in ("wide", "obscured") and s["z"] is None, "unlogged rejection")


def load_points(path):
    rows = json.loads(verified(path.read_bytes(), READINGS, "TI readings"))
    validate_samples(rows)
    for s in rows:
        check(s["z"] == ordinate(s["y_px"]), "reading does not match pixel")
        reason = (
            "obscured"
            if s["columns"] < 3 or s["hits"] < 5
            else ("wide" if s["span_px"] > 8 else "ok")
        )
        check(reason == s["reason"], "bad point exclusion")
    return rows


def power_array(power):
    x = np.asarray(power, float)
    check(
        x.ndim == 1 and x.size > 0 and np.isfinite(x).all() and (x >= 0).all(),
        "expected a nonempty, finite nonnegative vector in watts",
    )
    return x


class Foster:
    """Translate normalized RC parameters to existing SciPy filter and convolution APIs."""

    def __init__(self, tau_s, weights):
        tau, w = np.array(tau_s, float), np.array(weights, float)
        check(
            tau.ndim == w.ndim == 1
            and w.size > 0
            and tau.shape == w.shape
            and np.isfinite(tau).all()
            and np.isfinite(w).all()
            and (tau > 0).all()
            and (w >= 0).all()
            and abs(w.sum() - 1) <= 1e-12,
            "non-passive or unnormalized network",
        )
        self.tau, self.w = tau[w > 0], w[w > 0]
        self.tau.flags.writeable = False
        self.w.flags.writeable = False

    def branches(self):
        return [
            dict(tau_s=float(t), weight=float(w), r_k_w=float(RJC * w), c_j_k=float(t / (RJC * w)))
            for t, w in zip(self.tau, self.w, strict=True)
        ]

    def z(self, t_s, duty=0):
        t = np.asarray(t_s, float)
        check(
            np.logical_or((t >= 1e-5) & (t <= 1), t == 0).all()
            and 0 <= duty <= 1
            and not (duty and np.any(t == 0)),
            "pulse in [10 us,1 s], duty fraction in [0,1], zero only as cold limit",
        )
        a = -t[..., None] / self.tau
        return (-np.expm1(a) / (-np.expm1(a / duty) if duty else 1)) @ self.w

    def filter(self, power):
        x = power_array(power)
        # Zero-order-held input. Sample the state at the END of each tick.
        return sum(
            signal.lfilter([-RJC * w * np.expm1(-DT / t)], [1, -np.exp(-DT / t)], x)
            for t, w in zip(self.tau, self.w, strict=True)
        )

    def convolve(self, power):
        x = power_array(power)
        # Independently sample increments of the continuous step. Do not form
        # differences of power and do not move a loss event to the next tick.
        ages = DT * np.arange(x.size + 1)
        step = RJC * self.z(np.minimum(1.0, ages))
        return signal.fftconvolve(x, np.diff(step))[: x.size]


def fit(rows):
    validate_samples(rows)
    train = [s for s in rows if s["set"] == "fit" and s["reason"] == "ok"]
    check(len(train) == 26, "incomplete training set")
    t = np.array([s["t_s"] for s in train])
    z = np.array([s["z"] for s in train])
    tau = np.logspace(*PLAN["fit"]["tau_s_logspace"])
    basis = -np.expm1(-t[:, None] / tau)
    a = np.vstack((basis / z[:, None], np.full_like(tau, 1000.0)))
    w, _ = optimize.nnls(a, np.r_[np.ones(z.size), 1000.0])
    return Foster(tau, w / w.sum())


def evaluate(rows, net):
    validate_samples(rows)
    table = []
    for s in rows:
        pct = s["duty_pct"]
        prediction = float(net.z(s["t_s"], pct / 100))
        rel = None if s["z"] is None else prediction / s["z"] - 1
        limit = GATE["withheld_periodic_rel_max" if pct else "withheld_single_rel_max"]
        decision = None if rel is None or s["set"] == "fit" else abs(rel) <= limit
        table.append(dict(s, predicted_z=prediction, relative=rel, passed=decision))

    def series(label, pct):
        points = [
            s
            for s in table
            if s["set"] == label and (pct is None or s["duty_pct"] == pct) and s["z"] is not None
        ]
        worst = max(points, key=lambda s: abs(s["relative"]), default=None)
        return dict(
            set=label,
            duty_pct=pct,
            n=len(points),
            worst_s=worst["t_s"] if worst else None,
            max_abs_relative=abs(worst["relative"]) if worst else None,
            outliers=sum(s["passed"] is False for s in points),
            static_max_abs_relative=max((abs(1 / s["z"] - 1) for s in points), default=None),
        )

    fit_set, single, periodic = series("fit", 0), series("single", 0), series("periodic", None)
    duties = [series("periodic", int(d)) for d in READ["palette"] if int(d)]
    step = net.z(np.geomspace(1e-5, 1, 501))
    checks = dict(
        coverage_single=fit_set["n"] + single["n"] == GATE["required_single"],
        coverage_periodic=periodic["n"] >= GATE["min_periodic_total"]
        and min(d["n"] for d in duties) >= GATE["min_periodic_each"],
        single=bool(single["n"] and not single["outliers"]),
        periodic=bool(periodic["n"] and not periodic["outliers"]),
        passive=bool(
            net.z(0) == 0
            and (np.diff(step) >= -1e-12).all()
            and step[-1] <= 1 + 1e-12
            and abs(net.z(DT, 1) - 1) <= 1e-12
        ),
    )
    return dict(
        branches=net.branches(),
        samples=table,
        series=[fit_set, single, *duties],
        periodic=periodic,
        coordinate_factors={
            axis: [
                10 ** (-2.5 / READ[axis + "_per_decade"]),
                10 ** (2.5 / READ[axis + "_per_decade"]),
            ]
            for axis in ("x", "y")
        },
        checks=checks,
        passed=all(checks.values()),
    )


def audit_tail(net, power):
    """Ancillary diagnostic. Continue only the last tiny RC tail, never replace the gate."""
    x = power_array(power)
    age = DT * np.arange(x.size)
    # Continuous exponential integral over successive apertures.
    kernel = np.exp(-age[:, None] / net.tau) @ (-net.w * RJC * np.expm1(-DT / net.tau))
    return signal.fftconvolve(x, kernel)[: x.size]
