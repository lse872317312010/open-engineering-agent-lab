"""Immutable dependencies, user request schema and run matrix for loaded pulses."""

import hashlib
import io
import itertools
import json
import math
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REGISTRATION = "46a3744a2eade9e02a3a72ce956f4bbed3a96a4c"
CONTRACT = "388f1dc7a705c7079d349573cf030cc5cb40019cd27b7d16d6f992107fa3bbd3"


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"pinned input differs: {path.name}")


verify(HERE / "contract.json", CONTRACT)
SPEC = json.loads((HERE / "contract.json").read_bytes())
for path, digest in SPEC["pins"].items():
    verify(ROOT / path, digest)

sys.path.insert(0, str(HERE.parent / "hu_speed"))
from protocol import CFG, check, read, sha  # noqa: E402,F401
from protocol import SPEC as SPEED  # noqa: E402

# isort: split
from common import BIAS  # noqa: E402
from simulate import expose_table  # noqa: E402

TS = CFG["period_s"]
RELEASE = CFG["pre_ticks"] + CFG["pulse_ticks"]
TICKS = RELEASE + CFG["recovery_ticks"]
LIMITS = {
    "angle_deg": (0, 360),
    "initial_rad_s": (-15, 15),
    "load_nm": (-0.05, 0.05),
    "winding_c": (25, 80),
    "deadtime_ns": (500, 750),
    "target_a": (-0.88, 0.88),
}


@dataclass(frozen=True)
class Point:
    fixture: str
    setup: dict
    target: float

    @property
    def fresh(self):
        return self.fixture in SPEC["fresh"]

    @property
    def key(self):
        if self.fixture == "local":
            return self.fixture
        sign = "p" if self.target > 0 else "m"
        return f"{self.fixture}-{sign}{round(abs(self.target) * 1000):04d}"


@dataclass(frozen=True)
class Cell:
    point: Point
    arm: str
    n: int

    @property
    def key(self):
        return f"{self.point.key}-{self.arm}-n{self.n}"

    @property
    def profile(self):
        return SPEC["arms"][self.arm][0]

    @property
    def tracking(self):
        return SPEC["arms"][self.arm][1]

    @property
    def case(self):
        p = self.point
        return (
            p.fixture,
            p.target,
            BIAS["candidate"],
            self.n,
            p.setup["deadtime_ns"] / 1_000_000_000,
        )

    @property
    def hz(self):
        return CFG["pole_pairs"] * self.point.setup["initial_rad_s"] / math.tau


def points():
    old = SPEED["fixtures"]
    return [Point(k, old[k], old[k]["pulse_a"]) for k in SPEC["known"]] + [
        Point(k, setup, amp) for k, setup in SPEC["fresh"].items() for amp in SPEC["target_a"]
    ]


def cells(inputs):
    for p, arm, n in itertools.product(inputs, SPEC["arms"], SPEC["refinements"]):
        yield Cell(p, arm, n)


def request(record):
    check(
        type(record) is dict
        and record.keys() == set(LIMITS) | {"schema"}
        and record["schema"] == "oeal.hu.loaded-input.v1",
        "loaded request schema",
    )
    for k, (lo, hi) in LIMITS.items():
        v = record[k]
        check(type(v) in (int, float) and lo <= v <= hi and math.isfinite(v), f"{k} range")
    check(record["angle_deg"] < 360, "angle_deg must be below 360")
    check(abs(record["target_a"]) >= 0.1, "target_a below 100 mA")
    check(type(record["deadtime_ns"]) is int, "whole ns deadtime_ns")
    return Point("local", {k: record[k] for k in LIMITS if k != "target_a"}, record["target_a"])


def extract(folder):
    """Only extract named controller, carrier and field dependencies from the historical kit."""
    folder.mkdir()
    required = {
        **read(HERE.parent / "hu_motion/inputs.json"),
        **read(HERE.parent / "hu_speed/controller-files.json"),
        **{
            "p9-source/" + k: v for k, v in read(ROOT / "benchmarks/hu_field/p9-files.json").items()
        },
        "hu-source/benchmarks/reproduce_hu_fscd.py": CFG["hu_source_sha256"],
    }
    with (
        zipfile.ZipFile(HERE.parent / "hu_refinement/refinement.zip") as z,
        zipfile.ZipFile(io.BytesIO(z.read("replay.zip"))) as nested,
    ):
        for key, digest in required.items():
            file = folder / key
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(nested.read(key))
            verify(file, digest)
        gz = folder / "plant.json.gz"
        gz.write_bytes(nested.read(gz.name))
        expose_table(gz, folder / "plant.json", CFG)
