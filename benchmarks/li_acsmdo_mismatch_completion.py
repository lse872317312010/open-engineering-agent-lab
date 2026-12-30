"""Complete the missing source-defined Li ACSMDO full-load mismatch matrix."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

DOI = "10.3390/en19235672"
PDF_SHA = "0ee9c88bd9ef2b4b2662b7fd297698ebc4d03279e378cf4079e6873d7a8478f8"
PDF_BYTES = 3149911
PRIOR_SHA = "722ffb05e1c88c5aafc399bf1ceaec3ce529c41658ffb96916f84b7f67b66311"
PRIOR_RECEIPT_SHA = "4352e369bbf616456fd3b6b6be1da9a8aaff32234dbfbe1d060914e5492cc698"
CORE = {
    "benchmarks/frontier_li_fcs_mpc.py": (
        "31f6affaf8ef4a8ec1ba193378a8868c3cfbe235177fd7c54cb47813cd887bd4"
    ),
    "benchmarks/li_acsmdo_source_load.py": (
        "6b562e4a27d65be9de094c0b6a860055b1a8a685010d5053d8412af54a3069fb"
    ),
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
CASE_NAMES = (
    "nominal",
    "Rlow",
    "Rhigh",
    "Llow",
    "Lhigh",
    "fluxlow",
    "fluxhigh",
    "combinedlow",
    "combinedhigh",
)
MODES = ("conventional", "CSMDO", "ACSMDO")
ALL = [(c, m) for c in CASE_NAMES for m in MODES]
OLD = (
    ("combinedhigh", "conventional"),
    ("combinedhigh", "CSMDO"),
    ("combinedhigh", "ACSMDO"),
    ("Llow", "conventional"),
    ("Llow", "ACSMDO"),
    ("nominal", "ACSMDO"),
)
NEW = tuple(x for x in ALL if x not in OLD)
N = 60000
IMAGE_XREF = 7088
JPEG_SHA = "0d3ce0f21f3c873a2f909c8b03295b1385fc8025f1e1f165be554880d1835f0a"
RGB_SHA = "7c9e7132c1bbd7989e0562d72792e8438d35359591bec77c7f95e76dd09edf9a"
SOURCE_TABLE = {
    ("combinedhigh", "conventional"): (1.577, 7.715),
    ("combinedhigh", "CSMDO"): (0.783, 2.893),
    ("combinedhigh", "ACSMDO"): (0.770, 2.844),
    ("combinedhigh", "EV2_ISMO"): (2.551, 9.580),
    ("Llow", "conventional"): (5.175, 4.099),
    ("Llow", "CSMDO"): (3.126, 8.019),
    ("Llow", "ACSMDO"): (3.074, 8.885),
    ("Llow", "EV2_ISMO"): (6.404, 15.012),
}
SOURCE_MEAN = {"conventional": 2.443, "CSMDO": 1.754, "ACSMDO": 1.745, "EV2_ISMO": 4.264}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_pin(path, size, expected):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact unlinked input required")
    raw = p.read_bytes()
    if sha(raw) != expected:
        raise ValueError("exact input identity differs")
    return raw


def check_inputs(pdf, prior):
    file_pin(pdf, PDF_BYTES, PDF_SHA)
    raw = file_pin(prior, 97738, PRIOR_SHA)
    receipt = json.loads(file_pin(Path(prior).with_suffix(".receipt.json"), 377, PRIOR_RECEIPT_SHA))
    if receipt != dict(
        doi=DOI,
        entry_sha256=CORE["benchmarks/li_acsmdo_source_load.py"],
        prior_observer_sha256=CORE["benchmarks/frontier_li_fcs_mpc.py"],
        result_sha256=PRIOR_SHA,
        source_sha256=PDF_SHA,
    ):
        raise ValueError("prior receipt identity differs")
    root = Path(__file__).resolve().parents[1]
    for k, h in CORE.items():
        p = root / k
        if p.resolve() != p or sha(p.read_bytes()) != h:
            raise ValueError("Li full-load core identity differs")
    old = json.loads(raw)
    if old["source"]["pdf_sha256"] != PDF_SHA or old["full_acceptance"] is not False:
        raise ValueError("prior source scope differs")
    rows = [
        {k: v for k, v in q.items() if k != "sparse_trace"}
        for q in old["result_branches"]
        if q["implemented_delay_us"] == 20
    ]
    if [(q["case"], q["mode"]) for q in rows] != list(OLD) or any(q["ticks"] != N for q in rows):
        raise ValueError("exact prior case inventory differs")
    return rows


def run_case_at(index, pdf, prior, steps=N):
    check_inputs(pdf, prior)
    if not 0 <= index < len(NEW):
        raise ValueError("index outside missing source case inventory")
    from benchmarks.li_acsmdo_source_load import run_case, source

    source(Path(pdf))
    c, m = NEW[index]
    try:
        q = run_case(c, m, 20, steps)
    except (ValueError, ArithmeticError, FloatingPointError) as exc:
        # Existing runner raises on a failed/nonfinite path; it does not return prefix metrics.
        q = dict(
            case=c,
            mode=m,
            implemented_delay_us=20,
            ticks=None,
            rejected=type(exc).__name__,
            prefix_available=False,
        )
    q.pop("sparse_trace", None)
    return dict(
        schema="oeal.li-acsmdo-missing-case/1",
        doi=DOI,
        index=index,
        source_sha256=PDF_SHA,
        prior_sha256=PRIOR_SHA,
        core_sha256=CORE,
        code_sha256=sha(Path(__file__).read_bytes()),
        requested_ticks=steps,
        result=q,
    )


def figure_source(pdf):
    """Exact original source JPEG, numerical bars only (no original image output)."""
    import fitz
    import numpy as np

    file_pin(pdf, PDF_BYTES, PDF_SHA)
    with fitz.open(str(pdf)) as d:
        if len(d) != 21 or IMAGE_XREF not in [q[0] for q in d[15].get_images()]:
            raise ValueError("source figure identity differs")
        raw = d.extract_image(IMAGE_XREF)["image"]
        pix = fitz.Pixmap(d, IMAGE_XREF)
        if (
            (pix.width, pix.height, pix.n) != (2400, 1841, 3)
            or sha(raw) != JPEG_SHA
            or sha(pix.samples) != RGB_SHA
        ):
            raise ValueError("source figure raster identity differs")
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(1841, 2400, 3)
    r, g, bl = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    masks = (
        (bl > 150) & (r < 80) & (g < 150),
        (r > 150) & (g < 100) & (bl < 100),
        (g > 90) & (r < 100) & (bl < 100),
        (r > 100) & (g < 100) & (bl > 70),
    )
    methods = (*MODES, "EV2_ISMO")
    # Calibrated gray tick centers and dark axis band; intentionally wide
    # independent pixel guard for color inset/antialias/axis registration.
    chart = []
    for label, y0, y1, base, top, span in (
        ("joint_rmse_A", 175, 770, 761.5, 251.0, 6.0),
        ("phaseA_thd_percent", 1115, 1710, 1697.5, 1152.5, 15.0),
    ):
        for mode, mask in zip(methods, masks, strict=True):
            crop = mask[y0:y1]
            xs = np.flatnonzero(crop.sum(axis=0) > 20)
            groups = [v for v in np.split(xs, np.flatnonzero(np.diff(xs) > 1) + 1) if len(v) > 7]
            if len(groups) != 9:
                raise ValueError("source bar inventory differs")
            for case, group in zip(CASE_NAMES, groups, strict=True):
                x = int(group[len(group) // 2])
                ys = np.flatnonzero(crop[:, x]) + y0
                ymax = int(ys.max())
                ymin = int(ys.min())
                if abs(ymax - base) > 5:
                    raise ValueError("bar baseline differs")
                val = span * (base - ymin) / (base - top)
                values = [
                    span * (bb - yy) / (bb - tt)
                    for bb in (base - 3, base + 3)
                    for tt in (top - 3, top + 3)
                    for yy in (ymin - 4, ymin + 4)
                ]
                chart.append(
                    dict(
                        metric=label,
                        case=case,
                        mode=mode,
                        center=val,
                        display_interval=[min(values), max(values)],
                        bar_left=int(group[0]),
                        bar_right=int(group[-1]),
                        bar_top=ymin,
                        bar_bottom=ymax,
                    )
                )
    return chart


def assemble(pdf, prior, case_dir):
    old = check_inputs(pdf, prior)
    fig = figure_source(pdf)
    directory = Path(case_dir).absolute()
    if directory.resolve() != directory or not directory.is_dir():
        raise ValueError("normalized private case directory required")
    expected = {f"case-{i:02}.json" for i in range(len(NEW))}
    if {p.name for p in directory.iterdir()} != expected:
        raise ValueError("missing or extra case artifacts")
    records = []
    for i, (c, m) in enumerate(NEW):
        p = directory / f"case-{i:02}.json"
        if p.resolve() != p or not p.is_file() or p.stat().st_size > 12000:
            raise ValueError("invalid local case result")
        raw = p.read_bytes()
        z = json.loads(raw)
        if (
            z["doi"] != DOI
            or z["index"] != i
            or z["source_sha256"] != PDF_SHA
            or z["prior_sha256"] != PRIOR_SHA
            or z["code_sha256"] != sha(Path(__file__).read_bytes())
            or z["core_sha256"] != CORE
            or z["requested_ticks"] != N
            or (z["result"]["case"], z["result"]["mode"]) != (c, m)
        ):
            raise ValueError("case result identity differs")
        q = z["result"]
        if q.get("ticks") != N and not q.get("rejected"):
            raise ValueError("missing failure or complete-case ticks")
        records.append(q | dict(case_artifact_sha256=sha(raw), origin="new actual run"))
    rows = [q | dict(origin="prior exact aggregate") for q in old] + records
    lookup = {(q["case"], q["mode"]): q for q in rows}
    comparisons = []
    for b in fig:
        key = (b["case"], b["mode"])
        metric = b["metric"]
        low, high = b["display_interval"]
        q = lookup.get(key)
        if q and q["ticks"] == N:
            values = [
                q[k]["rmse_A"][2] if metric == "joint_rmse_A" else q[k]["thd_2_to_50_percent"]
                for k in ("record_10us", "control_20us")
            ]
        else:
            values = [None, None]
        label = SOURCE_TABLE.get(key)
        tab = label[0 if metric == "joint_rmse_A" else 1] if label else None
        comparisons.append(
            b
            | dict(
                native_10us=values[0],
                native_20us=values[1],
                in_display_10us=None if values[0] is None else low <= values[0] <= high,
                in_display_20us=None if values[1] is None else low <= values[1] <= high,
                source_table4=tab,
                source_table4_in_display=None if tab is None else low <= tab <= high,
            )
        )
    means = []
    for m in (*MODES, "EV2_ISMO"):
        relevant = [
            b
            for b in comparisons
            if b["metric"] == "joint_rmse_A" and b["case"] != "nominal" and b["mode"] == m
        ]
        low = sum(b["display_interval"][0] for b in relevant) / 8
        high = sum(b["display_interval"][1] for b in relevant) / 8
        vals = [q["native_10us"] for q in relevant]
        vals20 = [q["native_20us"] for q in relevant]
        means.append(
            dict(
                mode=m,
                source_reported_A=SOURCE_MEAN[m],
                display_mean_interval_A=[low, high],
                source_mean_in_display=low <= SOURCE_MEAN[m] <= high,
                native_10us_A=sum(vals) / 8 if all(v is not None for v in vals) else None,
                native_20us_A=sum(vals20) / 8 if all(v is not None for v in vals20) else None,
            )
        )
    return dict(
        schema="oeal.li-acsmdo-complete-mismatch/1",
        doi=DOI,
        source_sha256=PDF_SHA,
        source_fig7_jpeg_sha256=JPEG_SHA,
        source_fig7_rgb_sha256=RGB_SHA,
        prior_sha256=PRIOR_SHA,
        prior_receipt_sha256=PRIOR_RECEIPT_SHA,
        code_sha256=sha(Path(__file__).read_bytes()),
        core_sha256=CORE,
        source_mean_RMSE=means,
        cases=rows,
        source_fig7=comparisons,
        comparisons_scope=(
            "conditional pixel intervals; native 10us record vs 20us control; no raw source data"
        ),
        full_acceptance=False,
        independent_hardware=False,
    )


@contextmanager
def output_directory(path):
    p = Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("fresh normalized output required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(p.anchor, flags)
    try:
        for part in p.parent.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield p, fd
    finally:
        os.close(fd)


def publish(args, runner):
    with output_directory(args.output) as (p, fd):
        try:
            os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("output already exists")
        raw = (json.dumps(runner(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        tmp = ".li-acsmdo-missing-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            with output_directory(p) as (_, check):
                a, b = os.fstat(fd), os.fstat(check)
                if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
                    raise ValueError("output parent changed")
                os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--prior", required=True)
    p.add_argument("--output", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--case-index", type=int)
    g.add_argument("--assemble")
    a = p.parse_args()
    if a.case_index is not None:
        publish(a, lambda: run_case_at(a.case_index, a.pdf, a.prior))
    else:
        publish(a, lambda: assemble(a.pdf, a.prior, a.assemble))


if __name__ == "__main__":
    main()
