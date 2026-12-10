"""Drive the public locked-rotor FE flux table using the unchanged delayed controller loop."""

import argparse
import gzip
import itertools
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "benchmarks/hu_recovery"))
from fixture import CONTRACT, check, read, sha, write  # noqa: E402
from run import Loop, calibrate, upstream  # noqa: E402

CONTEXT = HERE / "contract.json"
FIELD_COLUMNS = (
    "field_t_s",
    "field_id_a",
    "field_iq_a",
    "flux_d_wb",
    "flux_q_wb",
    "torque_nm",
    "gap_radial_t",
    "gap_tangent_t",
)


def name(angle, target, mode, refine):
    return f"deg{angle:g}_{mode}_{target:+.2f}A_n{refine}"


def use_field(p9, contract):
    sources = read(HERE / "p9-files.json")
    check(
        contract["p9_commit"] == "85c2322c3c9c6e2766e8f3e15cf7325fea71b1c7",
        "unregistered public field revision",
    )
    for file, expected in sources.items():
        check(sha(p9 / file) == expected, f"public field implementation differs: {file}")
    sys.path.insert(0, str(p9 / "benchmarks"))
    sys.path.insert(0, str(ROOT / "src"))


def expose_table(source, target, cfg):
    data = source.read_bytes()
    target.write_bytes(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
    check(sha(target) == cfg["table_sha256"], "public FE table checksum differs")


class FieldLoop(Loop):
    def attach(self, table, angle, substeps, cfg):
        from p9_target_loop import MotorState, current_tangent, field_step

        from oeal.transforms import clarke, inverse_park, park

        self.clarke, self.inverse_park, self.park = clarke, inverse_park, park
        self.step = field_step
        self.table = table
        self.frame = table.zero + math.radians(angle) * cfg["pole_pairs"]
        self.substeps = substeps
        self.r = cfg["resistance_ohm"]
        self.field_rows = []
        theta = math.radians(angle)
        zero = np.zeros(2)
        self.state = MotorState(zero, theta, 0.0, table.sample(zero, theta))
        self.tangent = current_tangent(table, self.state)
        self.record(0.0)

    def record(self, t):
        d, q = self.park(*self.state.current_ab_a, self.frame)
        fd, fq = self.park(*self.clarke(*self.state.field.flux_abc_wb)[:2], self.frame)
        self.field_rows.append(
            (t, d, q, fd, fq, self.state.field.torque_nm, *self.state.field.gap_b_t)
        )
        return complex(d, q)

    def hold(self, current, word, t):
        voltage = self.inverse_park(word.sent.real, word.sent.imag, self.frame)
        alpha, beta, duty = self.hu.average_svpwm(*voltage, self.bus)
        voltage = np.array([alpha, beta])
        physical = complex(*self.park(*voltage, self.frame))
        previous = complex(*self.park(*self.state.current_ab_a, self.frame))
        check(abs(previous - current) < 1e-12, "field state continuity lost")
        dt = self.actual.h / self.substeps
        for k in range(self.substeps):
            self.state, _, _ = self.step(
                self.table,
                self.state,
                t + k * dt,
                dt,
                voltage,
                0,
                self.tangent,
                resistance=self.r,
                locked_rotor=True,
            )
            end = self.record(t + (k + 1) * dt)
        return end, physical, duty


def run(hu_source, p9, table_file, output):
    cfg0, cfg = read(CONTRACT), read(CONTEXT)
    hu = upstream(hu_source.resolve(), cfg0)
    use_field(p9.resolve(), cfg)
    from p9_target_loop import MODEL_ZERO, CyclePlant

    check(not output.exists(), "choose a new output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    model = {**cfg0, **cfg}
    nominal, tune, bandwidth = calibrate(hu, model, 0)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        table_path = Path(tmp) / "plant.json"
        expose_table(table_file, table_path, cfg)
        table = CyclePlant(table_path, MODEL_ZERO)
        folder = Path(tmp) / "results"
        folder.mkdir()
        manifest = {}
        for angle, target, mode, n in itertools.product(
            cfg["angles_deg"], cfg["pulse_q_a"], cfg["controllers"], cfg["half_step_refinements"]
        ):
            loop = FieldLoop(hu, model, nominal, 1.0, mode, tune)
            loop.attach(table, angle, n, cfg)
            z = loop.pulse(model, target)
            z.update(zip(FIELD_COLUMNS, np.asarray(loop.field_rows, dtype="<f8").T, strict=True))
            file = name(angle, target, mode, n) + ".npz"
            np.savez_compressed(folder / file, **z)
            manifest[file] = sha(folder / file)
        write(
            folder / "manifest.json",
            dict(
                contract_sha256=sha(CONTEXT),
                files=manifest,
                nominal_bandwidth_hz=bandwidth,
                matched_pi_rate_rad_s=tune,
                p9_commit=cfg["p9_commit"],
            ),
        )
        folder.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for flag in ("hu-source", "p9", "table", "output"):
        cli.add_argument("--" + flag, type=Path, required=True)
    a = cli.parse_args()
    run(a.hu_source, a.p9, a.table, a.output)
