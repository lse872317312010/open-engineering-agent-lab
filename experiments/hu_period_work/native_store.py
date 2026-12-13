"""Fetch only files enumerated by a verified evidence index, without replacing existing data."""

import json
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from period_scope import pinned, require


def read_request(path):
    """A simulation input cannot carry two competing values for the same setting."""

    def unique(pairs):
        values = {}
        for name, value in pairs:
            require(name not in values, "repeated input key " + name)
            values[name] = value
        return values

    def reject(value):
        raise ValueError("non-finite input " + value)

    return json.loads(path.read_bytes(), object_pairs_hook=unique, parse_constant=reject)


def write_verified(source, target, meta):
    target.parent.mkdir(parents=True, exist_ok=True)
    left = meta["bytes"]
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / "new"
        with path.open("xb") as out:
            while left:
                data = source.read(min(left, 262144))
                require(data, "truncated " + target.name)
                out.write(data)
                left -= len(data)
            require(not source.read(1), "oversize " + target.name)
        pinned(path, meta["sha256"])
        # Do not overwrite a file created by another invocation.
        target.hardlink_to(path)


def supplement(folder, index, root, source=None):
    for name, meta in index.items():
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts, "invalid evidence path")
        dest = folder / name
        if dest.exists():
            pinned(dest, meta["sha256"])
            continue
        if source is None:
            req = Request(
                root + name,
                headers={"Accept-Encoding": "identity", "User-Agent": "OEAL-period-audit/1"},
            )
            with urlopen(req, timeout=90) as stream:
                require(stream.url == req.full_url, "unexpected evidence redirect")
                write_verified(stream, dest, meta)
        else:
            with (source / name).open("rb") as stream:
                write_verified(stream, dest, meta)
        print("Verified", name, meta["bytes"])
