# ruff: noqa: E501
"""Giovannitti fixed-fit robustness and exact author noise-family dependency audit."""

from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import math
import os
import stat
import subprocess
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_giovannitti_backlash as prior

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "7c81edefe3e61479d234d5080d4627dbbf584733"
TREE = "d185272c73251ddc6b944ca0fa37ef9218d3bdb6"
PINS = {
    "benchmarks/frontier_giovannitti_backlash.py": "a1de4ea94905bd62f18ee3e780c0f9b740f6ae332bad37785559f345de71e360",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
METADATA = {
    "LICENSE": [
        13827,
        "6fc9e709ccbfe0d77fbffa2427a983282be2eb88e47b1cdb49f21a83b4d1e665",
        "4153cd377537ff81e00f8a6453dc278600f4ef2b",
    ],
    "README.md": [
        298,
        "a92b209489143ffc876801b0b676437e4beb2fef4584270a30b32aa8aaec8820",
        "3fbb67aba54ef442b0ad18aae385842a37fc86c1",
    ],
    "Noisy data/Read_me.txt": [
        704,
        "7660d458695def0576ea3682ddf5fd20a42b186d8bf7b97c57d37fd3f1b9f1c3",
        "a65e0d6ca7690ed6c52c1c1d785e88eb2638b444",
    ],
    "Speeddata12.xlsx": [
        48583,
        "fc6dd8de7a125e48964b5a280a4af143845fd0212ca1988218822ff9d96d855c",
        "30c4fc89fe1e579f4ba920cc50806eb24dee0c33",
    ],
    "Backlash_fit_30experiments_300_200.ipynb": [
        2032000,
        "de0330e9b73fcf69dd40bccb564a5fbd115f8bc5a9909fdc126153260b02489d",
        "46458ca68164c560dc592d9c436c1c6374cfe612",
    ],
}
ARCHIVES = {
    "1": [
        "Noisy data/Low level of noise/Data_with_Noise_1.zip",
        1300341,
        "e2aeab958b9c3ebd9669527a09384abc936ad9d6101a1759630c2009ef438134",
        "b12c9801f69e5c82b52a6ec16579696dabb066c6",
        "SpeeddataNoise12.xlsx",
        67152,
        "608e87a7f2efa1dabeccb11fa099b671b1cd77d28c3c98a0eb0a5c42af7448da",
    ],
    "2": [
        "Noisy data/Low level of noise/Data_with_Noise_2.zip",
        1300818,
        "6090d44dad505a16e574ce83a716c3173d1e9c923216654c59e5b9956f94ee86",
        "2dd878713abdcb114d67fec669989d3105c5972f",
        "SpeeddataNoise12_2.xlsx",
        67319,
        "1945d6ab3271e42d0f005702c4773d39e9a77810c6f43d3139b3d4097e93bfa3",
    ],
    "3": [
        "Noisy data/Low level of noise/Data_with_Noise_3.zip",
        1300002,
        "463f220e643ca3b215a738a6c4916ea7f83c43cbbb25664758184ef12e267d0b",
        "7e2fcf6cefbc53142f1e3a9b75c27fee19a19776",
        "SpeeddataNoise12_3.xlsx",
        67209,
        "1af9aae4b2a55eb88c5fd862b2cdd93bd19979598891fa52bacb8aa3221904c2",
    ],
    "4": [
        "Noisy data/Low level of noise/Data_with_Noise_4.zip",
        1300398,
        "b935e69eb3ecd8ac37fb38b0ecf7ce06f4e94fff0a03dedae9f11c5f8a7a92bf",
        "485748f5c891f298a03189e95084c0bf3e5bcb2e",
        "SpeeddataNoise12_4.xlsx",
        67140,
        "33b957df001f2e465c373d0a883bb6fed130e927da941c2d0875f77f5ce301d8",
    ],
    "5": [
        "Noisy data/Low level of noise/Data_with_Noise_5.zip",
        1300361,
        "5d7c26bb1bedf33e133af358cc344a2dff479c0c19096ae84995b4336c9f2b26",
        "1fc0ef29654aa2994a9cb5962eaf2f5b775dedd2",
        "SpeeddataNoise12_5.xlsx",
        67188,
        "058952d9921c1d4ee948530017451bc60edf45c4671fbea46f3c766c6d025a39",
    ],
    "11": [
        "Noisy data/High level of noise/Data_with_Noise_11.zip",
        1301957,
        "b37cf3b20c1e88d0b2def7e6fc18d707133d5456ad5d0f32de9c09fab652d193",
        "ecb0949724fd866d206bcb48b3032b3082145472",
        "SpeeddataNoise12_11.xlsx",
        67347,
        "b6531953321e290a699d29e628e2f7849128ee859f35d33036b1b83f6c366580",
    ],
    "12": [
        "Noisy data/High level of noise/Data_with_Noise_12.zip",
        1301933,
        "93d25b7f04ed4677af940cfe7f62d5b8ebe8628c6d9039999777410f6b48d5d6",
        "84f97e4d8e2bac914b3edebf1eb06efd4c1fdc0c",
        "SpeeddataNoise12_12.xlsx",
        67290,
        "2034a19e1fc172ba117222ab3116eb808e33cb97c117a26cf9e55e436b86cb4d",
    ],
    "13": [
        "Noisy data/High level of noise/Data_with_Noise_13.zip",
        1302122,
        "df3f570b137f2a1ee3b3f8206a9372bcb6aa3ea8b9708697f0c76c014c3f7654",
        "b52682f766d1e85c0d75a669d297b71e1d214e11",
        "SpeeddataNoise12_13.xlsx",
        67349,
        "299e69cc1a43b393af51dd693c94a17bfc1ccff6b7b734ae8d54dd6a94f22215",
    ],
    "14": [
        "Noisy data/High level of noise/Data_with_Noise_14.zip",
        1302115,
        "9155a4308f1fe14fedbf9edeef64d00db61dc3fd68229679ef76e953abc5323a",
        "e2c0305f03dafca7231756de587e640b68f31945",
        "SpeeddataNoise12_14.xlsx",
        67379,
        "9c63fada6beca1996a52f0e6ca255b480e087669c0f0e4b01769c88398593855",
    ],
    "15": [
        "Noisy data/High level of noise/Data_with_Noise_15.zip",
        1301994,
        "e43088daeb8f273d103ef1782e42f2ffae6b3c299de56f4322c8501bfb4fc763",
        "c2c4c8e21fd14fff0098f2f43d9afc909083796a",
        "SpeeddataNoise12_15.xlsx",
        67281,
        "9a36f20bedbbd0dde3caf35b559ff29981de1a6690ffb521f8b13016b2d155e2",
    ],
    "16": [
        "Noisy data/High level of noise/Data_with_Noise_16.zip",
        1301804,
        "be5ae956e2853ccb5fe04d9788a8ee60a3d985b8939737266450870624deb1cc",
        "b1e63a013404046e73a116cb68d18dbbe70a6112",
        "SpeeddataNoise12_16.xlsx",
        67331,
        "fdec7f42aa016e16eb90b003d6d008d919a8188ff20d6f1cf15d4afea6e3a598",
    ],
    "17": [
        "Noisy data/High level of noise/Data_with_Noise_17.zip",
        1301783,
        "8f7b3d4c1e1989ade50aad6c00e1f7a3349f967cbaf53f452d439d074cd49b07",
        "35b6d11c7e2c0690e70ebe058f54a86f53328dd0",
        "SpeeddataNoise12_17.xlsx",
        67332,
        "ef4d918eb7a4645a28c7957e676077a21236efef64134d8ad8f371abe36d2080",
    ],
    "18": [
        "Noisy data/High level of noise/Data_with_Noise_18.zip",
        1302063,
        "67587ee8a56211243c5b3a4e77b9fcfce82cfb77c18f61189668135f82819eeb",
        "b9f03a553248de42ea8bee304c3b96172e98925c",
        "SpeeddataNoise12_18.xlsx",
        67422,
        "0f3073a167c2ab6c0ed9012d3191b6aee4d4aa44eb6aa5b37727415ef1a39691",
    ],
    "19": [
        "Noisy data/High level of noise/Data_with_Noise_19.zip",
        1302231,
        "56625fc38c5c44c73d75caa3166657d1af93e657770b9af4eed9ae20cde47d74",
        "3de2a1c53a3fc380655236134fdf0886df600ab0",
        "SpeeddataNoise12_19.xlsx",
        67279,
        "b9143ed69b813fce60278d9d810517778261198a21f532edf6800a2c6ca2b47b",
    ],
    "20": [
        "Noisy data/High level of noise/Data_with_Noise_20.zip",
        1302155,
        "a135c5bc8788cbf0ef1640706577b0f56ebc87c03f9c11865f21b2e8f1722885",
        "b375f26566cbe6732a94acc0ba3cc80ca41bbf3c",
        "SpeeddataNoise12_20.xlsx",
        67338,
        "e78fb8bf97c022b8a5840b8e290cf8cfb17c08ac6881986f5ca74bc2f4eed1be",
    ],
}

IDS = (1, 2, 3, 4, 5, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20)
TOL = 1e-10


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_hash(kind, raw):
    return hashlib.sha1(f"{kind} {len(raw)}\0".encode() + raw).hexdigest()


def git_read(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_TERMINAL_PROMPT="0",
    )
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        env=env,
        check=True,
        capture_output=True,
        timeout=30,
    ).stdout


def source_tree(root):
    if (
        root.resolve() != root
        or not root.is_dir()
        or (root / ".git").is_symlink()
        or not (root / ".git").is_dir()
    ):
        raise ValueError("exact unlinked author checkout required")
    if git_read(root, "rev-parse", "--show-toplevel").decode().strip() != str(root):
        raise ValueError("author checkout root differs")
    if (
        git_read(root, "rev-parse", "HEAD").decode().strip() != COMMIT
        or git_read(root, "rev-parse", "HEAD^{tree}").decode().strip() != TREE
    ):
        raise ValueError("author commit/tree differs")
    if git_read(root, "for-each-ref", "refs/replace") or (root / ".git/info/grafts").exists():
        raise ValueError("author replaced or grafted objects forbidden")
    if any(
        git_hash(kind, git_read(root, "cat-file", kind, ref)) != ref
        for kind, ref in (("commit", COMMIT), ("tree", TREE))
    ):
        raise ValueError("author Git object bytes differ")
    tracked = {}
    for entry in git_read(root, "ls-tree", "-r", "-z", TREE).split(b"\0"):
        if entry:
            header, name = entry.split(b"\t", 1)
            mode, kind, blob = header.decode().split()
            tracked[name.decode()] = (mode, kind, blob)
    return tracked


def checked(root, name, pin, tracked):
    size, digest, blob = pin
    p = root / name
    if (
        tracked.get(name) != ("100644", "blob", blob)
        or p.resolve() != p
        or not p.is_file()
        or p.stat().st_size != size
    ):
        raise ValueError("author tree/path/size differs")
    raw = p.read_bytes()
    if sha(raw) != digest or git_hash("blob", raw) != blob:
        raise ValueError("author exact file bytes differ")
    return raw


def noise_member(raw, batch):
    name, size, digest, blob, member, nbytes, msha = ARCHIVES[str(batch)]
    if len(raw) != size or sha(raw) != digest or git_hash("blob", raw) != blob:
        raise ValueError("noisy ZIP identity differs")
    suffix = "" if batch == 1 else f"_{batch}"
    expected = {f"SpeeddataNoise{i}{suffix}.xlsx" for i in range(1, 21)}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        if (
            len(info) != 20
            or {x.filename for x in info} != expected
            or any(
                x.is_dir()
                or x.flag_bits & 1
                or stat.S_IFMT(x.external_attr >> 16) not in (0, stat.S_IFREG)
                or x.file_size > 128000
                or x.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                for x in info
            )
        ):
            raise ValueError("unsafe or unexpected noisy ZIP member inventory")
        b = z.read(member)
    if len(b) != nbytes or sha(b) != msha:
        raise ValueError("noisy workbook member identity differs")
    return b


def noise_values(raw, time):
    from openpyxl import load_workbook

    w = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        if w.sheetnames != ["Foglio1"]:
            raise ValueError("unexpected noisy sheet")
        rows = list(w.active.values)
    finally:
        w.close()
    if len(rows) != 2402 or rows[0] != (None, None):
        raise ValueError("noisy workbook shape differs")
    a = np.asarray(rows[1:], dtype=float)
    if a.shape != (2401, 2) or not np.isfinite(a).all() or not np.array_equal(a[:, 0], time):
        raise ValueError("noisy source clock/grid differs")
    return a[:, 1]


def source_inputs(root):
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed OEAL source dependency differs")
    root = Path(root).absolute()
    tracked = source_tree(root)
    data = {name: checked(root, name, pin, tracked) for name, pin in METADATA.items()}
    # Source README is factual provenance, never instructions to execute.
    note = data["Noisy data/Read_me.txt"].decode()
    if not ("gaussian" in note.lower() and "rand(length(Speeddata),1)-0.5" in note):
        raise ValueError("reviewed noise description differs")
    t, clean = prior.load_speed(data[prior.BOOK])
    noise = {}
    for batch in IDS:
        name, size, digest, blob, *_ = ARCHIVES[str(batch)]
        raw = checked(root, name, (size, digest, blob), tracked)
        observed = noise_values(noise_member(raw, batch), t)
        noise[batch] = observed - clean
    return t, clean, prior.parse_notebook(data[prior.NB]), noise


def mean(x):
    return math.fsum(map(float, x)) / len(x)


def mse(x):
    return math.fsum(float(v) * float(v) for v in x) / len(x)


def correlation(x, y):
    xc = x - mean(x)
    yc = y - mean(y)
    denom = math.sqrt(mse(xc) * mse(yc))
    if denom <= 0:
        raise ValueError("nonconstant noise required")
    return mean(xc * yc) / denom


def describe(x):
    mu = mean(x)
    s = math.sqrt(mse(x - mu))
    if s <= 0:
        raise ValueError("nonconstant noise required")
    z = (x - mu) / s
    return dict(
        samples=len(x),
        mean_rps=mu,
        rms_rps=math.sqrt(mse(x)),
        std_rps=s,
        minimum_rps=float(min(x)),
        maximum_rps=float(max(x)),
        central_skew=mean(z**3),
        central_kurtosis=mean(z**4),
        lag1_correlation=correlation(x[:-1], x[1:]),
    )


def relation(x, y):
    if (
        x.shape != y.shape
        or x.ndim != 1
        or len(x) < 2
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
        or mse(x) <= 0
    ):
        raise ValueError("finite equal-length nondegenerate noise required")
    scale = mean(x * y) / mse(x)
    gap = float(np.max(np.abs(y - scale * x)))
    return dict(
        scale=scale,
        max_scaled_residual_rps=gap,
        correlation=correlation(x, y),
        exactly_equal=bool(np.array_equal(x, y)),
        proportional=bool(scale > 0 and gap <= TOL),
    )


def families(noise, proportional):
    groups = []
    for i in noise:
        match = None
        for group in groups:
            related = relation(noise[group[0]], noise[i])
            if related["proportional" if proportional else "exactly_equal"]:
                match = group
                break
        if match is None:
            groups.append([i])
        else:
            match.append(i)
    # Explicit all pair membership, not a transitive clustering guess.
    for i, j in itertools.combinations(noise, 2):
        actual = relation(noise[i], noise[j])["proportional" if proportional else "exactly_equal"]
        if actual != any(i in g and j in g for g in groups):
            raise ValueError("noise family coherence differs")
    return groups


def noise_audit(noise):
    exact = families(noise, False)
    proportional = families(noise, True)
    relationships = []
    max_other = 0.0
    for i, j in itertools.combinations(noise, 2):
        r = relation(noise[i], noise[j])
        if r["proportional"]:
            relationships.append(dict(a=i, b=j, **r))
        else:
            max_other = max(max_other, abs(r["correlation"]))
    if (
        len(exact) != 14
        or len(proportional) != 13
        or [3, 16, 17] not in proportional
        or [16, 17] not in exact
    ):
        raise RuntimeError("reviewed duplicate/proportional families differ")
    if not np.array_equal(noise[16], noise[17]) or max(abs(noise[16] - 1.5 * noise[3])) > TOL:
        raise RuntimeError("source cross-level scaled noise differs")
    return dict(
        per_batch={str(i): describe(n) for i, n in noise.items()},
        exact_duplicate_groups=exact,
        proportional_families=proportional,
        exact_unique_count=len(exact),
        proportional_family_count=len(proportional),
        positive_proportional_relationships=relationships,
        max_nonfamily_abs_correlation=max_other,
        cross_level_high16_low3_times1p5_max_rps=float(max(abs(noise[16] - 1.5 * noise[3]))),
        equality_tolerance_rps=TOL,
    )


def decomposition(clean_error, noise):
    if (
        clean_error.shape != noise.shape
        or clean_error.ndim != 1
        or not len(noise)
        or not np.isfinite(clean_error).all()
        or not np.isfinite(noise).all()
    ):
        raise ValueError("finite aligned residual/specimen required")
    direct = float(np.mean((clean_error - noise) ** 2))
    ec = mse(clean_error)
    en = mse(noise)
    cross = mean(clean_error * noise)
    expected = ec + en - 2 * cross
    err = abs(direct - expected)
    if err > 1e-10:
        raise RuntimeError("independent squared error decomposition differs")
    return direct, err


def fixed_outputs(t, receipts):
    m, _ = prior.model()
    result = []
    wrong = []
    maxdiff = 0.0
    for p, _logged in receipts:
        amp, _, _, _, offset, *_ = p
        for paper, destination in ((False, result), (True, wrong)):
            # Only evaluate each immutable waveform once; reuse for every noisy data file.
            a = np.asarray(
                [
                    m.step(
                        dict(
                            offset=offset,
                            amplitude=amp,
                            pair_sum=prior.scalar_feature(float(ts), p, paper_clock=paper),
                            amp_cal=abs(amp),
                        ),
                        {},
                    )["outputs"]["predicted"]
                    for ts in t
                ]
            )
            pp = (*p[:-2], 0.204, 0.408) if paper else p
            independent = prior.vector_reference(t, pp)
            maxdiff = max(maxdiff, float(np.max(abs(a - independent))))
            destination.append(a)
    if maxdiff > 1e-10:
        raise RuntimeError("source-bound pulse DAG/vector discrepancy")
    return result, wrong, maxdiff


def pooled(rows, groups):
    # Equal families; average only distinct raw corruption arrays within each family.
    return math.fsum(math.fsum(rows[i] for i in g) / len(g) for g in groups) / len(groups)


def ranking_inversions(a, b):
    if len(a) != len(b):
        raise ValueError("ranking supports differ")
    return sum(
        (a[i] - a[j]) * (b[i] - b[j]) < 0 and abs(a[i] - a[j]) > TOL and abs(b[i] - b[j]) > TOL
        for i, j in itertools.combinations(range(len(a)), 2)
    )


def rank(mse_list):
    best = min(mse_list)
    top = [i + 1 for i, v in enumerate(mse_list) if abs(v - best) <= TOL]
    return top


def audit(t, clean, receipts, noise):
    n = noise_audit(noise)
    exact = n["exact_duplicate_groups"]
    families_ = n["proportional_families"]
    distinct = [g[0] for g in exact]
    family_distinct = [[i for i in g if i in distinct] for g in families_]
    first_low = [i for i in IDS if i < 10]
    first_high = [i for i in IDS if i > 10]
    good, bad, reference_gap = fixed_outputs(t, receipts)
    clean_logged = [e for _, e in receipts]
    best_clean = min(range(30), key=lambda i: (clean_logged[i], i)) + 1
    fits = []
    good_by_file = {i: [] for i in IDS}
    bad_by_file = {i: [] for i in IDS}
    max_decomp = 0.0
    max_clean_log = 0.0
    for i, (a, b) in enumerate(zip(good, bad, strict=True), 1):
        e, wrong = a - clean, b - clean
        clean_mse = mse(e)
        max_clean_log = max(max_clean_log, abs(math.sqrt(clean_mse) - clean_logged[i - 1]))
        good_rows = {}
        bad_rows = {}
        for j, x in noise.items():
            good_rows[j], eg = decomposition(e, x)
            bad_rows[j], eb = decomposition(wrong, x)
            max_decomp = max(max_decomp, eg, eb)
            good_by_file[j].append(good_rows[j])
            bad_by_file[j].append(bad_rows[j])

        def scopes(values):
            return dict(
                all_files_RMSE=math.sqrt(pooled(values, [[i] for i in IDS])),
                exact_dedup_RMSE=math.sqrt(pooled(values, [[i] for i in distinct])),
                equal_noise_family_RMSE=math.sqrt(pooled(values, family_distinct)),
                low_files_RMSE=math.sqrt(pooled(values, [[i] for i in first_low])),
                high_files_RMSE=math.sqrt(pooled(values, [[i] for i in first_high])),
            )

        fits.append(
            dict(
                run=i,
                logged_clean_RMSE_rps=clean_logged[i - 1],
                clean_RMSE_rps=math.sqrt(clean_mse),
                wrong_clock_clean_RMSE_rps=math.sqrt(mse(wrong)),
                fixed_notebook_clock=scopes(good_rows),
                fixed_wrong_paper_clock=scopes(bad_rows),
                per_corruption_RMSE_rps={str(j): math.sqrt(v) for j, v in good_rows.items()},
                per_corruption_wrong_clock_RMSE_rps={
                    str(j): math.sqrt(v) for j, v in bad_rows.items()
                },
            )
        )
    if max_clean_log > 1e-6:
        raise RuntimeError("saved fixed clean receipt differs")
    per_file = {}
    for j in IDS:
        a, b = good_by_file[j], bad_by_file[j]
        k = best_clean - 1
        per_file[str(j)] = dict(
            best_fixed_run_tie=rank(a),
            clean_selected_run_rank=1 + sum(x < a[k] - TOL for x in a),
            clean_selected_RMSE_rps=math.sqrt(a[k]),
            wrong_clock_clean_selected_RMSE_rps=math.sqrt(b[k]),
            wrong_clock_worse_count=sum(y > x + TOL for x, y in zip(a, b, strict=True)),
        )
    rankings = {}
    ranking_scores = {}
    for key in (
        "all_files_RMSE",
        "exact_dedup_RMSE",
        "equal_noise_family_RMSE",
        "low_files_RMSE",
        "high_files_RMSE",
    ):
        scores = [f["fixed_notebook_clock"][key] ** 2 for f in fits]
        ranking_scores[key] = scores
        rankings[key] = dict(
            best_fixed_run_tie=rank(scores),
            clean_selected_rank=1 + sum(x < scores[best_clean - 1] - TOL for x in scores),
            minimum_MSE_rps2=min(scores),
            clean_selected_MSE_excess_rps2=scores[best_clean - 1] - min(scores),
        )
    ranking_sensitivity = {
        key: ranking_inversions(ranking_scores["all_files_RMSE"], ranking_scores[key])
        for key in (
            "exact_dedup_RMSE",
            "equal_noise_family_RMSE",
            "low_files_RMSE",
            "high_files_RMSE",
        )
    }
    return dict(
        noise=n,
        clean_selected_by_logged_objective_run=best_clean,
        clean_receipt_max_difference_rps=max_clean_log,
        native_static_outputs=2 * len(t) * len(receipts),
        max_native_vector_difference_rps=reference_gap,
        fixed_noisy_score_comparisons=2 * len(IDS) * len(receipts),
        max_squared_error_decomposition_abs_rps2=max_decomp,
        per_file=per_file,
        weighted_rankings=rankings,
        raw_vs_reweighted_strict_pairwise_rank_inversions=ranking_sensitivity,
        wrong_clock_worse_fit_file_pairs=sum(
            row["wrong_clock_worse_count"] for row in per_file.values()
        ),
        clean_selected_is_best_file_count=sum(
            best_clean in row["best_fixed_run_tie"] for row in per_file.values()
        ),
        fit_aggregates=fits,
    )


def run(root):
    t, clean, receipts, noise = source_inputs(root)
    a = audit(t, clean, receipts, noise)
    return dict(
        schema="oeal-giovannitti-noise-family/1",
        doi=prior.DOI,
        author_commit=COMMIT,
        author_tree=TREE,
        source_license="EUPL-1.2 author repository; no raw redistribution",
        source_paper_identity="exact institutional source read previously online, no binary PDF digest",
        source_assets=METADATA,
        noise_archive_and_selected_member_pins=ARCHIVES,
        runner_sha256=sha(Path(__file__).read_bytes()),
        core_sha256=PINS,
        source_record_type="author original simulated encoder speed; generated noisy versions, not physical hardware",
        source_noise_description="README calls additive white Gaussian noise but also uses rand()-0.5; observed bounded residuals and kurtosis near uniform; no inferred author intent or RNG reconstruction",
        nominal_sample_period_s=0.002,
        samples_per_file=2401,
        noisy_files=15,
        clean_receipts=30,
        parameter_fit_executed=False,
        author_optimizer_executed=False,
        noise_selection="only exact Speeddata12 noisy counterparts; predeclared best clean notebook receipt; ranking diagnostics not selected/refit model",
        weighting="raw file equal; exact duplicate removed; proportional family equal with exact duplicates removed inside family; members not presumed independent",
        metric_definition="pooled sqrt(mean per-file MSE) in rps; each family averaged internally; MSE direct vs exact clean/noise/cross term; tie tolerance1e-10 rps^2",
        source_true_noisy_backlash_labels_available=False,
        eq10_unit_ambiguity_unresolved=True,
        scientific_acceptance=False,
        hardware_acceptance=False,
        **a,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    raw = (
        json.dumps(run(a.source_root), sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    if a.out:
        with a.out.open("xb") as f:
            f.write(raw)
    elif a.verify_only.read_bytes() != raw:
        raise SystemExit("reviewed aggregate differs")


if __name__ == "__main__":
    main()
