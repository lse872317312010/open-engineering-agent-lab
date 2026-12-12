"""Pre-registered paired control experiment. Angles are mechanical."""

import sys
from dataclasses import dataclass
from functools import partial
from itertools import product
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hu_inertia"))

from design import CFG, PERIOD, SPEC, START, bind_sources, check, offsets, read, sha, write  # noqa: E402,F401
from drive import simulate  # noqa: E402
from run_design import PacketPI, PacketStack  # noqa: E402
from simulate import expose_table, use_field  # noqa: E402

CONTRACT = HERE / "contract.json"
PLAN = read(CONTRACT)
FOLLOWUP = HERE / "response.json"
REG = read(FOLLOWUP)
TICKS = round(PLAN["duration_ms"] / (1000 * PERIOD))
check(TICKS == 13620 and START == 620 and CFG["counter_levels"] == 4096, "clock drift")
check(
    PLAN["axes"]["inner"] == ["pi", "hu_dual"] and CFG["doi"] == "10.1109/TTE.2025.3619989",
    "algorithms",
)


@dataclass(frozen=True)
class Cell:
    packets: int
    outer: str
    inner: str
    direction: int
    start: str
    seed: int
    n: int

    @property
    def key(self):
        prefix = f"{self.start}{'f' if self.direction > 0 else 'r'}{self.seed}"
        return f"{prefix}-{self.packets}{self.outer[0]}{self.inner[0]}-{self.n}"

    @property
    def setup(self):
        fixture = REG["C"] if self.start == "C" else PLAN["starts"][self.start]
        s = {**PLAN["fixed"], **fixture}
        for k in ("initial_rad_s", "increment_rad_s"):
            s[k] *= self.direction
        return dict(s, load_nm=self.direction * PLAN["loads"][0][2], noise_seed=self.seed)

    @property
    def shifts(self):
        return offsets(self.packets) * self.setup["spacing_scale"]

    @property
    def case(self):
        return (
            self.key,
            self.setup["increment_rad_s"],
            self.inner,
            self.n,
            self.setup["deadtime_ns"] / 1e9,
        )

    @property
    def anchor(self):
        if self.outer == "feedforward":
            if (self.packets, self.inner, self.direction, self.start, self.seed) == (
                2,
                "hu_dual",
                -1,
                "A",
                721065,
            ):
                return 4020
            if (self.packets, self.inner, self.direction, self.start, self.seed) == (
                3,
                "pi",
                1,
                "B",
                382719,
            ):
                return 820
        return 0

    @property
    def witness(self):
        return (
            self.n == 2
            and self.outer == "feedforward"
            and self.inner == "hu_dual"
            and self.start == "A"
            and self.seed == 721065
        )


def cells():
    names = list(PLAN["axes"])
    rows = [Cell(**dict(zip(names, v, strict=True))) for v in product(*PLAN["axes"].values())]
    check(len(rows) == len({r.key for r in rows}) == 128, "cell count")
    return sorted(rows, key=lambda c: (not c.anchor, not c.witness, c.key))


@dataclass(frozen=True)
class Response(Cell):
    alpha_i: int

    @property
    def key(self):
        if self.start == "C":
            return super().key[:-1] + f"i{self.alpha_i}-{self.n}"
        return "G" + super().key


def followup():
    ab = [
        Response(c.packets, c.outer, c.inner, c.direction, c.start, c.seed, c.n, 200)
        for c in cells()
        if c.packets == 3 and c.outer == "pi"
    ]
    unseen = [
        Response(3, "pi", m, d, "C", s, n, a)
        for m, d, s, n, a in product(
            PLAN["axes"]["inner"],
            [-1, 1],
            REG["C"]["seeds"],
            [1, 2],
            REG["integral_bandwidth_rad_s"],
        )
    ]
    check(
        len(ab) == len(unseen) == 32 and len({c.key for c in ab + unseen}) == 64,
        "additional matrix",
    )
    return ab + unseen


def selection(block):
    if block is None:
        return cells()
    rows = followup() if block in ("G", "C") else cells()
    chosen = [c for c in rows if c.key.startswith(block)]
    check(len(chosen) == 32, "block size")
    return chosen


class TrialPI(PacketPI):
    def __init__(self, cell, table, count=TICKS):
        super().__init__(("holdout", cell.packets, 0, cell.outer, cell.n), table)
        self.steps = count
        self.setup = cell.setup
        self.w_ref = self.setup["initial_rad_s"]
        self.pi.u_i = self.pi.k_t * self.w_ref
        if isinstance(cell, Response):
            from motulator.drive.control._common import SpeedController

            self.pi = SpeedController(0.002, 100.0, alpha_i=cell.alpha_i, tau_M_max=self.pi.u_max)
            self.pi.u_i = 0.002 * cell.alpha_i * self.w_ref
        self.noise = np.random.Generator(np.random.PCG64(cell.seed)).integers(
            -1, 2, (TICKS, 4), dtype=np.int64
        )[:count]
        self.noise[0] = 0
        torque = []
        for a, b, q in PLAN["loads"]:
            check(len(torque) == a * 20, "load gap")
            torque.extend([cell.direction * q] * ((b - a) * 20))
        check(len(torque) == TICKS, "load length")
        self.load = torque[:count]


def prepare_input(sources, folder):
    bind_sources(sources)
    use_field(sources / "p9-source", CFG)
    table = folder / "plant.json"
    expose_table(sources / "plant.json.gz", table, CFG)
    return table


def scipy_anchor(cell, sources, output):
    table = prepare_input(sources, output)
    feedback = TrialPI(cell, table, cell.anchor)
    return simulate(
        cell.case,
        sources=sources,
        table_path=table,
        output=output,
        feedback=feedback,
        trace_name=cell.key + ".npz",
        adapt_table=partial(PacketStack, shifts=cell.shifts),
        load_by_tick=feedback.load,
    )
