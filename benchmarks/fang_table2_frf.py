"""Fang Table 2 signed-frequency norm comparison, native stationary-hold FRF."""
import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
import subprocess
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, read_json

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en17112649"
PDF_SHA = "99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf"
PINS = {
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "examples/paper/fang_mfcc.md":
        "389c099f8f15b68c923cd30dc6a56add0b0d9f45e816318752ffe5384f33f019",
    "examples/paper/fang_mfcc.json":
        "5ac83d8fc6cd53af131a6d621f8d89e3f2d719285f230893c40d24dffc3980bb",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py":
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/foc.py":
        "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
GAINS = {
    "P1": (.85-.15j, .9+.7j, 2.2257, .9235),
    "P2": (.85-.15j, .15+.2j, 2.1986, .9913),
    "P3": (.85+0j, .50625+0j, 3.518, .9712),
}
TS, L, R, PSI = .0001, .009, 1.6, .006
N, AMP, SUB = 256, .01, 8


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf):
    p = Path(pdf).absolute()
    if (p.resolve() != p or not p.is_file() or p.stat().st_size != 7655586
            or sha(p.read_bytes()) != PDF_SHA):
        raise ValueError("exact Fang PDF required")
    raw = subprocess.run(["pdftotext", "-layout", "-", "-"], input=p.read_bytes(),
                         check=True, capture_output=True, timeout=30).stdout.decode()
    for token in ("2.2257", "2.1986", "3.518", "0.9235", "0.9913", "0.9712"):
        if token not in raw:
            raise ValueError("Fang Table 2 source token differs")
    for rel, digest in PINS.items():
        q = ROOT / rel
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("Fang reviewed dependency differs: " + rel)


def coefficients(w, ratio, b1, b2):
    # Eq14 alpha_m/alpha_c=Lc/Lm; literal denominator and numerator.
    c = 1-1j*w*TS
    g = TS/L
    d = (ratio-1)*c*(c-b1)
    return np.array([ratio, -ratio*(1+b1), ratio*(g*b2/ratio+b1)]), np.array(
        [1, -1-b1, d+g*b2+b1, -d, 0])


def physical(w, ratio, b1, b2, stress=False, wrong=False):
    r, psi = (10*R, 2*PSI) if stress else (R, PSI)
    g = TS/(L*ratio)
    c = 1-1j*w*TS
    a = cmath.exp((-r/L-1j*w)*TS)
    b = -math.expm1(-r*TS/L)/r*cmath.exp(-1j*w*TS*(1 if wrong else 2))
    d = -1j*w*psi*(1-a)/(r+1j*w*L)
    p = np.array([c-b1, b1, -g, g])
    f = np.array([-b2, b2, 1, 0])
    A = np.array([[a, 0, 0, b], p, f, f-c/g*p])
    B = np.array([0, 0, 0, 1/g])
    D = np.array([d, 0, 0, 0])
    return A, B, D, r, psi


def tf(A, B, omega):
    z = np.exp(1j*np.asarray(omega))
    rhs = np.broadcast_to(B, z.shape+(4,))[..., None]
    return np.linalg.solve(z[..., None, None]*np.eye(4)-A, rhs)[..., 0, 0]


def ideal_check(w, ratio, b1, b2, num, den):
    c = 1-1j*w*TS
    g = TS/(L*ratio)
    p = np.array([c-b1, b1, -g, g])
    f = np.array([-b2,b2,1,0])
    A = np.array([[c,0,0,TS/L],p,f,f-c/g*p])
    B = np.array([0,0,0,1/g])
    grid = np.linspace(-math.pi, math.pi, 1025)
    z = np.exp(1j*grid)
    error = float(max(abs(tf(A,B,grid)-np.polyval(num,z)/np.polyval(den,z))))
    polynomial = float(max(abs(np.poly(A)-den)))
    if error > 1e-8 or polynomial > 1e-10:
        raise ValueError("printed Eq14 and independent Euler state model differ")
    return dict(complex_gain_error=error, characteristic_coefficient_error=polynomial)


def algebraic_peak(num, den):
    # Independent numerical stationary-root enumeration. Same power of z cancels.
    # Not an interval/arbitrary-precision certificate; retain root residuals.
    padded = np.pad(num, (len(den)-len(num),0))
    n = np.convolve(padded,padded[::-1].conj())
    d = np.convolve(den,den[::-1].conj())
    p = np.polysub(np.polymul(np.polyder(n),d),np.polymul(n,np.polyder(d)))
    roots = np.roots(np.trim_zeros(p,"f"))
    selected = [v for v in roots if abs(abs(v)-1) < 1e-5]
    if not selected:
        raise ValueError("no numerical unit-circle extrema")
    z = np.array([v/abs(v) for v in selected]+[1,-1])
    val = abs(np.polyval(num,z)/np.polyval(den,z))
    k=int(np.argmax(val))
    return dict(numerical_stationary_candidate=float(val[k]),
                tone_Hz=float(np.angle(z[k])/(math.tau*TS)),
                selected_roots=len(selected),
                max_radius_residual=float(max(abs(abs(v)-1) for v in selected)))


def peak(fn, lo, hi):
    # Deterministic dense grid and local nested refinement; sampled lower bound only.
    grid = np.linspace(lo, hi, 8193)
    values = abs(fn(grid))
    i = int(np.argmax(values))
    best = float(values[i])
    at = float(grid[i])
    step = float(grid[1]-grid[0])
    for _ in range(5):
        grid = np.linspace(max(lo, at-step), min(hi, at+step), 65)
        values = abs(fn(grid))
        i = int(np.argmax(values))
        at, best = float(grid[i]), float(values[i])
        step = float(grid[1]-grid[0])
        if step < 1e-12:
            break
    return dict(sampled_peak=best, tone_Hz=at/(math.tau*TS))


def compiled(w, ratio, b1, b2):
    s = ingest_source(ROOT/"examples/paper/fang_mfcc.md",
                      citation="Fang & Chen 2024 Eq12-13", source_kind="transcription")
    spec = read_json(ROOT/"examples/paper/fang_mfcc.json")
    for k, v in dict(g=TS/(L*ratio), wt=w*TS, b1r=b1.real, b1i=b1.imag,
                     b2r=b2.real, b2i=b2.imag).items():
        spec["parameters"][k]["value"] = v
    return compile_model(spec, s)


def native(w, ratio, b1, b2, k, *, stress=False, wrong=False, bus=100.):
    A, B, D, r, psi = physical(w, ratio, b1, b2, stress, wrong)
    eig = max(abs(np.linalg.eigvals(A)))
    if eig >= 1:
        return dict(status="unstable_linear_guard", radius=float(eig), holds=0)
    z = cmath.exp(math.tau*1j*k/N)
    eq = np.linalg.solve(np.eye(4)-A, D)
    h = np.linalg.solve(z*np.eye(4)-A, B)
    x = eq + AMP*h
    baseline = x.copy()
    model = compiled(w, ratio, b1, b2)
    motor = MotorParameters(r, L, L, psi, 1, .002)
    case = Case(r, L, w/math.tau, TS, 1, 1)
    error = peak_v = phasor = wrong_epoch_error = 0.
    local_current_error = local_voltage_error = 0.
    digest = hashlib.sha256()
    for n in range(N):
        t, theta = n*TS, n*TS*w
        i, pred, bias, prior = map(complex, x)
        ref = AMP*z**n
        state = dict(pd=pred.real, pq=pred.imag, fd=bias.real, fq=bias.imag)
        new = model.step(dict(i_d=i.real, i_q=i.imag, r_d=ref.real, r_q=ref.imag,
                              v_d=prior.real, v_q=prior.imag), state)
        u = complex(new["outputs"]["u_d"], new["outputs"]["u_q"])
        staged = u*cmath.exp(1j*theta)
        held = prior*cmath.exp(1j*(theta if wrong else theta-w*TS))
        peak_v = max(peak_v, abs(staged), abs(held))
        if peak_v >= bus/math.sqrt(3):
            return dict(status="voltage_guard", holds=n, peak_voltage_V=peak_v,
                        radius=float(eig), trace_sha256=digest.hexdigest())
        stage = complex(*average_svpwm(staged.real, staged.imag, bus)[:2])
        if abs(stage-staged) > 1e-12:
            raise ValueError("unexpected clipping in unsaturated FRF")
        current = np.array([i.real, i.imag])
        y = advance_electrical(case, motor, current, t, held.real, held.imag, SUB)
        endpoint = complex(*y)
        st = new["state"]
        next_x = np.array([endpoint, complex(st["pd"], st["pq"]),
                           complex(st["fd"], st["fq"]), u])
        local = A@x + B*ref + D
        local_current_error = max(local_current_error, float(max(abs(next_x[:2]-local[:2]))))
        local_voltage_error = max(local_voltage_error, float(max(abs(next_x[2:]-local[2:]))))
        baseline = A@baseline+B*ref+D
        error = max(error, float(abs(next_x[0]-baseline[0])))
        wrong_epoch_error = max(wrong_epoch_error, abs(held-prior*cmath.exp(1j*(theta-w*TS))))
        phasor += (i-eq[0])*z**(-n)/N/AMP
        digest.update(np.asarray([*x, ref, held, *next_x], dtype="<c16").tobytes())
        x = next_x
    if max(error, local_current_error, local_voltage_error) > 2e-7 or abs(phasor-h[0]) > 2e-5:
        raise ValueError("Fang native/reference mismatch")
    return dict(status="complete", holds=N, rk4_steps=N*SUB, radius=float(eig),
                tone_Hz=k/(N*TS), gain=float(abs(phasor)), independent_gain=float(abs(h[0])),
                complex_gain_error=float(abs(phasor-h[0])), max_current_error_A=error,
                max_local_current_prediction_error_A=local_current_error,
                max_local_disturbance_command_error_V=local_voltage_error, peak_voltage_V=peak_v,
                wrong_epoch_held_voltage_delta_V=wrong_epoch_error,
                trace_sha256=digest.hexdigest())


def replay(pdf):
    source(pdf)
    rows = []
    for name, (b1, b2, target, radius_target) in GAINS.items():
        for w in (0., 500., 1000.):
            for ratio in (2., .5):
                num, den = coefficients(w, ratio, b1, b2)
                root_radius = float(max(abs(np.roots(den))))

                def literal(f, num=num, den=den):
                    z = np.exp(1j*np.asarray(f))
                    return np.polyval(num, z)/np.polyval(den, z)

                lp = peak(literal, -math.pi, math.pi)
                pos = peak(literal, 0, math.pi)
                check=ideal_check(w,ratio,b1,b2,num,den)
                algebraic=algebraic_peak(num,den)
                if abs(algebraic["numerical_stationary_candidate"]-lp["sampled_peak"]) > 1e-6:
                    raise ValueError("stationary-root and sampled FRF extrema differ")
                for stress in (False, True):
                    A, B, _, _, _ = physical(w,ratio,b1,b2,stress)
                    pr = float(max(abs(np.linalg.eigvals(A))))
                    pp = peak(lambda f,A=A,B=B:tf(A,B,f), -math.pi, math.pi)
                    bins = sorted({round(x["tone_Hz"]*N*TS) for x in (lp, pp)}|{16})
                    cases = [native(w,ratio,b1,b2,k,stress=stress) for k in bins]
                    rows.append(dict(gain=name,omega_e_rad_s=w,controller_to_motor_L=ratio,
                                     actual_R_flux_stress=stress,source_target_Hinf=target,
                                     source_target_radius=radius_target,literal_radius=root_radius,
                                     literal_sampled_peak=lp,positive_frequency_peak=pos,
                                     independent_euler_check=check,
                                     independent_stationary_peak=algebraic,
                                     literal_stable=root_radius < 1,
                                     literal_peak_target_rounds=abs(lp["sampled_peak"]-target)
                                     <= (.0005 if name=="P3" else .00005),
                                     literal_radius_target_rounds=abs(root_radius-radius_target)
                                     <= .00005,physical_radius=pr,physical_sampled_peak=pp,
                                     physical_stable=pr < 1,native=cases))
    b1,b2,*_ = GAINS["P1"]
    wrong = native(500.,.5,b1,b2,16,wrong=True)
    low = native(500.,.5,b1,b2,16,bus=.5)
    unstable = native(1000.,8.,b1,b2,16)
    all_cases = [v for x in rows for v in x["native"]]
    return dict(doi=DOI,source_sha256=PDF_SHA,source_license="CC BY 4.0",
                runner_sha256=sha(Path(__file__).read_bytes()),core_pins=PINS,cases=rows,
                native_cases=len(all_cases),native_completed=sum(x["status"]=="complete"
                   for x in all_cases),native_holds=sum(x["holds"] for x in all_cases),
                negatives=dict(wrong_load_clock=wrong,low_bus=low,
                               out_of_source_ratio8_unstable=unstable),
                source_table_speed_known=False,source_ratio_orientation_confirmed=False,
                source_bus_known=False,source_original_numerical_reproduced=False,
                source_scientific_acceptance=False,independent_hardware=False,
                peak_is_sampled_lower_bound_not_norm_certificate=True,
                stationary_extrema_numerical_not_certified=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args(argv)
    path=atom.checked_output(args.out,args.pdf.parent,args.verify_only)
    with atom.output_directory(path) as fd:
        raw=(json.dumps(replay(args.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,args.pdf.parent,args.verify_only)
        atom.same_parent(path,fd)
        if args.verify_only:
            item=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(item,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("existing result differs")
            return
        name=".fang-frf-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,args.pdf.parent,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
