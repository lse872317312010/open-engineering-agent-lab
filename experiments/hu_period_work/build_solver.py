"""Build the upstream xFEMM CLI in a new directory without installing it globally."""

import argparse
import shutil
import subprocess
from pathlib import Path

from period_scope import ENGINE, dump, require, sha

REPOSITORIES = {
    "xfemm": ("https://github.com/crobarcro/xfemm.git", ENGINE["commit"]),
    "tangle": (
        "https://github.com/crobarcro/tangle.git",
        "b5d51ad8639526a83576b42aee5ce1ef82d96e9b",
    ),
}


def command(args, *, result=False, timeout=180):
    proc = subprocess.run(
        [str(a) for a in args],
        check=True,
        timeout=timeout,
        stdout=subprocess.PIPE if result else None,
        text=True,
    )
    return proc.stdout.strip() if result else None


def checkout(work, name, local):
    url, rev = REPOSITORIES[name]
    source = (local / name).resolve(strict=True) if local else url
    path = work / name
    command(["git", "init", "-q", path])
    git = ["git", "-C", path]
    command([*git, "fetch", "--no-tags", "--depth=1", source, rev])
    command([*git, "checkout", "--quiet", "--detach", rev])
    require(
        command([*git, "rev-parse", "HEAD"], result=True) == rev, "unexpected dependency revision"
    )
    require(not command([*git, "status", "--porcelain"], result=True), "unclean dependency")
    return path


def build(work, jobs, local=None):
    for name in ("git", "cmake"):
        require(shutil.which(name) is not None, "install " + name + " first")
    version = command(["cmake", "--version"], result=True).splitlines()[0]
    work.mkdir(parents=True)
    xfemm = checkout(work, "xfemm", local)
    tangle = checkout(work, "tangle", local)
    source = xfemm / "cfemm"
    output = work / "build"
    flags = [
        "-DCMAKE_BUILD_TYPE=Release",
        "-DTANGLE_PROVIDER=local",
        f"-DTANGLE_SOURCE_DIR={tangle}",
        "-DTRIANGLE_PROVIDER=force-builtin",
        "-DXFEMM_MESHER_BACKEND=Triangle",
    ]
    command(["cmake", "-S", source, "-B", output, *flags])
    command(
        ["cmake", "--build", output, "--target", "femmcli-bin", "--parallel", jobs], timeout=1200
    )
    solver = source / "bin/femmcli"
    build_hash = sha(solver)
    info = dict(
        sources=REPOSITORIES,
        config=flags,
        cmake=version,
        solver_sha256=build_hash,
        identical=build_hash == ENGINE["solver_sha256"],
    )
    (work / "build.json").write_bytes(dump(info))
    print("CLI", solver)
    print("SHA-256", build_hash)
    if not info["identical"]:
        print("Different binary. For an independent run use --other-build and retain this hash.")
    return solver


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument(
        "--sources", type=Path, help="offline directory with xfemm and tangle Git checkouts"
    )
    g.add_argument(
        "--download", action="store_true", help="fetch the two pinned upstream revisions"
    )
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    a = p.parse_args()
    build(a.output.resolve(), a.jobs, a.sources)
