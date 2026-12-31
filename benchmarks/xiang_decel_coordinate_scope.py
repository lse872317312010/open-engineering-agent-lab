"""Xiang Fig12 display separation and source-described ratio coordinate witness."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks.frontier_xiang_dual_encoder import DOI, JL, JM, KS, PDF_SHA, source_guard
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_energy, joint_rhs, rk4

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_xiang_dual_encoder.py": (
        "3fdf6bfc97b236e0454d9d9fda7ee49e0744751a1a9f270eb9d863cbfb78acf1"
    ),
    "benchmarks/track_e/joint.py": (
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
N = 109
EPS = 1.2  # source stroke widths ~1.05pt; declared graphical sensitivity, not confidence.
WINDOWS = ((600, 800), (800, 950))
# Actual page15 visible axes, not off-page duplicate drawing objects.
PANELS = ((173, 174, 420, 501, 147, 152, 161, 166),
          (214, 215, 433, 408, 188, 193, 202, 207))


def digest(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file():
        raise ValueError("exact unlinked input required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def segments(draw, count, channel):
    if (len(draw["items"]) != count or not 1 <= draw["width"] <= 1.1
            or draw["color"][channel] < .99
            or sum(draw["color"]) > 1.01):
        raise ValueError("source line identity differs")
    if any(x[0] != "l" for x in draw["items"]):
        raise ValueError("different source line primitive")
    seg = np.array([(a.x, a.y, b.x, b.y) for _, a, b in draw["items"]])
    if (not np.isfinite(seg).all() or np.any(seg[:, 2] < seg[:, 0])
            or not np.array_equal(seg[:-1, 2:], seg[1:, :2])):
        raise ValueError("nonmonotone or disjoint display trace")
    return seg


def tick(draw, axis):
    if len(draw["items"]) != 1 or draw["items"][0][0] != "re":
        raise ValueError("source axis tick primitive differs")
    rect = draw["rect"]
    return (rect.x0+rect.x1)/2 if axis == "x" else (rect.y0+rect.y1)/2


def ordinate(seg, x):
    valid = seg[(seg[:, 0] <= x) & (x <= seg[:, 2])]
    if not len(valid):
        raise ValueError("display support missing")
    values = []
    for a, b, c, d in valid:
        if a == c:
            values.extend((b, d))
        else:
            values.append(b+(d-b)*(x-a)/(c-a))
    return min(values), max(values)


def range_over(seg, lo, hi):
    internal = seg[(seg[:, 0] >= lo) & (seg[:, 0] <= hi), 1]
    ends = seg[(seg[:, 2] >= lo) & (seg[:, 2] <= hi), 3]
    vals = (*ordinate(seg, lo), *ordinate(seg, hi), *internal, *ends)
    return min(vals)-EPS, max(vals)+EPS


def area_abs(a, b, width):
    if a*b >= 0:
        return width*(abs(a)+abs(b))/2
    return width*(a*a+b*b)/(2*(abs(a)+abs(b)))


def display_window(blue, red, x0, x1, y0, y1, first, last):
    spanx, spany = x1-x0, y0-y1
    lo, hi = (x0+(k-500)*spanx/500 for k in (first, last))
    # Each channel may independently shift ±EPS; include axis x-anchor sensitivity.
    pad = 2*EPS
    if blue[0, 0] > lo-pad or blue[-1, 2] < hi+pad:
        raise ValueError("blue display window not supported")
    if red[0, 0] > lo-pad or red[-1, 2] < hi+pad:
        raise ValueError("red display window not supported")
    knots = sorted({lo, hi, *(float(x) for s in (blue, red) for x in s[:, [0, 2]].flat
                              if lo < x < hi)})
    absolute = lower = upper = 0.
    for a, b in zip(knots[:-1], knots[1:], strict=True):
        mid = (a+b)/2

        def linear(seg, mid=mid, a=a, b=b):
            index = seg[(seg[:, 0] < mid) & (mid < seg[:, 2])]
            if len(index) != 1:
                raise ValueError("display segment not unique")
            x, y, z, t = index[0]
            return np.array([y+(t-y)*(v-x)/(z-x) for v in (a, b)])

        d0, d1 = linear(blue)-linear(red)
        absolute += area_abs(d0, d1, b-a)
        l1, h1 = range_over(blue, a-pad, b+pad)
        l2, h2 = range_over(red, a-pad, b+pad)
        dl, dh = l1-h2, h1-l2
        lower += (b-a)*(0 if dl <= 0 <= dh else min(abs(dl), abs(dh)))
        upper += (b-a)*max(abs(dl), abs(dh))
    # Time scale from 500 ticks at 5ms; speed scale 250rpm over y extent.
    factor = 2.5/spanx*250/spany
    low_factor = 2.5/(spanx+2*EPS)*250/(spany+2*EPS)
    high_factor = 2.5/(spanx-2*EPS)*250/(spany-2*EPS)
    return dict(window_ticks=[first,last], center_rpm_s=absolute*factor,
                graphical_sensitivity_rpm_s=[lower*low_factor, upper*high_factor],
                conditional_relative_angle_total_variation_rad=absolute*factor*math.tau/60,
                intervals=len(knots)-1)


def source_display(pdf):
    import fitz

    with fitz.open(pdf) as doc:
        if len(doc) != 19:
            raise ValueError("source page count differs")
        draws=doc[14].get_drawings()
    if len(draws)!=226:
        raise ValueError("source page drawing identity differs")
    cases=[]
    for label,(bi,ri,bn,rn,xi,xj,yi,yj) in zip(("single","dual"), PANELS, strict=True):
        blue,red=segments(draws[bi],bn,2),segments(draws[ri],rn,0)
        x0,x1=tick(draws[xi],"x"),tick(draws[xj],"x")
        y0,y1=tick(draws[yi],"y"),tick(draws[yj],"y")
        if not (180 < x1-x0 < 190 and 130 < y0-y1 < 140):
            raise ValueError("source axis support differs")
        cases.append(dict(case=label, windows=[
            display_window(blue,red,x0,x1,y0,y1,*window) for window in WINDOWS]))
    return cases


def reference(t, jl, ks, motor_torque=.02, load=.01):
    """Independent common-momentum plus forced relative-coordinate solution."""
    w=math.sqrt(ks*(1/JM+1/jl))
    alpha=(motor_torque-load)/(JM+jl)
    accel=motor_torque/JM+load/jl
    delta=accel/w**2*(1-math.cos(w*t))
    rate=accel/w*math.sin(w*t)
    center=.5*alpha*t*t
    return np.array([center+jl/(JM+jl)*delta, alpha*t+jl/(JM+jl)*rate,
                     center-JM/(JM+jl)*delta, alpha*t-JM/(JM+jl)*rate])


def native_coordinates():
    motor,joint=ideal_joint(JM,JL,KS)
    records={}
    for name, p, jl, ks, n, load in (
        ("common",joint,JL,KS,1,.01),
        ("output_equivalent",replace(joint,ratio=N,load_inertia_kg_m2=JL*N*N,
                                    stiffness_nm_per_rad=KS*N*N),JL,KS,N,.01*N),
        ("output_unscaled_hypothesis",replace(joint,ratio=N),JL/(N*N),KS/(N*N),N,.01*N),
    ):
        # Unscaled output interpretation is distinct source parameter hypothesis, not simply
        # an implementation bug. Work-conjugate reflected external load is kept fixed.
        x=np.zeros(4)
        max_angle=max_speed=max_energy_work=0.
        dt=1e-4
        def_rhs=lambda t, y, p=p, load=load: joint_rhs(y,motor,p,.02,load)  # noqa: E731
        for k in range(200):
            x=rk4(def_rhs,k*dt,x,dt)
            ref=reference((k+1)*dt,jl,ks)
            observed=x*np.array([1,1,n,n])
            max_angle=max(max_angle,float(abs(observed[::2]-ref[::2]).max()))
            max_speed=max(max_speed,float(abs(observed[1::2]-ref[1::2]).max()))
            max_energy_work=max(max_energy_work,abs(joint_energy(x,motor,p)
                                                    -(.02*x[0]-load*x[2])))
        records[name]=dict(native_steps=200, reference_angle_error_rad=max_angle,
                           reference_speed_error_rad_s=max_speed,
                           energy_work_error_j=max_energy_work,
                           endpoint_common_coordinates=observed.tolist(),
                           conditional_frequency_hz=math.sqrt(ks*(1/JM+1/jl))/math.tau)
    return records


def run(pdf):
    source_guard(pdf)
    for path,expected in PINS.items():
        if digest(ROOT/path)!=expected:
            raise ValueError("reviewed source implementation differs")
    return dict(schema="oeal.xiang-decel-coordinate-scope/1",doi=DOI,
                source_pdf_sha256=PDF_SHA,code_sha256=digest(__file__),dependency_sha256=PINS,
                display=source_display(pdf), native=native_coordinates(),
                source_ratio_example_from_teeth=218/2, source_ratio_not_test_identity=True,
                trajectory_conditional_motor_reflected_linear_ramp_pair_deg=500/60*.5*360/N,
                trajectory_conditional_output_linear_ramp_pair_deg=500/60*.5*360,
                trajectory_conditional_reflected_trapezoid_duration_s=60*N/500+.5,
                scope="Fig12 unsigned display-only inter-port separation, not tracking error, "
                "raw sample or synchronized relative angle. Conditional total variation, "
                "not net twist. "
                "Source 109 gear description is "
                "an example, actual tested ratio and coordinate normalization unknown. Native "
                "ideal separately imposed torque ports, not source controller or hardware.")


def write_result(pdf, output):
    out=Path(output).absolute()
    if out.parent.resolve()!=out.parent or not out.parent.is_dir():
        raise ValueError("real existing output parent required")
    if os.path.lexists(out):
        raise FileExistsError(out)
    data=json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n"
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        staged=Path(td)/"result.json"
        staged.write_text(data,encoding="utf-8")
        os.link(staged,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    write_result(args.pdf,args.output)
