"""Deterministic one-device test fixtures for the pinned TI model and ngspice 41."""

import itertools
import json

from acquisition import (
    BASE,
    CONTROL,
    DIRECT,
    FINISH,
    PLAN,
    ROOT,
    SELECTOR,
    check,
    gate_hint,
    verified,
)

LADDER = json.loads(
    verified(
        (ROOT / "conditioning.json").read_bytes(),
        "ccd0684ef84a7a822daf5163edc2936fc431f7ddaf3fd350f0aa86579997d890",
        "convergence settings",
    )
)["candidates"]
CHARGE = ["1e-5", "1e-10", "1e-7"]

SW = PLAN["switch"]
STEPS = SW["max_steps_ps"]
DUT = "Xuut d g 0 CSD17313Q2"
CHANNELS = ("time_ns", "drain_v", "gate_v", "command_v", "drain_a", "gate_a")


def cases():
    levels = SW["sensitivity"]
    return [
        dict(
            key=f"m{round(i * 1000):04}_v{round(v * 10)}_r{rg:02}_t{edge}",
            target_a=i,
            supply_v=v,
            load_ohm=v / i,
            gate_ohm=rg,
            gate_v=SW["gate_v"],
            edge_ns=edge,
            anchor=(i, v, rg, edge) == (4, 15, 2, 1),
        )
        for i, v, rg, edge in itertools.product(
            levels["id_target_a"],
            levels["vdd_v"],
            levels["external_rg_ohm"],
            levels["source_edge_ns"],
        )
    ]


def circuit(lines, instruction, outputs, tolerances=None):
    opts = BASE
    if tolerances:
        rt, ab, vn = tolerances
        opts = opts.replace(
            "reltol=1e-7 abstol=1e-12 vntol=1e-9", f"reltol={rt} abstol={ab} vntol={vn}"
        )
    return (
        opts
        + "\n".join(lines)
        + "\n"
        + CONTROL
        + instruction
        + "\n"
        + SELECTOR
        + "\nwrdata data.dat "
        + outputs
        + "\n"
        + FINISH
    )


def tran(ps, stop_ns):
    check(ps in STEPS, "unregistered timestep")
    return f"tran {ps}p {stop_ns}n 0 {ps}p"


def netlist(cell, ps, rung=0):
    check(type(rung) is int and 0 <= rung < len(LADDER), "unregistered SPICE settings")
    check(cell in cases(), "unknown switch fixture")
    rg, bus, load = cell["gate_ohm"], cell["supply_v"], cell["load_ohm"]
    edge, gate = cell["edge_ns"], cell["gate_v"]
    return circuit(
        [
            f"Vbus bus 0 {bus}",
            f"Rload bus d {load:.17g}",
            f"Vcmd cmd 0 PULSE(0 {gate} 25n {edge}n {edge}n {100 - edge}n 200n)",
            f"Rg cmd g {rg}",
            DUT,
        ],
        tran(ps, 400),
        "v(d) v(g) v(cmd) i(vbus) i(vcmd)",
        LADDER[rung],
    )


def anchors():
    """Fixed landmarks. Retain the actual AC port currents, not just magnitudes."""
    for key, vg in [("r3_mohm", 3), ("r45_mohm", 4.5), ("r8_mohm", 8), ("vsd_v", 0)]:
        yield (
            key,
            circuit(
                [
                    DIRECT,
                    gate_hint(vg),
                    f"Vgg g 0 {vg}",
                    "Itest 0 d DC 0",
                    DUT,
                ],
                "dc itest 0 4 0.01" if vg else "dc itest 0 -4 -0.01",
                "v(d) v(g)",
            ),
        )
    yield (
        "threshold_v",
        circuit(
            [DIRECT, "Vg bus 0 0", "Vdr bus d 0", "Xuut d bus 0 CSD17313Q2"],
            "dc vg 0 2 .0005",
            "i(vdr) v(d) v(bus)",
        ),
    )
    yield (
        "threshold_check",
        circuit(
            [
                DIRECT,
                ".nodeset v(d)=1.2 v(xuut.11)=1.2 v(xuut.10)=1.2",
                "Itest 0 d DC 250u",
                "Xuut d d 0 CSD17313Q2",
            ],
            "op",
            "v(d)",
            CHARGE,
        ),
    )
    for high in ("drain", "gate"):
        yield (
            high + "_ac",
            circuit(
                [
                    f"Vd d 0 DC 15 AC {int(high == 'drain')}",
                    f"Vg g 0 DC 0 AC {int(high == 'gate')}",
                    DUT,
                ],
                "ac lin 1 1Meg 1Meg",
                "i(vd) i(vg) v(d) v(g)",
            ),
        )
    for ps in STEPS:
        yield (
            f"qoss_{ps}",
            circuit(
                ["Vd d 0 PWL(0 0 10n 0 1010n 13.5 1020n 13.5)", "Vg g 0 0", DUT],
                tran(ps, 1020),
                "v(d) v(g) i(vd) i(vg)",
                CHARGE,
            ),
        )
        yield (
            f"qg_{ps}",
            circuit(
                [
                    "Bload 0 d I=min(4,(15-v(d))/1m)",
                    "Igate 0 drive PWL(0 0 10n 0 11n 1m)",
                    "Rinit drive 0 1G",
                    "Vmeter drive g 0",
                    DUT,
                ],
                tran(ps, 3000),
                "v(d) v(g) i(vmeter)",
                CHARGE,
            ),
        )
