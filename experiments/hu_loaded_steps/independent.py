"""Read only physical endpoints, then verify the actual or intervened sensor path.

Use the original independent plant and controller checks. Each private copy has
one substitution point and lasts for the duration of a single inspection.
"""

import importlib.util
import math
from zipfile import ZipFile

import numpy as np
from plan import BY_KEY, check, prior

# isort: split
import audit
import review
from common import same_report
from design import CFG, TICKS, TS
from review import EDGE_FIELDS, HALF_FIELDS, INTS, TICK_FIELDS

PHYSICAL_TICK = {"id_a", "iq_a", "theta_rad", "speed_rad_s", "bus_v"}
PHYSICAL_HALF = {"applied_alpha_v", "applied_beta_v"}


def read_npz(path, n):
    expected = TICK_FIELDS + HALF_FIELDS + EDGE_FIELDS
    check(n in (1, 2, 4, 8), "refinement")
    # Four comparison intervals plus at most four blanking boundaries per half.
    # Retain the parent safety margin, but scale the cap by the actual subdivision.
    limit = 2 * TICKS * 16 * n
    with ZipFile(path) as zipped:
        entries = zipped.infolist()
        check(
            len(entries) == len(expected)
            and {f.filename for f in entries} == {k + ".npy" for k in expected},
            "signal manifest",
        )
        check(all(f.file_size <= 512 + 8 * limit for f in entries), "oversized channel")
    with np.load(path, allow_pickle=False) as raw:
        z = dict(raw)
    count = len(z["edge_end_s"])
    check(0 < count <= limit and count % n == 0, "invalid integration count")
    for fields, size in ((TICK_FIELDS, TICKS), (HALF_FIELDS, 2 * TICKS), (EDGE_FIELDS, count)):
        for key in fields:
            x = z[key]
            check(
                x.shape == (size,)
                and x.dtype == np.dtype("<i4" if key in INTS else "<f8")
                and np.isfinite(x).all(),
                "invalid series " + key,
            )
    return z


def isolated(module):
    spec = importlib.util.spec_from_file_location("isolated_" + module.__name__, module.__file__)
    instance = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(instance)
    return instance


def repeated_rails(z, case, donor):
    """Original gate clock + independent reconstruction of unconstrained bits."""
    phases = np.column_stack([z["edge_i" + p + "_a"] for p in "abc"])
    previous = np.vstack((np.zeros(3), phases[:-1]))
    desired = audit.unpack(z["edge_cmd"])
    blank = audit.unpack(z["edge_blank"])
    natural = audit.encode(np.where(blank & (previous != 0), previous < 0, desired))
    phase, before, _ = audit.gates({**z, "edge_rails": natural}, case)
    expected = prior.rails_expected(donor["edge_rails"], natural, z["edge_blank"])
    check(np.array_equal(z["edge_rails"], expected), "different imposed rails")
    return phase, before, audit.unpack(expected)


def check_donor(z, donor):
    for k in TICK_FIELDS + HALF_FIELDS:
        if k not in PHYSICAL_TICK | PHYSICAL_HALF:
            check(np.array_equal(z[k], donor[k]), "receiver drift " + k)


def inspect(z, t, sources, donor=None):
    check((donor is None) == (t.donor is None), "missing or unexpected donor")
    if t.inherited:
        # Also preserves the six n1/n2 x two historical profiles of #142.
        return review.inspect(z, t.cell, sources)
    local = isolated(review)
    # The speed experiment predates these grids and interventions. Never
    # compare a new path to a non-existent historical record.
    local.SPEC = {**local.SPEC, "known": []}
    local.field = review.field
    local.calibration = review.calibration
    if donor is not None:
        check_donor(z, donor)

        def sensor(row, *args):
            # All digital columns are the receiver's. The aperture comes
            # from the donor's physical edges, including its own bus voltage.
            return review.measurements({**row, **{k: donor[k] for k in EDGE_FIELDS}}, *args)

        local.measurements = sensor
        if t.role == "R":
            plant = isolated(audit)
            plant.gates = lambda row, case: repeated_rails(row, case, donor)
            local.audit_physics = plant.audit_physics
    return local.inspect(z, t.cell, sources)


def observed(z, point):
    """Rebuild the inputs of the converter, independently from the callback."""
    end = np.searchsorted(z["edge_half"], np.maximum(0, 2 * np.arange(TICKS) - 1))
    x = {k: z[k] for k in prior.SENSORS + prior.WORDS}
    for k in "abc":
        x["latch_" + k] = z["compare_" + k][1::2]
    for key, name, initial in (
        ("probe_ia", "ia_a", 0.0),
        ("probe_ib", "ib_a", 0.0),
        ("probe_bus", "vdc_v", CFG["bus_v"]),
        ("nominal_theta", "theta_rad", math.radians(point.setup["angle_deg"])),
    ):
        x[key] = np.r_[initial, z["edge_" + name]][end]
    time = np.r_[0.0, z["edge_end_s"]][end]
    x["adc_time_ns"] = np.rint(time * 1e9).astype("i8")
    audit.close(time, np.maximum(0.0, (np.arange(TICKS) - 0.5) * TS), 2e-14, "wrong aperture")
    for k, v in prior.analog_codes(x, np.zeros((TICKS, 4))).items():
        check(np.array_equal(v, x[k]), "wrong aperture code " + k)
    return x


def current(z):
    end = np.r_[np.flatnonzero(np.diff(z["edge_half"] // 2)), len(z["edge_half"]) - 1]
    audit.close(z["edge_end_s"][end], np.arange(1, TICKS + 1) * TS, 2e-14, "common endpoints")
    return np.r_[0j, z["edge_id_a"][end] + 1j * z["edge_iq_a"][end]]


def original(row):
    before = BY_KEY[row["key"]]
    for key in ("historical_trace", "historical_sha256"):
        if key in before:
            check(before[key] == row[key], "history")

    # Compression/library differences are disclosed separately from the numbers.
    def comparable(record):
        skip = {"sha256", "historical_bytes_equal", "donor", "role", "origin", "parent_bytes_equal"}
        return {k: v for k, v in record.items() if k not in skip}

    same_report(comparable(row), comparable(before), row["key"])
    row["parent_bytes_equal"] = row["sha256"] == before["sha256"]
