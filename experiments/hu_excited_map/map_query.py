"""Preserve the original P9 solve. Re-open a native solution with a separate read-only query."""

import subprocess
from pathlib import Path

from map_scope import HERE, check, legacy, pinned_data

PRIOR = pinned_data(HERE / "p9-query.lua", legacy()[0, -0.6, -1.5]["query_sha256"])
MARK = b"mi_loadsolution()\n"
HEAD, TAIL = PRIOR.split(MARK)
check(
    HEAD.count(b"mi_analyze") == 1 and TAIL.count(b"mo_close()") == 1,
    "original solve query",
)

POST = (
    b'open("trial.fem")\n'
    + MARK
    + TAIL.replace(
        b"mo_close()",
        rb"""mo_groupselectblock()
domain=mo_blockintegral(2)
band=mo_gapintegral("bc_ag2",2)
gap=mo_gapintegral("bc_ag2",0)
write(format("MAP %.17g %.17g %.17g\n",gap,domain,band))
mo_close()""",
    )
)
check(
    b"mi_analyze" not in POST and POST.count(b"mi_loadsolution") == 1,
    "post must not resolve",
)


def reopen(folder, solver):
    path = Path(folder)
    with (path / "read.lua").open("xb") as stream:
        stream.write(POST)
    run = subprocess.run(
        [str(solver.resolve()), "--quiet", "--lua-script", "read.lua"],
        cwd=path,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=90,
    )
    with (path / "read.log").open("xb") as stream:
        stream.write(run.stdout)
    run.check_returncode()
    return run.stdout
