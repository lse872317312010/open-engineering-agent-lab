"""Replay the reviewed Katz author numerical witness from local exact sources.

Never downloads or executes author code. Native scalar component and RK4 are reused.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from oeal import algorithm_model, multiphysics, paper_source

SOURCE_PDF_SHA256 = "be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1"
AUTHOR_COMMIT = "de121f7d1f2b97f93e59c13f808778333ce42d49"
AUTHOR_TREE = "6c3d319b470ea7500a9cc9cc5c844f1584b876b0"
REFERENCE_NATIVE_COMMIT = "c920fb5d77073e3163cc50944aaa2f417191311f"
REPLAY_BASE = "3cbccdb948f21421baf9bbee5e74d7603ecfad8f"
SOURCE_PINS = {
    "ex8_emap_raw.csv": "c6b5fea82d6ff438903ee2eff99c66e2af761a643cbdf1bc6e22fa5189fe68fd",
    "lookup.mat": "1ad6b79e55b40e719572b64961db1729650643ac25cf47927c6d5bcc19307e85",
    "get_motor_performance.m": "de6a958a7e4e39131740e6be0e5945b68a1a5d6ce8b757f08f64bee72da37742",
    "motor_tester.m": "44d109c2ac9a414f1044b8856410778e72d0af899936010fcfe0e3b3d252c4c6",
}
NATIVE_PINS = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    multiphysics: "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
OUTPUT_PINS = {
    "NOTE.md": "d18b70b4a5736a6bd29d6f5f9c821597f88c48ceee6c6699bad46ff40f54430b",
    "result.json": "be7626abb46bafd8a8c7beb7f6ac158c982b60da08dee0845ed731a0f378cbd6",
    "spec.json": "76ca2c9cb24cd3dd70324883263d0f8fb5f816ffac8ab1d71fe0e4a9bc07054f",
    "source_label_comparison.csv": (
        "9af1a48bf15d7e381fc3b31355d87b4f1f981bb6f9eb42fdb2c84265efc36de6"
    ),
    "source_zero_contour.csv": "628cec0fb1a468becb87a4061c5ccdfd68e0b4f66282433c6ba05193369df2b7",
    "author_example_energy.csv": "862cb8b1f6bd73e4e3eba4b36aef16cd2a0f6e41e4f5cde880b5b3cd1c0b284d",
}
NOTE = Path(__file__).with_name("classic_katz_author_note.md")
SCOPE = (
    "Actual author lookup vs original vector plot and raw characterization records, "
    "no original independent validation, no real motor or bandwidth reproduction; "
    "example trajectory from author script."
)
RECEIPT = "replay_receipt.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_hash(path, expected):
    if path.is_symlink() or not path.is_file() or sha(path) != expected:
        raise ValueError(f"missing, linked or changed pinned file: {path.name}")


def git_bytes(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_ALLOW_PROTOCOL"] = ""  # Never contact a remote, even for partial objects.
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *args], env=env)


def git_text(root, *args):
    return git_bytes(root, *args).decode().strip()


def git_object_sha1(kind, raw):
    return hashlib.sha1(f"{kind} {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()


def check_inputs(source_pdf, author_repo):
    require_hash(source_pdf, SOURCE_PDF_SHA256)
    if author_repo.is_symlink() or not author_repo.is_dir():
        raise ValueError("expected actual author checkout directory")

    def git(*args):
        return git_text(author_repo, *args)

    if (
        Path(git("rev-parse", "--show-toplevel")).resolve() != author_repo.resolve()
        or git("rev-parse", "HEAD") != AUTHOR_COMMIT
    ):
        raise ValueError("author checkout commit mismatch")
    if git("for-each-ref", "refs/replace"):
        raise ValueError("author replacement objects forbidden")
    if (author_repo / git("rev-parse", "--git-path", "info/grafts")).exists():
        raise ValueError("author grafted history forbidden")
    # A bare ref string alone is not evidence that the pinned object exists.
    try:
        if git("cat-file", "-t", "HEAD") != "commit":
            raise ValueError("author HEAD is not an actual commit")
        commit = git_bytes(author_repo, "cat-file", "commit", "HEAD")
        if (
            git_object_sha1("commit", commit) != AUTHOR_COMMIT
            or commit.splitlines()[0] != f"tree {AUTHOR_TREE}".encode()
        ):
            raise ValueError("author commit object/tree identity mismatch")
        if git("cat-file", "-t", "HEAD^{tree}") != "tree":
            raise ValueError("author HEAD tree missing or invalid")
        tree = git_bytes(author_repo, "cat-file", "tree", "HEAD^{tree}")
        if git_object_sha1("tree", tree) != AUTHOR_TREE:
            raise ValueError("author tree object identity mismatch")
        for name, digest in SOURCE_PINS.items():
            ref = f"HEAD:{name}"
            if git("cat-file", "-t", ref) != "blob":
                raise ValueError(f"author tree path is not a blob: {name}")
            blob = git_bytes(author_repo, "show", "--no-ext-diff", "--no-textconv", ref)
            if hashlib.sha256(blob).hexdigest() != digest or git_object_sha1("blob", blob) != git(
                "rev-parse", ref
            ):
                raise ValueError(f"author committed blob bytes mismatch: {name}")
            require_hash(author_repo / name, digest)
    except subprocess.CalledProcessError as exc:
        raise ValueError("missing or invalid author commit/tree/blob object") from exc
    require_hash(NOTE, OUTPUT_PINS["NOTE.md"])
    for module, digest in NATIVE_PINS.items():
        require_hash(Path(module.__file__), digest)


def native_checkout_head():
    """Report the actual checkout if available, not the historical reference."""
    root = Path(algorithm_model.__file__).resolve().parents[2]
    if not (root / ".git").exists():
        return None  # Installed package: identity is limited to actual module bytes.
    if Path(git_text(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("native repository root mismatch")
    head = git_text(root, "rev-parse", "HEAD")
    if git_text(root, "cat-file", "-t", "HEAD") != "commit":
        raise ValueError("native checkout HEAD is not a commit")
    commit = git_bytes(root, "cat-file", "commit", "HEAD")
    if git_object_sha1("commit", commit) != head:
        raise ValueError("native checkout HEAD object identity mismatch")
    return head


def receipt():
    return {
        "schema": "oeal.author-numeric-replay/2",
        "paper_id": "8.3",
        "source_pdf_sha256": SOURCE_PDF_SHA256,
        "author_commit": AUTHOR_COMMIT,
        "author_tree": AUTHOR_TREE,
        "sourcepins": SOURCE_PINS,
        "reference_native_commit": REFERENCE_NATIVE_COMMIT,
        "reviewed_replay_base": REPLAY_BASE,
        "execution_native_checkout_head": native_checkout_head(),
        "native_file_sha256": {m.__name__: sha(Path(m.__file__)) for m in NATIVE_PINS},
        "output_sha256": OUTPUT_PINS,
        "scientific_acceptance": "open",
        "scope": SCOPE,
    }


def verify_output(output_dir):
    if output_dir.is_symlink() or not output_dir.is_dir():
        raise ValueError("missing or linked output directory")
    if {p.name for p in output_dir.iterdir()} != set(OUTPUT_PINS) | {RECEIPT}:
        raise ValueError("unexpected output file inventory")
    for name, digest in OUTPUT_PINS.items():
        require_hash(output_dir / name, digest)
    if (output_dir / RECEIPT).is_symlink() or not (output_dir / RECEIPT).is_file():
        raise ValueError("missing or linked receipt")
    if (output_dir / RECEIPT).read_bytes() != receipt_bytes():
        raise ValueError("receipt or scientific scope mismatch")
    return receipt()


def receipt_bytes():
    return (json.dumps(receipt(), indent=2) + "\n").encode()


def replay(source_pdf, author_repo, P):
    # Optional scientific dependencies only required for the actual replay.
    import fitz
    import numpy as np
    from scipy.integrate import cumulative_trapezoid
    from scipy.interpolate import RegularGridInterpolator
    from scipy.io import loadmat

    compile_model = algorithm_model.compile_model
    ingest_source = paper_source.ingest_source
    rk4 = multiphysics.rk4
    (P / "NOTE.md").write_bytes(NOTE.read_bytes())
    z = loadmat(author_repo / "lookup.mat")
    s = z["s_grid"][0]
    t = z["t_grid"][:, 0]
    maps = np.stack([z["pe_grid"], z["loss_grid"]], axis=-1)
    if not (
        maps.shape == (100, 100, 2)
        and np.isfinite(maps).all()
        and np.all(np.diff(s) > 0)
        and np.all(np.diff(t) > 0)
    ):
        raise ValueError(
            "Katz lookup grid shape, finite values or strictly increasing axes invariant failed"
        )
    if not (np.allclose(z["s_grid"], s[None, :]) and np.allclose(z["t_grid"], t[:, None])):
        raise ValueError("Katz lookup rectangular grid invariant failed")
    ref = RegularGridInterpolator((t, s), maps, bounds_error=True)

    def lookup(a):
        a = np.asarray(a, dtype=float)
        a = np.atleast_2d(a)
        if not (
            np.isfinite(a).all()
            and np.all(a[:, 0] >= t[0])
            and np.all(a[:, 0] <= t[-1])
            and np.all(a[:, 1] >= s[0])
            and np.all(a[:, 1] <= s[-1])
        ):
            raise ValueError("Katz query outside finite lookup domain")
        i = np.clip(np.searchsorted(t, a[:, 0], side="right") - 1, 0, 98)
        j = np.clip(np.searchsorted(s, a[:, 1], side="right") - 1, 0, 98)
        u = (a[:, 0] - t[i]) / (t[i + 1] - t[i])
        v = (a[:, 1] - s[j]) / (s[j + 1] - s[j])
        return (
            (1 - u[:, None]) * (1 - v[:, None]) * maps[i, j]
            + u[:, None] * (1 - v[:, None]) * maps[i + 1, j]
            + (1 - u[:, None]) * v[:, None] * maps[i, j + 1]
            + u[:, None] * v[:, None] * maps[i + 1, j + 1]
        )

    source = ingest_source(
        P / "NOTE.md",
        citation="Katz 2018 Thesis §2.5.1 and Appendix A",
        source_kind="transcription",
    )
    text = source["pages"][0]["text"]
    eqs = []
    for name, expr in [
        ("shaft", "torque*speed"),
        ("physical_loss", "pin-shaft"),
        ("literal_loss", "shaft-pin"),
        ("independent_map_residual", "physical_loss-loss"),
    ]:
        line = f"{name} = {expr}"
        start = text.index(line)
        eqs.append(
            dict(
                name=name,
                expr=expr,
                unit="V*A",
                anchor=dict(
                    page=1,
                    start=start,
                    end=start + len(line),
                    sha256=hashlib.sha256(line.encode()).hexdigest(),
                ),
            )
        )
    spec = dict(
        schema="oeal.algorithm-spec/1",
        id="katz-author-static-power",
        source_sha256=source["source_sha256"],
        period_s=0.001,
        assumptions=[
            "Stateless SI numeric source-axis mapping; no actual acquisition clock implied",
            "Author independent fitted lookup supplied by guarded host; "
            "map losses not forced to close",
        ],
        inputs=dict(torque="V*s*A", speed="1/s", pin="V*A", loss="V*A"),
        parameters={},
        states={},
        equations=eqs,
        outputs={e["name"]: e["name"] for e in eqs},
        updates={},
    )
    model = compile_model(spec, source)
    err = 0.0
    interp_err = 0.0

    def native(tq, sp, p, loss_map):
        nonlocal err
        a = model.step(
            dict(torque=float(tq), speed=float(sp), pin=float(p), loss=float(loss_map)), {}
        )["outputs"]
        want = [tq * sp, p - tq * sp, tq * sp - p, p - tq * sp - loss_map]
        v = [a[k] for k in ("shaft", "physical_loss", "literal_loss", "independent_map_residual")]
        err = max(err, float(max(abs(np.array(v) - want))))
        return v

    def stat(x):
        a = np.asarray(x)
        return dict(
            n=len(a),
            median=float(np.median(a)),
            abs_p50=float(np.quantile(abs(a), 0.5)),
            abs_p90=float(np.quantile(abs(a), 0.9)),
            abs_max=float(np.max(abs(a))),
            rms=float(np.sqrt(np.mean(a * a))),
        )

    pdf = fitz.open(source_pdf)
    axes = {}
    labels = []
    red = []
    for page in [51, 52, 53]:
        pg = pdf[page - 1]
        draw = pg.get_drawings()
        ax = [
            x["rect"] for x in draw if x["type"] == "s" and x["color"] == (0.14892806112766266,) * 3
        ]
        hor = [r for r in ax if r.width > 250 and r.height < 0.01]
        top = min(r.y0 for r in hor)
        bottom = max(r.y0 for r in hor)
        left = min(r.x0 for r in hor)
        right = max(r.x1 for r in hor)
        xt = sorted(
            set(
                r.x0
                for r in ax
                if abs(r.y0 - top) < 0.001
                and r.width < 0.001
                and (2.5 < r.height < 4)
                and (left < r.x0 < right)
            )
        )
        yt = sorted(
            set(
                r.y0
                for r in ax
                if abs(r.x0 - left) < 0.001 and 2.5 < r.width < 4 and (r.height < 0.001)
            )
        )
        yv = np.arange(2.5, -0.1, -0.5) if page == 51 else np.arange(2.5, -2.6, -0.5)
        kx, bx = np.polyfit(np.arange(1, 10) * 20, xt, 1)
        ky, by = np.polyfit(yv, yt, 1)
        axes[page] = [
            float(kx),
            float(bx),
            float(ky),
            float(by),
            float(max(abs(np.polyval([kx, bx], np.arange(1, 10) * 20) - xt))),
            float(max(abs(np.polyval([ky, by], yv) - yt))),
        ]
        for b in pg.get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                for q in line["spans"]:
                    a = q["text"].strip()
                    x0, y0, x1, y1 = q["bbox"]
                    x, y = ((x0 + x1) / 2, (y0 + y1) / 2)
                    if (
                        re.fullmatch("-?\\d+\\.\\d{3,}", a)
                        and left < x < right
                        and (top < y < bottom)
                    ):
                        sp, tq = ((x - bx) / kx, (y - by) / ky)
                        v = float(a)
                        p, loss_map = lookup([[tq, sp]])[0]
                        rr = ref([[tq, sp]])[0]
                        interp_err = max(
                            interp_err, float(np.max(np.abs([p - rr[0], loss_map - rr[1]])))
                        )
                        power = native(tq, sp, p, loss_map)
                        pred = power[0] / p if page == 51 else loss_map if page == 52 else p
                        labels.append([page, x, y, sp, tq, v, pred, pred - v])
        if page == 53:
            d = [x for x in draw if x["color"] == (1.0, 0.0, 0.0)]
            xy = np.unique(
                np.array(
                    [
                        [(pt.x, pt.y) for pt in seg[1:]]
                        for x in d
                        for seg in x["items"]
                        if seg[0] == "l"
                    ]
                ).reshape(-1, 2),
                axis=0,
            )
            half = max(x["width"] for x in d) / 2
            for x, y in xy:
                sp, tq = ((x - bx) / kx, (y - by) / ky)
                pp, ll = lookup([[tq, sp]])[0]
                rr = ref([[tq, sp]])[0]
                interp_err = max(interp_err, float(np.max(np.abs([pp - rr[0], ll - rr[1]]))))
                native(tq, sp, pp, ll)
                tr = np.clip([tq - half / abs(ky), tq + half / abs(ky)], t[0], t[-1])
                sr = np.clip([sp - half / kx, sp + half / kx], s[0], s[-1])
                tr = np.r_[tr, t[(tr[0] < t) & (t < tr[1])]]
                sr = np.r_[sr, s[(sr[0] < s) & (s < sr[1])]]
                corner = ref(np.stack(np.meshgrid(tr, sr, indexing="ij"), axis=-1).reshape(-1, 2))[
                    :, 0
                ]
                lo, hi = (float(corner.min()), float(corner.max()))
                hit = lo <= 0 <= hi
                red.append([x, y, sp, tq, pp, lo, hi, int(hit), max(lo, -hi, 0)])
    a = np.loadtxt(author_repo / "ex8_emap_raw.csv", delimiter=",")
    n0 = int(np.where(np.diff(a[:, 0]) < 0)[0][0] + 1)
    if not (n0 == 33588 and len(a) == 67320):
        raise ValueError("Katz replay invariant failed: n0 == 33588 and len(a) == 67320")
    raw = []
    for block, arr in [(1, a[:n0]), (2, a[n0:])]:
        inside = (
            (arr[:, 1] >= t[0]) & (arr[:, 1] <= t[-1]) & (arr[:, 2] >= s[0]) & (arr[:, 2] <= s[-1])
        )
        ar = arr[inside]
        p = lookup(ar[:, 1:3])
        oracle = ref(ar[:, 1:3])
        interp_err = max(interp_err, float(np.max(abs(p - oracle))))
        raw_pin = ar[:, 3] * ar[:, 4]
        raw_shaft = ar[:, 1] * ar[:, 2]
        loss = raw_pin - raw_shaft
        for flag in [0, 1]:
            for mode in ["motoring", "generating"]:
                keep = (ar[:, 5] == flag) & (
                    (raw_shaft > 5) & (raw_pin > 5)
                    if mode == "motoring"
                    else (raw_shaft < -5) & (raw_pin < -5)
                )
                if np.any(keep):
                    raw.append(
                        dict(
                            block=block,
                            flag=flag,
                            mode=mode,
                            inside_count=len(ar),
                            pin_error_w=stat(p[keep, 0] - raw_pin[keep]),
                            loss_error_w=stat(p[keep, 1] - loss[keep]),
                        )
                    )
        for k in np.linspace(0, len(ar) - 1, 32, dtype=int):
            tq, sp = ar[k, 1:3]
            native(tq, sp, p[k, 0], p[k, 1])
    time = np.linspace(0, 20, 1000)
    tq = 1.5 * np.sin(5 * time)
    sp = 10 * np.sin(time)
    vals = lookup(np.c_[tq, sp])
    interp_err = max(interp_err, float(np.max(abs(vals - ref(np.c_[tq, sp])))))
    power = np.array([native(*a, *b) for a, b in zip(np.c_[tq, sp], vals, strict=True)])
    inputs = np.c_[vals[:, 0], power[:, 0], vals[:, 1], power[:, 3]]
    state = np.zeros(4)
    trace = [state.copy()]
    for k in range(999):
        dt = time[k + 1] - time[k]
        left = inputs[k]
        right = inputs[k + 1]
        state = rk4(
            lambda tt, _, k=k, left=left, right=right, dt=dt: (
                left + (tt - time[k]) / dt * (right - left)
            ),
            time[k],
            state,
            dt,
        )
        trace.append(state.copy())
    trace = np.array(trace)
    oracle = np.vstack([np.zeros(4), cumulative_trapezoid(inputs, time, axis=0)])
    enerr = float(np.max(abs(trace - oracle)))
    if not (enerr < 1e-09 and err < 1e-10 and (interp_err < 1e-08)):
        raise ValueError(
            "Katz replay invariant failed: enerr < 1e-09 and err < 1e-10 and (interp_err < 1e-08)"
        )
    for name, header, rows in [
        (
            "source_label_comparison.csv",
            "page,x_pdfpt,y_pdfpt,speed_rad_s,torque_Nm,printed_contour,predicted_map,residual",
            labels,
        ),
        (
            "source_zero_contour.csv",
            "x_pdfpt,y_pdfpt,speed_rad_s,torque_Nm,map_pin_W,min_pin_in_stroke_box,max_pin_in_stroke_box,contains_zero,miss_W",
            red,
        ),
        (
            "author_example_energy.csv",
            "time_s,torque_Nm,speed_rad_s,pin_W,shaft_W,loss_map_W,residual_W,native_input_J,native_shaft_J,native_loss_J,native_residual_J",
            np.c_[time, tq, sp, inputs, trace],
        ),
    ]:
        with (P / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(header.split(","))
            w.writerows(rows)
    out = dict(
        source_pdf_sha256=sha(source_pdf),
        author_commit=AUTHOR_COMMIT,
        sourcepins=SOURCE_PINS,
        native_commit=REFERENCE_NATIVE_COMMIT,
        axes=axes,
        labels={str(i): stat([r[-1] for r in labels if r[0] == i]) for i in [51, 52, 53]},
        zero_contour=dict(
            vertices=len(red),
            error_w=stat([r[4] for r in red]),
            half_stroke_box_contains_zero=sum(r[-2] for r in red),
            miss_max_W=float(max(r[-1] for r in red)),
            misses=[r for r in red if not r[-2]],
        ),
        raw_observations=raw,
        raw_total_rows=len(a),
        raw_reset_first_row_1indexed=n0 + 1,
        author_example=dict(
            steps=999,
            input_energy_j=float(trace[-1, 0]),
            shaft_energy_j=float(trace[-1, 1]),
            map_loss_energy_j=float(trace[-1, 2]),
            map_energy_residual_j=float(trace[-1, 3]),
            max_native_vs_cumtrapz_j=enerr,
        ),
        max_native_arithmetic_error=err,
        max_manual_scipy_interpolation_error=interp_err,
        scope=SCOPE,
    )
    (P / "result.json").write_bytes((json.dumps(out, indent=2) + "\n").encode())
    (P / "spec.json").write_bytes((json.dumps(spec, indent=2) + "\n").encode())


def run(source_pdf, author_repo, output_dir, *, verify_only=False):
    check_inputs(source_pdf, author_repo)
    if verify_only:
        return verify_output(output_dir)
    if output_dir.exists() or output_dir.is_symlink():
        raise ValueError("output directory must be new")
    if not output_dir.parent.is_dir():
        raise ValueError("output parent directory must exist")
    with tempfile.TemporaryDirectory(prefix=".katz-replay-", dir=output_dir.parent) as temp:
        stage = Path(temp) / "results"
        stage.mkdir()
        replay(source_pdf, author_repo, stage)
        (stage / RECEIPT).write_bytes(receipt_bytes())
        verify_output(stage)
        # Verify source identity again before admitting the derived evidence.
        check_inputs(source_pdf, author_repo)
        stage.rename(output_dir)
    return verify_output(output_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--author-repo", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run(
            args.source_pdf, args.author_repo, args.output_dir, verify_only=args.verify_only
        )
    except (ValueError, OSError, subprocess.CalledProcessError, ImportError) as exc:
        parser.exit(1, f"Katz source replay blocked: {exc}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
