"""Independent source-display convention and copper-loss diagnostic; no dynamic replay."""
import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

from benchmarks import jakobeit_stratified as atom
from oeal.models.pmsm import MotorParameters, PMSMState, electromagnetic_torque

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en19245979"
PINS = {
    "benchmarks/frontier_sarigiannidis_fw.py":
        "2b58af3acc221ef6e17f8dcfdb1919bcf79e233960cc8a7f9e6bf3ce7e7705b1",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
IMAGES = {
    10: (42293, "594db17c226f849d97c9cd46fc5be5c9fefd6acfbb67ff3efa249739e124a33c"),
    11: (38693, "c0b584e11c10a5ac87144fe584e99213f3607c5915b6aa57ec926282f6c88d7f"),
    18: (18788, "2248e49ee91658cbb26f71bb658ad329bd7a6922b510c2840160ba3fb13bd2bf"),
    19: (20305, "49c061d9e549aa087bc431d2903702a932516b5b7b8c670c4120406c6a24d4cf"),
    20: (20496, "a98bc6c1c9c0f3eaf6236dc6fbed13a5b8ace24beb8d038de090327a50ba8cb2"),
    21: (19840, "17cfd02da44153a49c1ee7f9314b415b79940853ed885907a2fba935487c751b"),
    22: (22369, "f3670b0ee0d9539226084555ef1f40bdda0f0120e949ca5fdec92518a505959c"),
    23: (75386, "3ae30469aac94eba14db07b2f7bd4ccc0e7a458ed70567ce0e11556db3074151"),
}
# Fixed publisher 550px raster: x range, y search ROI, y calibration (pixel,value),
# and observed RGB-excess20/40 extrema and column coverage; all coordinates reviewed.
DISPLAYS = {
    10: (((205, 273), (124, 213), (145, 20, 211, 10),
          ((145, 152, 68), (145, 152, 68))),),
    11: (((195, 266), (293, 414), (293, 25, 413, 5),
          ((309, 311, 71), (309, 311, 65))),),
    18: (((208, 250), (18, 78), (18, 5, 78, 0), ((47, 49, 42), (47, 48, 42))),
         ((208, 250), (93, 153), (93, 50, 153, 0), ((117, 121, 42), (117, 121, 42)))),
    19: (((208, 250), (20, 86), (20, 10, 86, 0), ((52, 53, 42), (52, 53, 42))),
         ((208, 250), (101, 167), (101, 100, 167, 0), ((128, 131, 42), (128, 130, 42)))),
    20: (((208, 250), (16, 77), (16, 15, 77, 0), ((49, 51, 42), (49, 51, 42))),
         ((208, 250), (92, 152), (92, 150, 152, 0), ((117, 120, 42), (117, 119, 41)))),
    21: (((208, 250), (19, 89), (19, 5, 89, 0), ((52, 53, 42), (52, 53, 42))),
         ((208, 250), (107, 177), (107, 50, 177, 0), ((136, 139, 42), (136, 139, 42)))),
    22: (((208, 250), (21, 91), (21, 10, 91, 0), ((55, 57, 42), (55, 57, 42))),
         ((208, 250), (109, 179), (109, 100, 179, 0), ((138, 141, 42), (138, 140, 42)))),
    23: (((208, 250), (19, 88), (19, 15, 88, 0), ((57, 58, 42), (57, 58, 42))),
         ((208, 250), (105, 174), (105, 150, 174, 0), ((134, 139, 42), (134, 139, 42)))),
}
KT, KE, P, L = 0.14, 8.5, 5, 0.000215
PSI = KT / (1.5 * P * math.sqrt(2))
RS = (0.00004, 0.04)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source(root):
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("exact unlinked publisher image root required")
    for f, h in PINS.items():
        p = ROOT / f
        if p.resolve() != p or sha(p.read_bytes()) != h:
            raise ValueError("reviewed dependency differs")
    for n, (size, h) in IMAGES.items():
        p = root / f"energies-19-05979-g{n:03d}-550.jpg"
        if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
            raise ValueError("exact source image required")
        if sha(p.read_bytes()) != h:
            raise ValueError("source image digest differs")
    return root


def scan(root):
    """Optional independent actual JPEG color-mask inspection (Pillow)."""
    from PIL import Image

    for n, displays in DISPLAYS.items():
        p = root / f"energies-19-05979-g{n:03d}-550.jpg"
        for (x0, x1), (y0, y1), _, observed in displays:
            with Image.open(p) as im:
                rgb = im.convert("RGB")
                for j, threshold in enumerate((20, 40)):
                    points = []
                    for x in range(x0, x1):
                        for y in range(y0, y1):
                            r, g, b = rgb.getpixel((x, y))
                            if n >= 18:
                                match = b - r > threshold and b - g > threshold
                            else:
                                match = r - b > threshold and r - g > threshold
                            if match:
                                points.append((x, y))
                    expect = (min(y for x, y in points), max(y for x, y in points),
                              len({x for x, y in points}))
                    if expect != observed[j]:
                        raise ValueError("source display pixels differ")


def bounds(display, guard):
    _, _, (ya, va, yb, vb), obs = display
    lo, hi = min(q[0] for q in obs) - guard, max(q[1] for q in obs) + guard
    value = lambda y: va + (vb-va)*(y-ya)/(yb-ya)  # noqa: E731
    return sorted((value(lo), value(hi)))


def inside(value, pair):
    return pair[0] <= value <= pair[1]


def overlap(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def replay(source):
    verify_source(source)
    v = P * math.tau * 1000 / 60 * PSI
    ke = {"phase_peak": v, "phase_rms": v / math.sqrt(2),
          "line_line_peak": v * math.sqrt(3), "line_line_rms": v * math.sqrt(1.5)}
    pars = MotorParameters(RS[1], L, L, PSI, P, 1.0)
    rows = []
    for fig in range(18, 24):
        amps = (20, 40, 60)[(fig - 18) % 3]
        for guard in (2, 4):
            torque, current = (bounds(d, guard) for d in DISPLAYS[fig])
            inferred = [KT * i / math.sqrt(2) for i in current]
            native = [electromagnetic_torque(PMSMState(iq_a=i), pars) for i in current]
            if max(abs(a-b) for a, b in zip(native, inferred, strict=True)) > 1e-13:
                raise ValueError("static OEAL torque port differs from Eq4")
            rows.append(dict(figure=fig, rms_label_A=amps, voltage_V=48 if fig < 21 else 36,
                             guard_px=guard, torque_display_Nm=torque, iq_display_A=current,
                             peak_convention_overlap=inside(amps*math.sqrt(2), current),
                             rms_convention_overlap=inside(amps, current),
                             ideal_native_torque_Nm=native,
                             torque_overlap=overlap(torque, native)))
    losses = []
    for guard in (2, 4):
        current = bounds(DISPLAYS[10][0], guard)
        power = bounds(DISPLAYS[11][0], guard)
        for r in RS:
            required = [math.sqrt(p/(1.5*r)) for p in power]
            hypothetical = [1.5*r*i*i for i in current]
            losses.append(dict(guard_px=guard, resistance_ohm=r, fig10_current_A=current,
                               fig11_copper_W=power, required_peak_current_A=required,
                               hypothetical_fig10_copper_W=hypothetical,
                               conditional_cross_figure_overlap=overlap(power, hypothetical),
                               conditional_60Arms_copper_W=3*r*60**2))
    return dict(doi=DOI, source_indexed_vor=True, source_pdf_binary_available=False,
                source_raw_data_available=False, source_figure_sha256=IMAGES,
                runner_sha256=sha(Path(__file__).read_bytes()), runtime_pins=PINS,
                ke_V_per_krpm=ke, ke_printed_V_per_krpm=KE, flux_Wb=PSI,
                ke_printed_rounding_matches=[k for k, z in ke.items() if round(z, 1) == KE],
                rows=rows, losses=losses, fig10_fig11_synchronous=False,
                source_exact_normalization_verified=False, native_dynamic_replayed=False,
                original_numerical_acceptance=False, independent_hardware=False)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--scan-display", action="store_true")
    a = p.parse_args(argv)
    if a.scan_display:
        scan(verify_source(a.source))
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(replay(a.source), sort_keys=True, indent=2, allow_nan=False)
               + "\n").encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size != len(raw)
                        or stream.read(len(raw)+1) != raw):
                    raise ValueError("exact existing result differs")
            return
        name = ".sarigiannidis-display-stage-" + secrets.token_hex(16)
        stage = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                        0o600, dir_fd=fd)
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
