"""Recheck the compact sweep offline or publish one verified local run."""

import argparse
import json
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from native import digest, require
from verify import check

HERE = Path(__file__).resolve().parent


def pack(sweep, destination):
    check(sweep)
    destination.mkdir(parents=True, exist_ok=False)
    archive = destination / "evidence.zip"
    with ZipFile(archive, "x") as out:
        for f in sorted(sweep.rglob("*")):
            if f.is_file():
                require(not f.is_symlink(), "linked artifact")
                entry = ZipInfo(f.relative_to(sweep).as_posix(), (2026, 12, 23, 0, 0, 0))
                out.writestr(entry, f.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    (destination / "report.json").write_bytes((sweep / "report.json").read_bytes())
    print(digest(archive.read_bytes()))


def unpack(target):
    archive = HERE / "evidence.zip"
    require(digest(archive.read_bytes()) == ARCHIVE_SHA, "unexpected archive")
    with ZipFile(archive) as z:
        names = z.namelist()
        require(
            len(names) == len(set(names))
            and all((target / key).resolve().is_relative_to(target) for key in names),
            "archive paths",
        )
        z.extractall(target)
    require(
        (target / "report.json").read_bytes() == (HERE / "report.json").read_bytes(),
        "published report mismatch",
    )


ARCHIVE_SHA = "6dc3d554254f57905f9560870bbf873a8b481fd08879ea6bd3874735da33ed7a"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pack", nargs=2, metavar=("SWEEP", "DESTINATION"), type=Path)
    args = cli.parse_args()
    if args.pack is not None:
        pack(*args.pack)
    else:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve()
            unpack(path)
            print(json.dumps(check(path), indent=2, allow_nan=False))
