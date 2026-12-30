"""Liu 2024 exact author thermal data and notebook LPTN/normalization audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/TPEL.2024.3409388"
REPO = "https://github.com/Zirui24/lptn_informed_LSTM"
COMMIT = "98e4566b5fb7c70499996fda18dd73179ec16509"
PINS = {
    "LICENSE": (
        "LICENSE",
        1066,
        "df292e56b363f021af6ead286a8f694a69c8032a2f0188106bb1a76143b95106",
        "b28e6fdf0a90f9794b2647bcb9369614564464aa",
    ),
    "README.md": (
        "README.md",
        4194,
        "e080d0a80a265c65b1ac21c8493696d8012673efb841731af9a4a5882df53025",
        "1b8ae8a2e44f66de048172bbbda5a54992d8f426",
    ),
    "lptn_informed_LSTM.ipynb": (
        "python_LPTN_informed_LSTM/lptn_informed_LSTM.ipynb",
        1654091,
        "e08b8dcce382f678807a813ad02f6427d2a09ce2e7ecb5683a5aad35f1a9f67c",
        "cfb5c1c84409e075c1983e8309acb66e47e52d28",
    ),
    "temperature.csv": (
        "dataset/temperature.csv",
        23720532,
        "905c61f124e69d02dba0d35918f6542126f34ef35b11837d1c9d16b7f25a494c",
        "b3176f7f4d5fb0d3ee47b69571a21db1b4952b6c",
    ),
    "id_0.csv": (
        "dataset/id_0.csv",
        1442832,
        "ac80fb2268949165199c4b9f5d550322c1abdae235c70c4ba5ec89e1efb9f508",
        "d61e4411b3d7a9660d860ac5b6c776b174382a7a",
    ),
    "id_1.csv": (
        "dataset/id_1.csv",
        205237,
        "1e935c5cd9d82e5d2113c2caa2316cc221542b39b36e6296846d92bb9199fbca",
        "3ba17928f61f7e3d276632319b96d4b8949dd8d9",
    ),
    "id_2.csv": (
        "dataset/id_2.csv",
        1624776,
        "ecd51af34724048db89fbd53167ee530ade322d965f106806f940f6e6aa85e05",
        "4bf51459dafd45093fed642646d90a69580e9bd0",
    ),
    "id_3.csv": (
        "dataset/id_3.csv",
        1045282,
        "3e0600a7698f506f3c888561682db631d8c3419bc02ddd77d04b49fe410a0ffd",
        "db574cf13a45626adcce62471236b0a8813c68f8",
    ),
    "id_4.csv": (
        "dataset/id_4.csv",
        1325219,
        "193881116fff5686e854072c02809c9b83ee950f04dacc2f886171ac70a397ee",
        "43f6f7521fcc2817df6d8c281949ff9e2e82c1ea",
    ),
    "id_5.csv": (
        "dataset/id_5.csv",
        1447796,
        "c2a0c14c54a9d134bc974245bb6bb105bfe7768b0894b7fc879b85c941616da9",
        "1fcbc369f0bb5fe1a313b26ac207d43d87a6d126",
    ),
    "id_6.csv": (
        "dataset/id_6.csv",
        889993,
        "b0c4f6abb5ef188b34654decf4bb1f54de565c3c01466d7268b9096137e805ae",
        "1b4b96e64723ec4b18c0a0626a50f81c0394d736",
    ),
    "id_7.csv": (
        "dataset/id_7.csv",
        1078869,
        "cbe354e4f6a878529c4106b0522fec5bf64c00c02f27b9365ee42a734cf68951",
        "a252e5567759bfaff678166d0b8fbebfc9bafb38",
    ),
    "id_8.csv": (
        "dataset/id_8.csv",
        620765,
        "9625553ef2b8cf5acb5591c0c1d7a5c366853e64cb15e13bbeee28a78a0021be",
        "8661b2bd867d22cfe284744d00adfbcb44a3db45",
    ),
    "id_9.csv": (
        "dataset/id_9.csv",
        491397,
        "687d09158b10858b0f36b574e537329b3ed52f299a5d46a179c0805433e986b9",
        "053c304b7efedc4fe59d00b9607251edc0fbe1fd",
    ),
    "id_10.csv": (
        "dataset/id_10.csv",
        229217,
        "4c31edb82d93ea5aeeeceaab3ec8d51e9c6c3037abf73cf53b8c6d97ac178369",
        "138d795e43a9de2de16795c43ecc8d550a28a19d",
    ),
    "id_11.csv": (
        "dataset/id_11.csv",
        837412,
        "a0157d3b0f26d0a89be237fb23091a3eb49a4f1775208c1a9479186a48e1c939",
        "359089c202bb55a42a92d5de4e397f333f50f0a8",
    ),
    "id_12.csv": (
        "dataset/id_12.csv",
        683779,
        "804e0a67796141a79fae0c338909091b9a380fef8d9fc331353dc330e1a0b347",
        "4c9401cdaac7511c3f306752fa76b6fd6318c33a",
    ),
    "id_13.csv": (
        "dataset/id_13.csv",
        847227,
        "ebc8942e8b0c3cb71d846853b336157dda05cc61b4d50c5d217eff6952886253",
        "bcff2a5dd60d1e099a72e47fb8ba5332bceb4b73",
    ),
    "id_14.csv": (
        "dataset/id_14.csv",
        1936983,
        "800cd2d628fc757ddde0719b34a147af2ba4ab63c8945c74ee294b0517972ad9",
        "8dc0db7afff363a0f774f25319bd39f5baffb84b",
    ),
    "id_15.csv": (
        "dataset/id_15.csv",
        687532,
        "c7e023498cf8882880fa6288fe2f12d4aedf0f1b27e91064a5eeffcbcb1a6908",
        "7b62fe05de1fc531529e4bcb7c84d1c822d34955",
    ),
}

HEADER = (
    "water_outlet",
    "bearing",
    "ambient",
    "rotor",
    "endwind_1",
    "endwind_2",
    "slotside",
    "slotopen",
    "activewind_1",
    "slotbottom",
    "activewind_2",
    "outer_yoke",
    "endcap",
    "Torque",
    "IdRef",
    "IdFbk",
    "IqRef",
    "IqFbk",
    "speed",
    "Ud",
    "Uq",
    "Pele_PI",
)
EXTRA = ("id", "active_wind", "stator", "active_wind_est", "stator_est", "rotor_est")
TARGETS = (
    "bearing",
    "rotor",
    "active_wind",
    "endwind",
    "slotside",
    "slotopen",
    "slotbottom",
    "outer_yoke",
    "endcap",
    "stator",
)
INPUTS = (
    "is",
    "us",
    "speed",
    "active_wind_est",
    "stator_est",
    "rotor_est",
    "water_outlet",
    "ambient",
)
TEST = (6, 15)
EXCLUDED = (14,)
TRAIN = tuple(x for x in range(16) if x not in TEST + EXCLUDED)
CAP = (3716.15, 5616.32, 5329.69)
GW = 1 / 0.01375
GC = 1 / 0.01879
TEXT = (
    "Exact Liu author notebook cell 4 third-order thermal network, explicit Euler dt=1s. "
    "Internal winding-stator and stator-rotor links reciprocal, coolant on stator "
    "and ambient on rotor; current reference magnitude and speed determine losses and convection. "
    "Node states are temperatures in Celsius; differences in K; current and speed external losses."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(root):
    root = Path(root).absolute()
    if root.resolve() != root:
        raise ValueError("linked Liu LPTN source root")
    for name, (_, size, h, git) in PINS.items():
        p = root / name
        if p.is_symlink() or not p.is_file() or p.stat().st_size != size:
            raise ValueError(f"wrong Liu LPTN source identity: {name}")
        b = p.read_bytes()
        if sha(b) != h or hashlib.sha1(f"blob {size}\0".encode() + b).hexdigest() != git:
            raise ValueError(f"wrong Liu LPTN source identity: {name}")
    # Static source assertions; never execute notebook cells.
    d = json.loads((root / "lptn_informed_LSTM.ipynb").read_bytes())
    fragments = {
        4: (
            "tsim = 1",
            "G_s2r0 = 1/0.5769",
            "data['IqRef'].iloc[i]**2",
            "T_hat += dot_T_hat * tsim",
            "alpha_s2r * f",
        ),
        7: ('df["IdRef"]**2 + df["IdRef"]**2', "fillna(method='ffill'"),
        8: ("test_profiles = [6,15]", "test_profiles + [14]"),
        9: (
            "global_min_inputs = df_norm[inputs_cols].min()",
            "global_max_target = df_norm[target_cols].max()",
        ),
        10: (
            "output[i, :seq_len, 1] = output[i, :seq_len, 1] + x[i, :seq_len, 5]",
            "output[i, :seq_len, 2] = output[i, :seq_len, 2] + x[i, :seq_len, 3]",
            "output[i, :seq_len, 9] = output[i, :seq_len, 9] + x[i, :seq_len, 4]",
        ),
    }
    for i, strings in fragments.items():
        s = "".join(d["cells"][i]["source"])
        if any(x not in s for x in strings):
            raise ValueError("wrong Liu LPTN notebook semantics")


def read(path, header):
    import numpy as np

    with path.open("r") as f:
        if tuple(f.readline().strip().split(",")) != header:
            raise ValueError("wrong Liu LPTN CSV header")
    a = np.loadtxt(path, delimiter=",", skiprows=1)
    if a.ndim != 2 or a.shape[1] != len(header) or not np.all(np.isfinite(a)):
        raise ValueError("invalid Liu LPTN data")
    return a


def compile_step():
    h = sha(TEXT.encode())
    a = dict(page=1, start=0, end=len(TEXT), sha256=h)
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=h,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    # OEAL scalar compiler has no K base unit; numeric thermal temperature differences
    # are explicitly represented dimensionless at this arithmetic verification boundary.
    params = dict(
        cw=("A*V*s", CAP[0]),
        cs=("A*V*s", CAP[1]),
        cr=("A*V*s", CAP[2]),
        gw=("A*V", GW),
        gc=("A*V", GC),
        dt=("s", 1.0),
    )
    eq = (
        ("wn", "w+dt*(gw*(s-w)+pw)/cw"),
        ("sn", "s+dt*(gw*(w-s)+gsr*(r-s)+gc*(cool-s)+ps)/cs"),
        ("rn", "r+dt*(gsr*(s-r)+gra*(amb-r)+pr)/cr"),
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="liu-exact-notebook-lptn-euler",
            period_s=1.0,
            source_sha256=h,
            assumptions=[
                "Temperature numeric K differences dimensionless at compiler boundary; "
                "W and J units checked, "
                "verified separately by reciprocal heat-link balance."
            ],
            inputs={
                k: ("1" if k in ("w", "s", "r", "cool", "amb") else "A*V")
                for k in ("w", "s", "r", "pw", "ps", "pr", "gsr", "gra", "cool", "amb")
            },
            parameters={k: dict(unit=u, value=v) for k, (u, v) in params.items()},
            states={},
            equations=[dict(name=n, expr=e, unit="1", anchor=a) for n, e in eq],
            outputs={n: n for n, _ in eq},
            updates={},
        ),
        src,
    )


def source_terms(T, q, f, cool, amb, mode):
    """Independent scalar source law; speed f normalized by 4000 exactly as code."""
    is_ = q / 370
    pw = (
        is_**2
        * 370
        * 370
        * 1.5
        * 0.00467
        * (1 + 0.0039 * (T[0] - 20))
        * (1 + 0.02174 * f + 0.38740 * f * f)
    )
    pres = 4.656e-6 * is_ + 247.8 * f + 1151.47 * is_ * f
    alpha = min(1, max(0, 0.8910 + 0.0231 * is_ - 0.0397 * f - 0.009 * is_ * f))
    ps = pres * alpha
    pr = pres * (1 - alpha)
    s = 4000 * f if mode == "speed_exponent_raw" else f
    gsr = 1 / (0.5769 * math.exp((-0.7913 / 4000) * s) + 0.007967)
    gra = 1 / (5.0 * math.exp((-0.3128 / 4000) * s) + 0.0117)
    if min(pw, ps, pr, gsr, gra) < 0:
        raise ValueError("outside measured positive thermal source domain")
    w, st, r = T
    return pw, ps, pr, gsr, gra


def thermal_replay(data, mode="source", compiled=None):
    import numpy as np

    j = HEADER.index
    truth = np.column_stack(
        (
            (data[:, j("activewind_1")] + data[:, j("activewind_2")]) / 2,
            (data[:, j("slotbottom")] + data[:, j("outer_yoke")]) / 2,
            data[:, j("rotor")],
        )
    )
    x = np.empty_like(truth)
    x[0] = truth[0]
    iref = np.hypot(data[:, j("IdRef")], data[:, j("IqRef")])
    if mode == "duplicate_d":
        iref = np.sqrt(2) * abs(data[:, j("IdRef")])
    elif mode == "feedback":
        iref = np.hypot(data[:, j("IdFbk")], data[:, j("IqFbk")])
    elif mode not in ("source", "speed_exponent_raw"):
        raise ValueError("unknown thermal branch")
    energy = 0.0
    probes = 0
    cmp = 0.0
    ci = np.array(CAP)
    for k in range(1, len(x)):
        w, s, r = x[k - 1]
        cool, amb = data[k, [j("water_outlet"), j("ambient")]]
        f = float(data[k, j("speed")] / 4000)
        pw, ps, pr, gsr, gra = source_terms((w, s, r), float(iref[k]), f, cool, amb, mode)
        heat = np.array(
            [
                GW * (s - w) + pw,
                GW * (w - s) + gsr * (r - s) + GC * (cool - s) + ps,
                gsr * (s - r) + gra * (amb - r) + pr,
            ]
        )
        x[k] = x[k - 1] + heat / ci
        energy = max(
            energy, abs(float(sum(heat)) - (pw + ps + pr + GC * (cool - s) + gra * (amb - r)))
        )
        if compiled is not None and k % max(1, len(x) // 80) == 0:
            got = compiled.step(
                {
                    k: float(v)
                    for k, v in dict(
                        w=w, s=s, r=r, pw=pw, ps=ps, pr=pr, gsr=gsr, gra=gra, cool=cool, amb=amb
                    ).items()
                }
            )["outputs"]
            cmp = max(cmp, max(abs(got[n] - x[k, i]) for i, n in enumerate(("wn", "sn", "rn"))))
            probes += 1
    return (
        truth,
        x,
        dict(
            rmse=np.sqrt(np.mean((x - truth) ** 2, axis=0)).tolist(),
            max_error=np.max(abs(x - truth), axis=0).tolist(),
            energy_balance_max_W=float(energy),
            compiler_probes=probes,
            compiler_max_abs_C=float(cmp),
        ),
    )


def scaling(data):
    import numpy as np

    # temperature.csv layout after blank index removed.
    j = (HEADER + EXTRA).index
    trigger = np.array([int(x) in TRAIN for x in data[:, j("id")]])
    is_test = np.isin(data[:, j("id")], TEST)
    is_excluded = np.isin(data[:, j("id")], EXCLUDED)
    true_i = np.hypot(data[:, j("IdRef")], data[:, j("IqRef")])
    bad_i = np.sqrt(2) * abs(data[:, j("IdRef")])
    cols = {n: data[:, j(n)] for n in set(INPUTS + TARGETS) - {"is", "us", "endwind"}}
    cols["is"] = bad_i
    cols["us"] = np.hypot(data[:, j("Ud")], data[:, j("Uq")])
    cols["endwind"] = (data[:, j("endwind_1")] + data[:, j("endwind_2")]) / 2
    # Prefix input/target scaler names preserve separate physical values even when names overlap.
    splits = {}
    for role, names in (("input", INPUTS), ("target", TARGETS)):
        for n in names:
            x = cols[n]
            a, b = float(min(x)), float(max(x))
            c, d = float(min(x[trigger])), float(max(x[trigger]))
            splits[role + ":" + n] = dict(
                global_min=a,
                global_max=b,
                train_min=c,
                train_max=d,
                outside_train=int(sum((x[~trigger] < c) | (x[~trigger] > d))),
                test_outside_train=int(sum((x[is_test] < c) | (x[is_test] > d))),
                excluded_outside_train=int(sum((x[is_excluded] < c) | (x[is_excluded] > d))),
            )
    res = {}
    for t, i in (
        ("rotor", "rotor_est"),
        ("active_wind", "active_wind_est"),
        ("stator", "stator_est"),
    ):
        tar = splits["target:" + t]
        inp = splits["input:" + i]
        # Decoder of adding normalized estimate directly into independently normalized target.
        gain = (tar["global_max"] - tar["global_min"]) / (inp["global_max"] - inp["global_min"])
        bias = tar["global_min"] - gain * inp["global_min"]
        z = cols[i]
        test = np.isin(data[:, j("id")], TEST)
        err = (gain * z + bias) - z
        res[t] = dict(
            gain=gain,
            bias_C=bias,
            heldout_rms_C=float(np.sqrt(np.mean(err[test] ** 2))),
            heldout_max_abs_C=float(max(abs(err[test]))),
        )
    return dict(
        wrong_current_rms_A=float(np.sqrt(np.mean((bad_i - true_i) ** 2))),
        wrong_current_max_abs_A=float(max(abs(bad_i - true_i))),
        pure_q_low_d_count=int(
            sum((abs(data[:, j("IdRef")]) < 1) & (abs(data[:, j("IqRef")]) > 20))
        ),
        scalers=splits,
        test_changed_train_scalers=sum(x["test_outside_train"] > 0 for x in splits.values()),
        excluded_changed_train_scalers=sum(
            x["excluded_outside_train"] > 0 for x in splits.values()
        ),
        changed_global_scalers=sum(
            x["global_min"] != x["train_min"] or x["global_max"] != x["train_max"]
            for x in splits.values()
        ),
        skip_zero_residual_scaling=res,
    )


def run(root):
    source_identity(root)
    import numpy as np

    all_saved = read(root / "temperature.csv", ("",) + HEADER + EXTRA)
    saved = all_saved[:, 1:]
    compiled = compile_step()
    rows = []
    for i in range(16):
        a = read(root / f"id_{i}.csv", HEADER)
        b = saved[saved[:, len(HEADER)] == i]
        if len(a) != len(b) or np.max(abs(a - b[:, : len(HEADER)])) > 1e-9:
            raise ValueError("raw profile and saved record identity mismatch")
        truth, x, d = thermal_replay(a, compiled=compiled)
        src = b[:, -3:]
        d.update(
            saved_max_abs_C=float(np.max(abs(x - src))),
            saved_truth_rmse_C=np.sqrt(np.mean((src - truth) ** 2, axis=0)).tolist(),
        )
        branches = {}
        for mode in ("duplicate_d", "feedback", "speed_exponent_raw"):
            _, y, rr = thermal_replay(a, mode)
            branches[mode] = dict(rmse=rr["rmse"], max_vs_source_C=float(np.max(abs(y - x))))
        rows.append(dict(profile=i, rows=len(a), source=d, branches=branches))
    return dict(
        doi=DOI,
        repo=REPO,
        commit=COMMIT,
        source_sha256={k: v[2] for k, v in PINS.items()},
        samples=len(saved),
        train_profiles=TRAIN,
        test_profiles=TEST,
        excluded_profiles=EXCLUDED,
        source_period_assumed_s=1,
        source_clock_timestamp_available=False,
        source_vor_bytes_recovered=False,
        source_lstm_weights_recovered=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
        compiler_sha=document_hash(compiled.description),
        rows=rows,
        scaling=scaling(saved),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.root), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
