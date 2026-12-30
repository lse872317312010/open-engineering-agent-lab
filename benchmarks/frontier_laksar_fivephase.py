"""Laksar five-phase source map and actual scope waveform diagnostic."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/TIE.2025.3618891"
DATASET = "10.5281/zenodo.21467737"
REPO = "https://github.com/AI-RICE/CurrentSetpoints5f"
COMMIT = "ea34c10b47defc79373761a32e748037a66b691e"
SOURCE_INDEX = "https://dspace.zcu.cz/items/0ddc6223-c7c7-45cc-8b8b-2c3c6962bad1"
MAP = "IEEETIE_machine2_test_rev2_30A13V_ZSC_smooth.mat"
PINS = {
    "README.md": (
        1589,
        "ac23225dea9d645397df19f730d91fb8efb30df7867b551e1bed213eb4cbe2f1",
        "277b4b644c45f6e1e817ed4a8650a6370c26c83f",
    ),
    "PMSM_IEEETIE_machine2.m": (
        607,
        "f06eedc2fc06e7668d5832ab9639a2eb270ebcd619222fc01bb061e0a97b8040",
        "41b85db0c8852bd4641c70cfccebdb5226ab01c5",
    ),
    "PMSMBase.m": (
        1455,
        "718cb24bf510fda8f4f11194aa576b6d829254234e6148b33ca8f88a91fa07ec",
        "457d635dcca41356e77a673af70fb68829cba159",
    ),
    "PMSMBase2.m": (
        451,
        "f8753dded4163e79532b62a78ac72241b5871cab98408185866ba447836c0b0c",
        "4453713ea58cf41a88832ad198a1f40422b5dbbc",
    ),
    "Transform.m": (
        3673,
        "33ef30550c630f944085f76e3b202fdf2510f99102b49599f181ed9c70f423c7",
        "8920c2151fe2b8ca0347f01ef5528f8cac90e0c9",
    ),
    "lookup_approximation.c": (
        20478,
        "db002fd5e3b19255b76dd381559659a2ecae9a9b892ef14515dffba90c82f322",
        "de216cac69a7cffcb79bad7308a0d65b5141b558",
    ),
    "lookup_approximation.m": (
        13374,
        "fd2cb8a8bcab73484ad44d81e67a745f1edb6a7ff5edb0c037c5f06cda3f1420",
        "4790d6ca7578dd7a6db58e464594ce74bfc88ee6",
    ),
    "Tek000.png": (
        323799,
        "a129769bccf4b523f905a25ff7612e397e45aec88596b025d836ba06a5910df2",
        None,
    ),
    "Tek000_ch7.mat": (
        24000872,
        "2df0fd15d8227f617b8c408aaed22c9327b22c046722f6edb7a5fa6cc014bdcc",
        None,
    ),
    "Tek000_ch8.mat": (
        24000872,
        "412e4379a066f3c28f8ef40d09ac3056c8a7a2c3af0cb4b95de10f83a1494d84",
        None,
    ),
    MAP: (45950662, "c342365ac05109e5bbc57a581c464063c313db454623e5745abf9dacb31b8fda", None),
    "Numerical_opt_maps.rar": (
        34013049,
        "168104410654c0a3edd9e6f9f9ec069fdb06ef287edd73fc932376ec34842e61",
        None,
    ),
}
ARCHIVE = dict(
    map_md5="e4a3309afaf89d3df6f3e757ae041f83",
    map_crc32="ecb22a89",
    waveform_md5_official_not_computed="a52b9fedcaf98ad80e91448ee7f30cef",
    waveform_ranges=[[0, 1048575], [1048576, 25165823]],
    ch7_member_crc32="07ef446a",
    ch8_member_crc32="e80179cf",
    scope_png_crc32="50e9b335",
)
TEXT = (
    "Laksar et al. Machine2 exact source PMSMBase2.m: A=0, torque=2*b' i, "
    "b=m*pp/4*J*TPsi, numeric b=(-.005,.122,0,.003). "
    "Transform.m: phase i=cos(theta)*id1-sin(theta)*iq1"
    "+cos(3theta)*id3-sin(3theta)*iq3. "
    "Angle input is electrical; numerical model map, not actual measured single-phase dq."
)
NAMES = ("isd1", "isq1", "isd3", "isq3")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(root):
    root = Path(root)
    if root.resolve() != root.absolute():
        raise ValueError("linked source root")
    for n, (size, digest, git) in PINS.items():
        p = root / n
        if not p.is_file() or p.is_symlink() or p.stat().st_size != size:
            raise ValueError(f"wrong source identity: {n}")
        b = p.read_bytes()
        if sha(b) != digest or (
            git and hashlib.sha1(f"blob {size}\0".encode() + b).hexdigest() != git
        ):
            raise ValueError(f"wrong source identity: {n}")
        if n == "Numerical_opt_maps.rar" and hashlib.md5(b).hexdigest() != ARCHIVE["map_md5"]:
            raise ValueError("wrong official map archive MD5")


def coefficient_sets(root):
    import numpy as np

    c = (root / "lookup_approximation.c").read_text()
    m = (root / "lookup_approximation.m").read_text()
    a = {
        n: np.fromstring(v, sep=",")
        for n, v in re.findall(r"const double (p\w+)\[\d+\] = \{([^}]+)\}", c)
    }
    b = {
        n: np.fromstring(v.replace(";", ","), sep=",")
        for n, v in re.findall(r"\b(p\w+) = \[([^]]+)\];", m)
    }
    if len(a) != 74 or set(a) != set(b) or not all(np.array_equal(a[n], b[n]) for n in a):
        raise ValueError("source coefficient sets differ")
    limits = {n: float(v) for n, v in re.findall(r"const double (b\d+_max) = ([\d.]+);", c)}
    return a, limits


def select_region(w, t, a, b):
    import numpy as np

    def threshold(n):
        return np.polyval(a["p" + n], w)

    def hi(n):
        return b["b" + n + "_max"]

    return np.select(
        [
            ((w <= hi("01")) & (t < threshold("01")))
            | ((w <= hi("03")) & (w > hi("01")) & (t < threshold("03"))),
            ((w <= hi("34")) & (w > hi("01")) & (t < threshold("34")))
            | ((w <= hi("36")) & (w > hi("34")) & (t < threshold("36"))),
            (w <= hi("67")) & (w > hi("34")) & (t < threshold("67")),
            (
                ((w <= hi("01")) & (t >= threshold("01")))
                | ((w <= hi("41")) & (w > hi("01")) & (t >= threshold("41")))
            )
            & (t < threshold("12")),
            ((w <= hi("12")) & (t >= threshold("12")))
            | ((w <= hi("52")) & (w > hi("12")) & (t >= threshold("52"))),
            (w <= hi("45")) & (w > hi("12")) & (t >= threshold("45")),
            ((w <= hi("47")) & (w > hi("45")) & (t >= threshold("47"))) | (w > hi("34")),
        ],
        [0, 3, 6, 1, 2, 5, 7],
        default=4,
    )


def polynomial(c, w, t):
    # Triangular coefficient order is separately checked against MATLAB.
    d = {1: 0, 3: 1, 6: 2, 10: 3}[len(c)]
    n = 0
    y = 0.0
    for i in range(d + 1):
        for j in range(d - i + 1):
            y = y + c[n] * w**i * t**j
            n += 1
    return y


def evaluate_map(w, t, regions, a):
    import numpy as np

    x = np.zeros((len(w), 4))
    minimum = math.inf
    for r in range(8):
        z = regions == r
        for j, n in enumerate(NAMES):
            if not np.any(z):
                continue
            den = polynomial(a[f"p_{n}_{r}_den"], w[z], t[z])
            minimum = min(minimum, float(np.min(np.abs(den))))
            x[z, j] = polynomial(a[f"p_{n}_{r}_num"], w[z], t[z]) / den
    return x, minimum


def peaks(x, w, ipm, angles):
    import numpy as np

    theta = np.arange(angles) * 2 * np.pi / angles
    M = np.column_stack((np.cos(theta), -np.sin(theta), np.cos(3 * theta), -np.sin(3 * theta)))
    u = x @ ipm.Rs.T + w[:, None] * ((x @ ipm.L.T + ipm.Psi) @ ipm.J.T)
    pi = []
    pv = []
    pv0 = []
    for q, y in zip(
        np.array_split(x, math.ceil(len(x) / 512)),
        np.array_split(u, math.ceil(len(x) / 512)),
        strict=True,
    ):
        wave = q @ M.T
        volts = y @ M.T
        pp = volts.reshape(-1, 5, angles // 5)
        pi.extend(np.max(abs(wave), axis=1))
        pv.extend(np.max(np.max(pp, axis=1) - np.min(pp, axis=1), axis=1) / 2)
        pv0.extend(np.max(abs(volts), axis=1))
    return np.asarray(pi), np.asarray(pv), np.asarray(pv0)


def compile_phase():
    d = sha(TEXT.encode())
    a = dict(page=1, start=0, end=len(TEXT), sha256=d)
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=d,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=d)],
        )
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="laksar-fivephase-torque-phase",
            period_s=0.0001,
            source_sha256=d,
            assumptions=["Source Machine2 numerical model, no mechanical plant."],
            inputs=dict(d="A", q="A", d3="A", q3="A", c="1", s="1", c3="1", s3="1"),
            parameters=dict(
                td=dict(unit="V*s", value=-0.01),
                tq=dict(unit="V*s", value=0.244),
                tq3=dict(unit="V*s", value=0.006),
            ),
            states={},
            equations=[
                dict(name="te", expr="td*d+tq*q+tq3*q3", unit="A*V*s", anchor=a),
                dict(name="ia", expr="c*d-s*q+c3*d3-s3*q3", unit="A", anchor=a),
            ],
            outputs=dict(te="te", ia="ia"),
            updates={},
        ),
        src,
    )


def map_metrics(root):
    import numpy as np
    from scipy.io import loadmat

    # Only plain numeric fields of source MAT; no MCOS/function workspace execution.
    x = loadmat(
        root / MAP,
        squeeze_me=True,
        struct_as_record=False,
        variable_names=["IPM", "grid", "calc_opt"],
    )
    ipm, g = x["IPM"], x["grid"]
    if (
        g.clr.shape != (850, 804)
        or ipm.m != 5
        or ipm.pp != 8
        or ipm.Imax != 30
        or ipm.Umax != 13
        or x["calc_opt"].Vnonrot != 1
        or not np.allclose(ipm.b, [-0.005, 0.122, 0, 0.003])
    ):
        raise ValueError("unexpected source numerical map model")
    v = np.stack([getattr(g, n) for n in NAMES], axis=-1)
    m = np.isfinite(g.clr)
    if not np.array_equal(m, np.all(np.isfinite(v), axis=2)) or int(m.sum()) != 616088:
        raise ValueError("wrong source finite map mask")
    w, t = np.meshgrid(g.om_vec, g.T)
    w, t, r, truth = w[m], t[m], g.clr[m], v[m]
    torque = truth @ (2 * ipm.b)
    a, b = coefficient_sets(root)
    selected = select_region(w, t, a, b)
    out, den = evaluate_map(w, t, selected, a)
    oracle, den2 = evaluate_map(w, t, r, a)
    error = np.max(abs(out - truth), axis=1)
    oracle_error = np.max(abs(oracle - truth), axis=1)
    # Balanced deterministic sample incl all eight regimes.
    ix = np.unique(
        np.concatenate(
            [np.flatnonzero(r == j)[:: max(1, int((r == j).sum()) // 512)] for j in range(8)]
        )
    )
    pi, pv, pv0 = peaks(truth[ix], w[ix], ipm, 700)
    di, dv, _ = peaks(truth[ix], w[ix], ipm, 3500)
    ap, av, _ = peaks(out[ix], w[ix], ipm, 3500)
    model = compile_phase()
    err = 0.0
    for k, i in enumerate(ix[:1000]):
        d, q, d3, q3 = truth[i]
        th = k * 0.017
        y = model.step(
            dict(
                d=float(d),
                q=float(q),
                d3=float(d3),
                q3=float(q3),
                c=math.cos(th),
                s=math.sin(th),
                c3=math.cos(3 * th),
                s3=math.sin(3 * th),
            ),
            model.initial_state,
        )["outputs"]
        err = max(
            err,
            abs(y["te"] - torque[i]),
            abs(
                y["ia"]
                - (
                    d * math.cos(th)
                    - q * math.sin(th)
                    + d3 * math.cos(3 * th)
                    - q3 * math.sin(3 * th)
                )
            ),
        )
    invalid = ~m
    sel_same = selected == r
    i_worst = int(np.argmax(error))
    # Explicitly reject invalid source cells: evaluate only finite map domain.
    return dict(
        total_nodes=int(m.size),
        feasible_nodes=int(m.sum()),
        invalid_nodes=int(invalid.sum()),
        source_regions={str(j): int((r == j).sum()) for j in range(8)},
        coeff_arrays_compared=len(a),
        selector_mismatch=int((selected != r).sum()),
        same_region_nodes=int(sel_same.sum()),
        same_region_error_over_point1_A=int(np.sum(sel_same & (error > 0.1))),
        worst_lookup_node=dict(
            omega_rad_s=float(w[i_worst]),
            torque_Nm=float(t[i_worst]),
            source_region=int(r[i_worst]),
            generated_region=int(selected[i_worst]),
            requested_dq_component_max_A=float(np.max(np.abs(out[i_worst]))),
        ),
        exact_fit_map_binding_confirmed=False,
        max_torque_residual_Nm=float(np.max(abs(torque - t))),
        lookup_component_max_error_A=float(np.max(error)),
        lookup_nodes_over_point1_A=int((error > 0.1).sum()),
        lookup_rmse_A=float(np.sqrt(np.mean((out - truth) ** 2))),
        oracle_region_component_max_error_A=float(np.max(oracle_error)),
        oracle_region_nodes_over_point1_A=int((oracle_error > 0.1).sum()),
        minimum_abs_denominator=min(den, den2),
        lookup_torque_max_residual_Nm=float(np.max(abs(out @ (2 * ipm.b) - t))),
        sampled_nodes=len(ix),
        sampled_mI_residual_A=float(np.max(abs(pi - g.mI[m][ix]))),
        sampled_mU_residual_V=float(np.max(abs(pv - g.mU[m][ix]))),
        sampled_mU13_residual_V=float(np.max(abs(pv0 - g.mU13[m][ix]))),
        dense_source_current_peak_excess_A=float(max(0, np.max(di) - 30)),
        dense_source_voltage_peak_excess_V=float(max(0, np.max(dv) - 13)),
        lookup_dense_over_current=int((ap > 30.001).sum()),
        lookup_dense_over_voltage=int((av > 13.001).sum()),
        lookup_dense_current_max_A=float(np.max(ap)),
        lookup_dense_voltage_max_V=float(np.max(av)),
        compiler_probes=1000,
        compiler_max_abs=err,
        compiler_sha=document_hash(model.description),
        source_ZSC=True,
    )


def waveform_metrics(root):
    import numpy as np
    from scipy.io import loadmat
    from scipy.optimize import minimize_scalar

    result = {}
    for ch, unit in ((7, "V"), (8, "A")):
        a = loadmat(root / f"Tek000_ch{ch}.mat", squeeze_me=True)
        y, t = a["data"], a["time"]
        if (
            a["waveformSource"] != f"CH{ch}"
            or a["verticalUnits"] != unit
            or a["horizontalUnits"] != "s"
            or a["sampleInterval"] != 2e-7
            or y.shape != (1500000,)
            or t.shape != y.shape
            or not np.all(np.isfinite(y))
            or not np.allclose(np.diff(t), 2e-7, atol=1e-14)
        ):
            raise ValueError("wrong original scope signal identity")
        z = y - y.mean()
        spec = np.abs(np.fft.rfft(z * np.hanning(len(y))))
        k = int(np.argmax(spec[1:1000]) + 1)
        f0 = k / (len(y) * 2e-7)
        # Independent continuous-frequency fit on decimated record, no interpolation.
        ts, ys = t[::100], z[::100]

        def design(tt, f):
            return np.column_stack(
                (
                    np.ones(len(tt)),
                    np.cos(2 * np.pi * f * tt),
                    np.sin(2 * np.pi * f * tt),
                    np.cos(6 * np.pi * f * tt),
                    np.sin(6 * np.pi * f * tt),
                )
            )

        def loss(f, ts=ts, ys=ys):
            A = design(ts, f)
            return np.mean((A @ np.linalg.lstsq(A, ys, rcond=None)[0] - ys) ** 2)

        f = float(minimize_scalar(loss, bounds=(f0 - 3.34, f0 + 3.34), method="bounded").x)
        A = design(t, f)
        coef = np.linalg.lstsq(A, y, rcond=None)[0]
        result[str(ch)] = dict(
            unit=unit,
            samples=len(y),
            sample_period_s=2e-7,
            mean=float(y.mean()),
            rms=float(np.sqrt(np.mean(y * y))),
            peak=float(np.max(abs(y))),
            fundamental_hz=f,
            fft_bin_hz=f0,
            first_peak=float(np.linalg.norm(coef[1:3])),
            third_peak=float(np.linalg.norm(coef[3:])),
            residual_rms=float(np.sqrt(np.mean((A @ coef - y) ** 2))),
        )
    return result


def run(root):
    source_identity(root)
    return dict(
        doi=DOI,
        dataset=DATASET,
        source_index=SOURCE_INDEX,
        repository=REPO,
        commit=COMMIT,
        final_pdf_bytes_sha=None,
        asset_sha256={n: v[1] for n, v in PINS.items()},
        archive=ARCHIVE,
        scope_waveform=waveform_metrics(root),
        map=map_metrics(root),
        scope_point_identity_confirmed=False,
        ch7_voltage_scale_confirmed=False,
        scope_control_clock_confirmed=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.source_root.resolve()), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
