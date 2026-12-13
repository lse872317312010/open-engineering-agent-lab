"""The public SPMSM_001 field experiment. Validate every pinned dependency before use."""

import hashlib
import io
import json
import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PERIOD = HERE.parent / "hu_period_work"
REGISTRATION = "de705d303ca40f64afa5352ec4bdc64ca0d9ec57"
CONTRACT = "b09a6867a231a940f6adcf180389fa47694e625e568e02b469f591294dee93d5"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pinned_data(path, expected):
    raw = path.read_bytes()
    check(
        hashlib.sha256(raw).hexdigest() == expected,
        "pinned input differs: " + str(path),
    )
    return raw


SPEC = json.loads(pinned_data(HERE / "contract.json", CONTRACT))
for name, value in SPEC["pins"].items():
    pinned_data(ROOT / name, value)

sys.path[:0] = [str(PERIOD), str(ROOT / "src")]
import period_scope as open_circuit  # noqa: E402
from native_store import read_request  # noqa: E402,F401
from period_scope import digest, dump, pinned, read, require, sha  # noqa: E402,F401

from oeal import transforms  # noqa: E402

pinned(Path(transforms.__file__), SPEC["pins"]["src/oeal/transforms.py"])
STUDY = SPEC["design"]
PROGRAM = SPEC["program"]
LIMITS = SPEC["limits"]
REF = open_circuit.ENGINE
STEP = STUDY["steps_deg"]
ZERO = PROGRAM["zero_rad"]
P = PROGRAM["pole_pairs"]
STACK = PROGRAM["stack_m"] / PROGRAM["depth_m"]
D = STUDY["d_a"]
Q = STUDY["q_a"]
SOLVER = PROGRAM["solver_sha256"]
ORIGIN = REF["origin_deg"]
GRID = "grid0-open"
INPUT = "oeal.hu.excited-input.v1"
check(
    PROGRAM["calibrated_sha256"] == REF["plant_sha256"] and SOLVER == REF["solver_sha256"],
    "P9 inputs",
)
check((P, STACK, GRID, ORIGIN) == (4, 0.05, "grid0-open", 22.5), "geometry")


@dataclass(frozen=True)
class Point:
    key: str
    role: str
    angle_deg: float
    id_a: float
    iq_a: float

    @property
    def theta(self):
        return math.radians(self.angle_deg)

    @property
    def frame(self):
        return ZERO + P * self.theta

    @property
    def currents(self):
        if self.id_a == self.iq_a == 0:
            return (0.0, 0.0, 0.0)
        return transforms.inverse_clarke(*transforms.inverse_park(self.id_a, self.iq_a, self.frame))

    @property
    def retain(self):
        return self.role == "probe" or (
            self.role == "knot"
            and self.angle_deg in STUDY["retained_deg"]
            and [self.id_a, self.iq_a] in STUDY["retained_dq_a"]
        )

    @property
    def coord(self):
        return self.angle_deg, self.id_a, self.iq_a


def request(raw):
    check(type(raw) is dict and raw.get("schema") == INPUT, "input schema")
    if raw.get("kind") == "table":
        check(set(raw) == {"schema", "kind", "step_deg", "holdout"}, "table fields")
        check(
            type(raw["step_deg"]) in (int, float) and raw["step_deg"] in STEP,
            "table spacing",
        )
        check(type(raw["holdout"]) is bool, "holdout flag")
    else:
        check(
            raw.get("kind") == "probe"
            and set(raw) == {"schema", "kind", "angle_deg", "id_a", "iq_a"},
            "probe fields",
        )
        for k, lo, hi in (
            ("angle_deg", 0, 90),
            ("id_a", D[0], D[-1]),
            ("iq_a", Q[0], Q[-1]),
        ):
            value = raw[k]
            check(type(value) in (int, float) and lo <= value <= hi, "domain " + k)
    return raw


def points(local=None):
    if local is not None and request(local)["kind"] == "probe":
        return [
            Point(
                "probe",
                "probe",
                *(float(local[k]) for k in ("angle_deg", "id_a", "iq_a")),
            )
        ]
    stride = 1 if local is None else round(4 * local["step_deg"])
    rows = [
        Point(f"a{i:03}-{d}{q}", "knot", i / 4, D[d], Q[q])
        for i, d, q in product(range(0, 361, stride), range(3), range(3))
    ]
    if local is None or local["holdout"]:
        rows.extend(
            Point(
                f"h{i:03}-{d}{q}",
                "test",
                angle,
                STUDY["test_d_a"][d],
                STUDY["test_q_a"][q],
            )
            for (i, angle), d, q in product(enumerate(STUDY["test_deg"]), range(3), range(3))
        )
    check(
        len({r.key for r in rows}) == len({r.coord for r in rows}) == len(rows),
        "duplicate points",
    )
    if local is None:
        check(
            len(rows) == STUDY["nodes"] + STUDY["test_count"] and sum(r.retain for r in rows) == 9,
            "registered count",
        )
    return rows


@lru_cache(maxsize=1)
def legacy():
    _, plant = open_circuit.files()
    check(
        plant["electrical_zero_rad"] == ZERO
        and plant["model_sha256"] == REF["grids"][0]
        and plant["xfemm_sha256"] == SOLVER,
        "P9 motor mismatch",
    )
    lookup = {(r["angle_deg"], r["id_a"], r["iq_a"]): r for r in plant["points"]}
    check(
        len(lookup) == len(plant["points"]) == 819
        and list(lookup) == list(product(range(91), D, Q)),
        "calibration order",
    )
    return lookup


def load_plant(folder):
    """Extract only known P9 dependencies. No additional model or controller is implemented here."""
    code = open_circuit.files()[0]
    del code["p7_cogging_scan.py"]
    expected = read(ROOT / "benchmarks/hu_field/p9-files.json")
    with (
        ZipFile(open_circuit.TABLE_INPUT) as archive,
        ZipFile(io.BytesIO(archive.read("replay.zip"))) as inner,
    ):
        for fname in ("p7_cycle_plant.py", "p7_local_field_table.py"):
            index = "benchmarks/" + fname
            data = inner.read("p9-source/" + index)
            check(digest(data) == expected[index], "field library " + index)
            code[fname] = data
    models = open_circuit.models()
    for k, body in {**code, PROGRAM["input"]: models[PROGRAM["input"]]}.items():
        f = folder / k
        f.parent.mkdir(exist_ok=True, parents=True)
        with f.open("xb") as out:
            out.write(body)
    names = [k[:-3] for k in code]
    previous = {k: sys.modules.pop(k) for k in names if k in sys.modules}
    sys.path.insert(0, str(folder))
    try:
        import p7_cycle_plant as field

        for k, blob in code.items():
            pinned(Path(sys.modules[k[:-3]].__file__), digest(blob))
        check(
            list(field.D) == D
            and list(field.Q) == Q
            and field.GRID == GRID
            and field.POLE_PAIRS == P,
            "P9 axes",
        )
        return field
    finally:
        for k in names:
            sys.modules.pop(k, None)
        sys.modules.update(previous)
        sys.path.pop(0)
