"""Bounded Fig21 fixed estimated-angle offset, source Eq5 current-demodulation witness."""

import argparse
import json
import math
import os
import platform
import secrets
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import jakobeit_stratified as atom
from benchmarks import kim_carrier_sequence as seq
from benchmarks import kim_single_shunt_hfi as prior
from benchmarks import reproduce_hu_fscd as hu
from oeal import multiphysics, transforms
from oeal.models import pmsm

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/kim_carrier_sequence.py":
        "4fc613e551e749ad5e2f6c22a9f098c803ef73e8e73e15dba5298592b6f2618a",
    "benchmarks/kim_single_shunt_hfi.py":
        "15c347e05127409b09df4dd42d950e895b26b13299d574f30ef0ef9cc3a3db0d",
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
OFFSETS = (-90, -50, -45, -30, -10, 0, 10, 30, 45, 50, 90)
PHASES = tuple(range(0, 360, 60))
POLARITIES = ("below", "above_inverted_threshold")
ADC = (1e-6, 3e-6)
PERIODS = 17  # 16 within-alternative sampled increments; no source trajectory inferred.
VH = 50.0
W, TS = prior.W, prior.TS


def check_code():
    modules = (seq, prior, hu, atom, pmsm, multiphysics, transforms)
    for name, module in zip(PINS, modules, strict=True):
        path = ROOT / name
        if (Path(module.__file__).resolve() != path or path.resolve() != path
                or prior.sha(path.read_bytes()) != PINS[name]):
            raise ValueError("reviewed dependency differs: " + name)
    return prior.sha(Path(__file__).read_bytes())


def ideal(delta):
    return -math.sin(2 * delta) / 2


def eq5(delta_iq, sign, period=TS):
    if sign not in (-1, 1) or period <= 0 or not math.isfinite(delta_iq):
        raise ValueError("invalid demodulation sign/timing")
    return prior.LD*prior.LQ*delta_iq/(period*(prior.LQ-prior.LD)*VH*sign)


def estimated_q(abc, time, delta):
    return transforms.park(*transforms.clarke(*abc)[:2], W*time+delta)[1]


def true_abc(i, time):
    return np.asarray(transforms.inverse_clarke(*transforms.inverse_park(*i, W*time)))


def carrier(i, t, iq, delta, sign, offset, polarity, adc):
    # Fundamental remains in actual rotor coordinates. Only injection rotates by delta.
    theta = W*t
    fundamental = np.array(transforms.inverse_park(
        -W*prior.LQ*iq, prior.R*iq+W*prior.FLUX, theta
    ))
    hf = sign*VH*np.array([math.cos(theta+delta), math.sin(theta+delta)])
    desired = fundamental+hf
    meas = seq.v_mvi(fundamental, True)
    comp = 2*desired-meas
    first = prior.half_schedule(comp, polarity=polarity)
    second = prior.half_schedule(meas, measure=True, offset=offset, polarity=polarity)
    active = [(s,d) for s,d in second if sum(s) in (1,2)]
    if len(active) != 2 or min(d for _,d in active) < prior.TMIN-1e-12:
        raise ValueError("sampling aperture rejected")
    start = t
    samples = []
    step = np.array(i)
    parity = 0.
    volt = np.zeros(2)
    holds = 0
    for measurement, schedule in ((False,first),(True,second)):
        for s,d in schedule:
            u = np.array(transforms.clarke(*s)[:2])*prior.BUS
            volt += u*d
            aperture = measurement and sum(s) in (1,2)
            parts = [d-adc,adc] if aperture else [d]
            if any(h < 0 for h in parts):
                raise ValueError("sampling split negative")
            for index,h in enumerate(parts):
                ref = seq.independent(step,t,u,h)
                step = hu.advance_electrical(
                    SimpleNamespace(w=W,h=h),prior.MOTOR,step,t,*u,4
                )
                parity = max(parity,float(np.max(abs(step-ref))))
                t += h
                holds += 1
                if aperture and index == 0:
                    abc = true_abc(step,t)
                    samples.append((s,float(np.dot(s,abc)),t,abc))
        if not measurement:
            tm = t
            mid = true_abc(step,t)
    if len(samples) != 2 or abs(t-start-TS) > 1e-11:
        raise ValueError("carrier or sample count differs")
    a = np.array([samples[0][0],samples[1][0],[1,1,1]])
    rec = np.linalg.solve(a,[samples[0][1],samples[1][1],0.])
    late_t = samples[1][2]
    late = samples[1][3]
    values = dict(endpoint=estimated_q(true_abc(step,t),t,delta),
                  midpoint=estimated_q(mid,tm,delta),
                  late=estimated_q(late,late_t,delta),
                  rec_mid=estimated_q(rec,tm,delta),
                  rec_late=estimated_q(rec,late_t,delta))
    timing = dict(spacing_us=(late_t-samples[0][2])*1e6,
                  first_us=(samples[0][2]-start)*1e6, late_us=(late_t-start)*1e6)
    return step,t,values,holds,parity,float(np.max(abs(volt-TS*desired))),timing


def metrics(values):
    arr = np.asarray(values)
    if len(arr) % 2 or not len(arr):
        raise ValueError("complete opposite-polarity pairs required")
    pairs = (arr[::2]+arr[1::2])/2
    return dict(pairs=len(pairs),signed_mean_rad=float(np.mean(arr)),
                signed_range_rad=[float(np.min(arr)),float(np.max(arr))],
                pair_mean_rad=float(np.mean(pairs)),
                pair_range_rad=[float(np.min(pairs)),float(np.max(pairs))])


def case(degrees, phase, polarity, adc, offset, policy, periods=PERIODS):
    if (degrees not in OFFSETS or phase not in PHASES or polarity not in POLARITIES
            or adc not in ADC or type(offset) is not bool or policy not in ("torque","current")
            or periods not in (3,PERIODS)):
        raise ValueError("invalid finite conditional case")
    delta = math.radians(degrees)
    iq = 2.3/(1.5*prior.P*prior.FLUX) if policy == "torque" else math.sqrt(2)*2.97
    t = math.radians(phase)/W
    i = np.array([0.,iq])
    previous = previous_delta = None
    names = ("endpoint","midpoint","late","rec_mid","rec_late")
    increments = {name: [] for name in (*names,"rec_mid_stale_increment","rec_mid_2Ts",
                                        "rec_mid_wrong_sign")}
    parity = volt = 0.
    timings = []
    counts = holds = over = 0
    stop = None
    for k in range(periods):
        sign = 1 if k % 2 == 0 else -1
        try:
            i,t,v,h,pe,ve,timing = carrier(i,t,iq,delta,sign,offset,polarity,adc)
        except (ValueError,np.linalg.LinAlgError) as exc:
            stop = dict(tick=k,reason=str(exc))
            break
        counts += 1
        holds += h
        parity = max(parity,pe)
        volt = max(volt,ve)
        timings.append(timing)
        over += int(np.linalg.norm(i) > math.sqrt(2)*2.97)
        if previous is not None:
            for name in names:
                increments[name].append(eq5(v[name]-previous[name],sign))
            d = v["rec_mid"]-previous["rec_mid"]
            if previous_delta is not None:
                increments["rec_mid_stale_increment"].append(eq5(previous_delta,sign))
            previous_delta = d
            increments["rec_mid_wrong_sign"].append(-eq5(d,sign))
            increments["rec_mid_2Ts"].append(eq5(d,sign,2*TS))
        previous = v
        if np.linalg.norm(i) > 2*math.sqrt(2)*2.97:
            stop = dict(tick=k,reason="conditional doubled-rated-vector guard")
            break
    # Metrics only if all declared pairs complete; no padding rejected branches.
    result = dict(degrees=degrees,initial_actual_phase_deg=phase,polarity=polarity,
                  adc_us=adc*1e6,measurement_offset=offset,iq_policy=policy,initial_iq_A=iq,
                  periods=counts,native_subholds=holds,rejected=stop,
                  ideal_finite_angle_rad=ideal(delta),max_independent_local_A=parity,
                  max_volt_second_error_Vs=volt,above_rated_vector_periods=over)
    if timings:
        result["sample_timing_us"] = {
            key: [min(v[key] for v in timings),max(v[key] for v in timings)] for key in timings[0]
        }
    if stop is None and counts == periods:
        result["estimates"] = {
            k: metrics(v[:len(v)//2*2]) if len(v) >= 2 else None
            for k,v in increments.items()
        }
    return result


def inventory():
    main = [(d,p,c,a,True,"torque") for d in OFFSETS for p in PHASES
            for c in POLARITIES for a in ADC]
    no_offset = [(d,p,c,a,False,"torque") for d in (-50,0,50) for p in PHASES
                 for c in POLARITIES for a in ADC]
    current = [(d,p,c,a,True,"current") for d in (-50,50) for p in PHASES
                for c in POLARITIES for a in ADC]
    return main+no_offset+current


def replay(pdf):
    runner = check_code()
    seq.pin(pdf)
    rows = [case(*c) for c in inventory()]
    return dict(doi=prior.DOI,source_sha256=prior.PDF_SHA,runner_sha256=runner,core_pins=PINS,
                runtime=dict(python=platform.python_version(),numpy=np.__version__),
                source_fig21_page=18,source_angle_injection_deg=[-50,50],
                source_approx_estimate_rad=[.8,-.8],source_rpm=90,source_HF_amplitude_V=VH,
                source_switching_hz=5000,source_injection_hz=2500,source_rated_load_Nm=2.3,
                conditional_source_rated_current_rms_A=2.97,
                source_MVI_timing_demod_PLL_unknown=True,source_waveform_unavailable=True,
                finite_angle_theoretical_limit_rad=.5,rows=rows,
                source_scientific_acceptance=False,independent_hardware=False)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    args = p.parse_args(argv)
    path = atom.checked_output(args.out,args.pdf.parent,args.verify_only)
    with atom.output_directory(path) as fd:
        r = replay(args.pdf)
        raw = (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,args.pdf.parent,args.verify_only)
        atom.same_parent(path,fd)
        if args.verify_only:
            with os.fdopen(os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd),"rb") as f:
                if f.read() != raw:
                    raise ValueError("existing result differs")
            return
        name = ".kim-angle-stage-"+secrets.token_hex(16)
        stage = os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,args.pdf.parent,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__ == "__main__":
    main()
