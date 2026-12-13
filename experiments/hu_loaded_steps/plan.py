"""Bind the two parent libraries before import and enumerate immutable grid comparisons."""

import hashlib
import itertools
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = HERE.parent / "hu_load_prediction"
PACKAGE = BASE / "hu-load-prediction.zip"
FREEZE = "519bca1bfd5b7b1ba341aa342751617323341aa4"
REG = "5067470d304ac9be2e28b6ac7f07913a16c9473511bc0f287226011a338bfbf1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError("unexpected digest " + path.name)
    return raw


STUDY = json.loads(pin(HERE / "contract.json", REG))
for name, sha256 in STUDY["pins"].items():
    pin(ROOT / name, sha256)
with ZipFile(PACKAGE) as package:
    for name in package.namelist():
        if name.startswith("experiments/hu_load_prediction/") and name.endswith(".py"):
            pin(ROOT / name, digest(package.read(name)))

sys.path[:0] = [str(BASE), str(HERE.parent / "hu_replay")]
import isolates as prior  # noqa: E402
from design import Cell, check, points, read, request  # noqa: E402

RAW = BASE / "evidence/raw"
GOAL = read(RAW / "report.json")
BY_KEY = {r["key"]: r for r in GOAL["records"]}
PROFILES = STUDY["profiles"]
LEVELS = STUDY["levels"]
PAIRS = prior.interventions(None)
SELECTED = STUDY["diagnostic"]


@dataclass(frozen=True)
class Trial:
    cell: Cell
    donor: Cell | None = None
    role: str = "natural"

    @property
    def key(self):
        if self.donor is None:
            return self.cell.key
        c = self.cell
        low = min(c.n, self.donor.n)
        return f"{c.point.key}-{c.arm}-{low}to{2 * low}-{self.role}"

    @property
    def inherited(self):
        return self.donor is None and self.cell.n <= 2 and self.cell.point.key != "local"


def prior_selection():
    chosen = {}
    for arm in PROFILES:
        result = []
        for fixture in ("ember", "dusk", "cross"):
            kept = [
                q
                for q in GOAL["refinements"]
                if q["input"].startswith(fixture + "-") and q["arm"] == arm
            ]
            check(len(kept) == 4 and all(q["complete"] for q in kept), "missing prior refinements")
            result.append(max(kept, key=lambda r: r["peak_tick_delta_a"])["input"])
        chosen[arm] = result
    check(chosen == SELECTED, "diagnostic selection")
    return chosen


def groups(local=None):
    entries = [request(local)] if local is not None else points()
    return list(itertools.product(entries, PROFILES))


def roles(p, arm, n):
    check(n in (1, 2, 4) and arm in PROFILES, "unknown treatment")
    a, d = Cell(p, arm, n), Cell(p, arm, 2 * n)
    peers = dict(A=Trial(a), D=Trial(d))
    if p.key in SELECTED[arm] or p.key == "local":
        peers.update(R=Trial(d, a, "R"), B=Trial(d, a, "B"), C=Trial(a, d, "C"))
    return peers


def trials(p, arm):
    for n in LEVELS:
        yield Trial(Cell(p, arm, n))
    for n, m in PAIRS:
        pair = roles(p, arm, n)
        check(pair["D"].cell.n == m, "grid ordering")
        yield from (t for t in pair.values() if t.donor is not None)


def all_trials(local=None):
    prior_selection()
    return [t for p, arm in groups(local) for t in trials(p, arm)]
