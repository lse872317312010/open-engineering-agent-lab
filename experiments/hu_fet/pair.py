"""Extract or rescore a matched pair of terminal traces, without a browser or AI."""

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np
from acquisition import PIN, ROOT, check, sha, verified, write_json
from archive import PINS, load_one, read
from dwell import LENGTHS, deck, key, selected
from dwell_review import MANIFEST, resolution
from fixture import CHANNELS, STEPS, cases, netlist
from measure import analyze, compare, signals

sys.path.append(str(ROOT.parent / "hu_replay"))
from fetch_waves import SOURCE, download, write_new  # noqa: E402

PAIR = "8fdd55b2a21b8c5975f7e9c72c7541c73541b3eaf58595fad4c070cd85325782"
SPEC = read(ROOT / "pair.json", PAIR)
HEADER = ",".join(CHANNELS)
MAX_BYTES = 64 * 1024 * 1024
check(SPEC["columns"] == list(CHANNELS), "column order")


def lookup(name, h):
    found = [c for c in cases() if c["key"] == name]
    check(
        len(found) == 1 and (h == 100 or (h in LENGTHS and found[0] in selected())),
        "unknown key or unregistered holding time",
    )
    return found[0]


def entry(c, ps, h):
    check(lookup(c["key"], h) == c and ps in STEPS, "unregistered test settings")
    folder = ROOT / "evidence"
    if h == 100:
        capture = read(folder / "native/capture.json", PINS["native"])
        index = read(folder / "native/r0.json", capture["groups"]["r0"])
        path = folder / "native/r0"
        pair = (f"{c['key']}_{ps}ps", netlist(c, ps))
    else:
        path = folder / "dwell"
        index = read(path / "dwell.json", MANIFEST)
        pair = (key(c, ps, h), deck(c, ps, h))
    (record,) = [r for r in index["entries"] if r["key"] == pair[0]]
    return path, record, pair


def source(c, ps, h, fetch):
    folder, record, pair = entry(c, ps, h)
    target = folder / (pair[0] + ".npz")
    if not target.exists() and fetch:
        url = (
            SOURCE
            + SPEC["native_revision"]
            + "/experiments/hu_fet/"
            + target.relative_to(ROOT).as_posix()
        )
        payload = verified(
            download(url, 16 * 1024 * 1024), record["archive_sha256"], "downloaded waveform"
        )
        folder.mkdir(parents=True, exist_ok=True)
        write_new(target, payload)
    check(target.is_file(), f"missing {target.name}, use --fetch on export to download both files")
    return load_one(folder, record, pair)


def matrix(c, ps, h, a):
    q, _ = signals(c, ps, a, h)
    file = io.BytesIO()
    np.savetxt(
        file,
        np.column_stack([q[k] for k in CHANNELS]),
        fmt="%.17g",
        delimiter=",",
        header=HEADER,
        comments="",
    )
    return file.getvalue()


def parse(data):
    check(len(data) <= MAX_BYTES, "file exceeds 64 MiB")
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    header, sep, body = text.partition("\n")
    check(
        header == HEADER and sep and body.strip() and "\n\n" not in body and "\r" not in body,
        "missing samples, blank rows or unexpected columns",
    )
    check(not any(not line.strip() for line in body.splitlines()), "blank CSV row")
    x = np.loadtxt(io.StringIO(body), delimiter=",", comments=None, ndmin=2)
    check(x.shape[1] == len(CHANNELS) and np.isfinite(x).all(), "malformed CSV traces")
    x[:, 0] /= 1e9
    x[:, 4:] *= -1
    return x


def sample(q, half, index, events):
    """Overview and edges at actual sample times. Never use these reduced arrays for scoring."""
    t = q["time_ns"] - 2 * half * index
    start, stop = np.searchsorted(t, [0, 2 * half])
    stop = min(len(t), stop + 1)
    td = t[start:stop]
    check(len(td) > 2, "missing cycle")
    around = np.r_[np.linspace(-1, 10, 100), np.geomspace(10, half - 25, 87)]
    scan = np.r_[
        np.linspace(0, 2 * half, 145),
        25 + around,
        25 + half + around,
        np.concatenate(tuple(events.values())),
    ]
    channels = [td] + [q[k][start:stop] for k in CHANNELS[1:]]
    watts = channels[1] * channels[4] + channels[2] * channels[5]
    positions = np.searchsorted(td, scan)
    extremes = [f(y) for y in [*channels[1:], watts] for f in (np.argmin, np.argmax)]
    ix = np.unique(np.clip(np.r_[positions, extremes, 0, len(td) - 1], 0, len(td) - 1))
    return [td[ix].tolist()] + [v[ix].round(10).tolist() for v in channels[1:]]


def with_preview(c, ps, h, data, values):
    q, _ = signals(c, ps, data, h)
    preview = {
        name: sample(q, h, index, values[name]["crossings_ns"])
        for index, name in enumerate(("startup", "second"))
    }
    return dict(values, preview=preview)


def compact(row):
    """Bound the selectable waveform data; the report itself retains the unrounded readings."""
    for label in ("coarse", "fine"):
        for trace in row[label]["preview"].values():
            check(
                len(trace) == 6
                and 20 < len(trace[0]) < 2000
                and all(len(v) == len(trace[0]) for v in trace),
                "invalid view size",
            )
    return row


def evaluate(c, h, coarse, fine):
    check(lookup(c["key"], h) == c, "external fixture")
    trials = []
    for ps, raw in zip(STEPS, (coarse, fine), strict=True):
        a = parse(raw)
        trials.append(with_preview(c, ps, h, a, analyze(c, ps, a, h)))
    row = compact(compare(c, *trials))
    return dict(
        schema=SPEC["schema"],
        kind="external_csv",
        applicable=False,
        plan=PIN,
        contract=PAIR,
        half_ns=h,
        inputs=[sha(coarse), sha(fine)],
        result=row,
        resolution=resolution(row),
    )


def verify(report, c, h, coarse, fine):
    def canonical(v):
        return json.dumps(v, sort_keys=True, allow_nan=False, separators=(",", ":"))

    check(
        canonical(report) == canonical(evaluate(c, h, coarse, fine)),
        "report content or source fingerprints changed",
    )
    return True


def bounded(path):
    check(path.is_file() and path.stat().st_size <= MAX_BYTES, "missing or oversized input")
    return path.read_bytes()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="cmd", required=True)
    for cmd in ("export", "read", "verify"):
        parser = subs.add_parser(cmd)
        parser.add_argument("--key", required=True)
        parser.add_argument("--half", type=int, default=100)
        if cmd == "export":
            parser.add_argument("--out", type=Path, required=True)
            parser.add_argument("--fetch", action="store_true")
        else:
            for arg in ("--coarse", "--fine", "--report"):
                parser.add_argument(arg, required=True, type=Path)
    a = cli.parse_args()
    c = lookup(a.key, a.half)
    if a.cmd == "export":
        check(not a.out.exists(), "choose a new output directory")
        wave = [source(c, ps, a.half, a.fetch) for ps in STEPS]
        a.out.mkdir(parents=True)
        for label, ps, table in zip(("coarse", "fine"), STEPS, wave, strict=True):
            write_new(a.out / (label + ".csv"), matrix(c, ps, a.half, table))
        print(a.out)
    else:
        coarse, fine = bounded(a.coarse), bounded(a.fine)
        if a.cmd == "read":
            report = evaluate(c, a.half, coarse, fine)
            write_json(a.report, report)
            print(report["kind"], report["resolution"], "applicable=False")
        else:
            verify(json.loads(bounded(a.report)), c, a.half, coarse, fine)
            print("full trace re-read OK; fixture only")


if __name__ == "__main__":
    main()
