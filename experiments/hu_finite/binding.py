"""Pinned inputs and ownership of the frozen grids. No plant or control logic."""

import hashlib
import io
import itertools
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DIGEST = "6478900731cfc74430cc0bd68b3653d0999b2b0d635caca5e35657305fe28c22"
ARCHIVE = "benchmarks/assets/t3-fscd-recovery/replay.zip"
POLES = HERE.parent / "hu_poles"
RECOVERY = ROOT / "benchmarks" / "hu_recovery"


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    require(sha(data) == expected, "incorrect SHA-256: " + str(path))
    return data


def dump(path, payload):
    with path.open("x", encoding="utf-8") as f:
        json.dump(payload, f, allow_nan=False, indent=2)
        f.write("\n")


PLAN = json.loads(checked(HERE / "contract.json", DIGEST))
for name, checksum in PLAN["source_sha256"].items():
    checked(ROOT / name, checksum)
PARENT = json.loads((POLES / "contract.json").read_bytes())
for name, checksum in PARENT["sources"]["sha256"].items():
    if not name.endswith(".zip"):
        checked(ROOT / name, checksum)
BASE = json.loads((RECOVERY / "contract.json").read_bytes())
TRACKING = json.loads((RECOVERY / "tracking-contract.json").read_bytes())
SPANS = json.loads((RECOVERY / "return-contract.json").read_bytes())
BUDGET = PLAN["checks"]
require(BASE["doi"] == PLAN["doi"] == PARENT["doi"], "paper mismatch")
require(BASE["period_s"] == 50e-6 and BASE["halves_per_tick"] == 2, "clock")
require(BASE["paper_gain"] == 0.4 and BASE["delay_halves"] == 1, "regulator")
require(BASE["bus_v"] == 48 and BASE["nominal_inductance_h"] == 8e-4, "base plant")
require(
    all(BUDGET[k] == BASE["checks"][k] for k in ("hold_current_a", "command_v", "duty_abs")),
    "parent gates",
)
require(
    TRACKING["tail_fraction_of_pulse"] == 0.25
    and TRACKING["signed_tail_relative_tolerance"] == 0.10,
    "pulse gates",
)


def members():
    selected = json.loads((POLES / "members.json").read_bytes())[ARCHIVE]
    folder = HERE / "members"
    if folder.is_dir():
        records = {k: checked(folder / k, v) for k, v in selected.items()}
    else:
        data = checked(ROOT / ARCHIVE, PARENT["sources"]["sha256"][ARCHIVE])
        with ZipFile(io.BytesIO(data)) as archive:
            records = {k: archive.read(k) for k in selected}
    for key, expected in selected.items():
        require(sha(records[key]) == expected, "invalid member: " + key)
        if key.startswith("src/"):
            checked(ROOT / key, expected)
    return records


def sources():
    sys.path.insert(0, str(POLES))
    import inputs

    require(Path(inputs.__file__).resolve() == POLES / "inputs.py", "source adapter")
    return inputs.Sources(inputs.config(), members())


def independent():
    sys.path.insert(0, str(RECOVERY))
    import verify

    require(Path(verify.__file__).resolve() == RECOVERY / "verify.py", "reference")
    return verify


@dataclass(frozen=True)
class Task:
    group: str
    hz: float
    scale: float
    target_a: float
    pulse_ticks: int
    recovery_ticks: int
    bias: str
    profile: str
    age_ns: int
    predicted: bool

    @property
    def release(self):
        return BASE["pre_ticks"] + self.pulse_ticks

    @property
    def ticks(self):
        return self.release + self.recovery_ticks

    def fields(self):
        return asdict(self)


def grid():
    result = {}
    for d in PLAN["design"]:
        profiles = PLAN["profiles"] if d["profiles"] == "all" else d["profiles"]
        cases = itertools.product(d["hz"], d["scale"], d["target_a"], profiles)
        for j, (hz, scale, target, profile) in enumerate(cases):
            key = d["name"] + f"-{j:03d}"
            result[key] = Task(
                d["name"],
                hz,
                scale,
                target,
                d["pulse_ticks"],
                d.get("recovery_ticks", BASE["recovery_ticks"]),
                d["bias"],
                profile,
                *PLAN["profiles"][profile],
            )
    require(
        {g: sum(t.group == g for t in result.values()) for g in PLAN["totals"]} == PLAN["totals"],
        "lost cases",
    )
    return result
