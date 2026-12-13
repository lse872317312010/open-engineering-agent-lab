"""Provision only the pinned Linux x86_64 ngspice CLI and its notices in a new folder."""

import argparse
import io
import platform
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

from heat import check, verified
from spice import TOOL, executable


def provision(out, package=None):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86_64 only")
    if package is None:
        with urllib.request.urlopen(TOOL["archive_url"], timeout=90) as req:
            data = req.read(4_000_000)
    else:
        data = package.read_bytes()
    verified(data, TOOL["archive_sha256"], "conda-forge ngspice-exe archive")
    out.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        (name,) = (s for s in archive.namelist() if s.startswith("pkg-"))
        tar = subprocess.run(
            ["zstd", "-dc"], input=archive.read(name), check=True, capture_output=True
        ).stdout
        with tarfile.open(fileobj=io.BytesIO(tar)) as contents:
            for member in ("info/licenses/COPYING", "bin/ngspice"):
                target = out / member
                target.parent.mkdir(parents=True)
                target.write_bytes(contents.extractfile(member).read())
    binary = out / "bin" / "ngspice"
    verified(binary.read_bytes(), TOOL["executable_sha256"], "unpacked ngspice")
    binary.chmod(0o755)
    return executable(binary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--package", type=Path, help="use an existing .conda archive offline")
    args = cli.parse_args()
    print(provision(args.out, args.package))
