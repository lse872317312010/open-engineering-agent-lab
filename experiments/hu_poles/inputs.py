"""Read-only adapters for the registered #103, #117 and P7 clock evidence."""

import hashlib
import io
import json
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTRACT_HASH = "a0dda89f8e7d291b6b152b819d280843c3a0c067f799985dfca13e3ec6af6b8f"
MEMBERS_HASH = "4e64c4f3f91306321cc778135debc7491ba818e859e1a076b0f4106c8244659e"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verified(raw, expected, name):
    require(hashlib.sha256(raw).hexdigest() == expected, "source digest: " + name)
    return raw


def config():
    return json.loads(verified((HERE / "contract.json").read_bytes(), CONTRACT_HASH, "contract"))


def read_inputs(cfg, unpacked=None):
    """The compact kit supplies exactly the same members, verified before use."""
    inventory = json.loads(verified((HERE / "members.json").read_bytes(), MEMBERS_HASH, "members"))
    records = {}
    for rel, digest in cfg["sources"]["sha256"].items():
        if rel not in inventory:
            verified((ROOT / rel).read_bytes(), digest, rel)
            continue
        members = inventory[rel]
        if unpacked is None:
            packed = verified((ROOT / rel).read_bytes(), digest, rel)
            with zipfile.ZipFile(io.BytesIO(packed)) as z:
                items = {m: z.read(m) for m in members}
        else:
            items = {m: (unpacked / m).read_bytes() for m in members}
        for m, sha in members.items():
            require(m not in records, "duplicate source key")
            records[m] = verified(items[m], sha, m)
            if m.startswith("src/"):
                verified((ROOT / m).read_bytes(), sha, m)
    return records


def check_clock(profile, z, plan, clock):
    """Audit all saved second-slot owners, comparisons, and aperture times."""
    clock.schedule(profile, z)
    n = plan["ticks"]
    k = np.arange(n)
    missed = z["missed"].astype(bool)
    require(len(missed) == n and not missed[0], "first owner")
    require(np.array_equal(z["owner"], k - missed), "wrong latch owner")
    require(np.array_equal(z["slot"], 1 + missed), "wrong slot")
    ages = k * plan["tick_ns"] - z["adc_time_ns"]
    require(ages[0] == plan["startup_age_ns"], "startup aperture")
    require(np.all(ages[1:] == plan["half_ns"]), "unsupported aperture")
    changed = np.zeros(n, dtype=bool)
    for p in "abc":
        active = z["u1" + p].copy()
        active[missed] = z["u2" + p][k[missed] - 1]
        require(np.array_equal(active, z["latch_" + p]), "wrong active compare")
        changed |= z["latch_" + p] != z["u1" + p]
    return missed, dict(
        ticks=n,
        held=int(missed.sum()),
        changed=int(changed.sum()),
        tied=int(np.count_nonzero(z["slack_ns"] == 0)),
        first_hold=int(np.argmax(missed)) if missed.any() else None,
        held_sha256=hashlib.sha256(missed.astype("u1").tobytes()).hexdigest(),
        first_age_ns=int(ages[0]),
        regular_age_ns=int(ages[1]),
    )


@dataclass
class Sources:
    cfg: dict
    records: dict

    def __post_init__(self):
        recovery = ROOT / "benchmarks" / "hu_recovery"
        timing = ROOT / "experiments" / "hu_timing"
        sys.path[:0] = [str(recovery), str(timing)]
        import clock_check
        import fixture
        import run
        import verify

        for mod, directory in (
            (clock_check, timing),
            (fixture, recovery),
            (run, recovery),
            (verify, recovery),
        ):
            require(Path(mod.__file__).resolve().parent == directory, "incorrect source module")
        self.producer = run
        self.verifier = verify
        self.fixture = fixture
        self.clock = clock_check
        self.base = fixture.read(fixture.CONTRACT)
        require(self.base["hu_source_commit"] == self.cfg["sources"]["hu_commit"], "paper version")
        require(self.base["doi"] == self.cfg["doi"], "wrong paper")
        with tempfile.TemporaryDirectory() as tmp:
            name = "hu-source/benchmarks/reproduce_hu_fscd.py"
            path = Path(tmp) / name
            path.parent.mkdir(parents=True)
            path.write_bytes(self.records[name])
            self.hu = run.upstream(path.parents[1], self.base)
        self.original = json.loads(self.records["expected/tick-jacobians.json"])

    def loop(self, hz, scale, gain):
        base = self.base
        case = self.hu.Case(
            base["resistance_ohm"],
            base["nominal_inductance_h"],
            hz,
            base["period_s"],
            base["halves_per_tick"],
            base["delay_halves"],
        )
        # The raw dual mode never consumes the PI tuning or tracking coefficient.
        mode = self.cfg["spectra"]["mode"]
        loop = self.producer.Loop(self.hu, base, case, scale, mode, 1000.0)
        if gain != base["paper_gain"]:
            loop.hu_gain *= gain / base["paper_gain"]
        ref = self.verifier.Reference(dict(base, paper_gain=gain), hz, scale, mode, 1000.0)
        return loop, ref

    def clock_record(self, profile):
        member = self.cfg["clocks"]["wave_member"].format(profile=profile)
        with np.load(io.BytesIO(self.records[member]), allow_pickle=False) as z:
            return dict(z)

    def sequence(self, profile):
        return check_clock(profile, self.clock_record(profile), self.cfg["clocks"], self.clock)
