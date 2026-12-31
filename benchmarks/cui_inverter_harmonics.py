"""Cui Fig12–14 inverter-generated harmonic comparison, source-scoped only."""

import argparse
import cmath
import json
import math
import os
import platform
import secrets
import stat
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import frontier_cui_harmonics as cui
from benchmarks import jakobeit_stratified as atom
from benchmarks import reproduce_hu_fscd as hu
from oeal import current_control, multiphysics, transforms
from oeal.models import pmsm

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_cui_harmonics.py":
        "eec632967e20cecb17686c38ae63a06316f88182edbe48d4b4913fae0b5d93e5",
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
R, L, PSI, P, J = .53, .00065, 1.6, 7, .3
RPM, TORQUE, BUS, TS, DEAD, DROP = 200., 1000., 560., 1e-4, 5e-6, 2.
W = math.tau*RPM/60*P
IQ = TORQUE/(1.5*P*PSI)
ERROR_V = BUS*DEAD/TS+DROP
N = 8000
SOURCE = dict(current_thd=[6.32,2.19,1.06], fifth=[5.44,.78,.18],
              seventh=[1.39,.19,.12], torque_pp=[100,40,30],
              torque_thd=[4.02,1.20,.86], sixth=[3.60,.58,.11])
MODES = ("ideal","baseline","compensated","previous_comp","wrong_comp","previous_plant")


def check_code():
    modules = (cui,hu,atom,current_control,pmsm,multiphysics,transforms)
    for name,mod in zip(PINS,modules,strict=True):
        path = ROOT/name
        if (Path(mod.__file__).resolve() != path or path.resolve() != path
                or cui.sha(path.read_bytes()) != PINS[name]):
            raise ValueError("reviewed dependency differs: "+name)
    return cui.sha(Path(__file__).read_bytes())


def independent(i,t,u):
    # Exact fixed-speed current complex state under identical stationary voltage hold.
    z = complex(*i)
    a = -R/L-1j*W
    ea = cmath.exp(a*TS)
    rotation = cmath.exp(-1j*W*TS)
    forcing = complex(*u)*cmath.exp(-1j*W*t)/L
    z = ea*z + forcing*(rotation-ea)/(-1j*W-a) - 1j*W*PSI/L*(ea-1)/a
    return np.array([z.real,z.imag])


def phase_current(i,t):
    return np.asarray(transforms.inverse_clarke(*transforms.inverse_park(*i,W*t)))


def pole_voltage(dq,t):
    phases = np.asarray(transforms.inverse_clarke(*transforms.inverse_park(*dq,W*t)))
    return phases-(max(phases)+min(phases))/2


def nonlinearity(poles,actual_sign,comp_sign,mode,k):
    # Centered ideal pole commands, signed average loss once per PWM period.
    # Physical sign is conditional sample-held, not a reconstructed switching waveform.
    correction = np.zeros(3)
    if k >= 4000 and mode in ("compensated","previous_comp","wrong_comp"):
        correction = ERROR_V*comp_sign*(-1 if mode=="wrong_comp" else 1)
    request = poles+correction
    commanded = np.clip(request,-BUS/2,BUS/2)
    modeled = commanded if mode=="ideal" else commanded-ERROR_V*actual_sign
    actual = np.clip(modeled,-BUS/2,BUS/2)
    return (np.asarray(transforms.clarke(*actual)[:2]),
            bool(np.any(abs(request-commanded)>1e-9)),
            bool(np.any(abs(modeled-actual)>1e-9)))


def spectrum(signal, torque=False, coherent=True):
    n=len(signal)
    if n not in (3000,2800) or (coherent and n!=3000):
        raise ValueError("invalid fixed spectral window")
    x=np.asarray(signal)
    fft=np.fft.rfft(x)/n
    k=round(W/(math.tau)*n*TS)
    base=abs(float(fft[0].real)) if torque else 2*abs(fft[k])
    harmonics=range(1 if torque else 2,26)
    amp=[2*abs(fft[h*k]) for h in harmonics]
    amps={h:2*abs(fft[h*k]) for h in (5,6,7)}
    # Exact-frequency direct DFT check is independent of FFT bin labels.
    t=np.arange(n)*TS
    exact={h:float(2*abs(np.mean(x*np.exp(-1j*h*W*t)))) for h in (1,5,6,7)}
    err=max(abs(amps[h]-exact[h]) for h in (5,6,7))
    if coherent and err>1e-8:
        raise ValueError("coherent DFT/FFT disagreement")
    if base<=1e-12:
        raise ValueError("degenerate harmonic normalization")
    return dict(samples=n,coherent=coherent,fundamental_or_dc=float(base),
                order_bin=k,thd_orders=[1 if torque else 2,25],
                thd_harmonics_percent=100*float(np.linalg.norm(amp))/base,
                raw_fft_bin_l2_percent=float(
                    100*np.linalg.norm(np.delete(2*abs(fft[1:]),k-1))/base if not torque
                    else 100*np.linalg.norm(2*abs(fft[1:]))/base),
                fifth_percent=100*float(amps[5])/base,
                sixth_percent=100*float(amps[6])/base,
                seventh_percent=100*float(amps[7])/base,
                exact_frequency_dft_amp=exact,bin_vs_exact_frequency_max=err,
                peak_to_peak=float(np.ptp(x)))


def case(bandwidth,mode,epoch,reference_fraction=1.25,steps=N):
    if (bandwidth not in (100,300,500) or mode not in MODES
            or epoch not in ("midpoint","start") or reference_fraction not in (1.25,.8)
            or not 1<=steps<=N):
        raise ValueError("invalid finite conditional branch")
    wc=math.tau*bandwidth
    kp,ki=L*wc,R*wc
    pi=current_control.CurrentPIParameters(kp,ki,kp,ki,BUS/math.sqrt(3),
                                           reference_fraction*IQ,wc)
    state=current_control.CurrentPIState()
    motor=pmsm.MotorParameters(R,L,L,PSI,P,J)
    i=np.array([0.,IQ])
    previous_sign=np.sign(phase_current(i,0.))
    previous_abc=phase_current(i,0.)
    rows=[]
    sat_ref=sat_dq=sat_pole=sat_applied=over=0
    max_req=max_actual=max_ref=max_current=max_error=0.
    stop=None
    for k in range(steps):
        t=k*TS
        abc=phase_current(i,t)
        sample_sign=np.sign(abc)
        plant_sign=previous_sign if mode=="previous_plant" else sample_sign
        comp_sign=previous_sign if mode=="previous_comp" else sample_sign
        # Current command in actual dq; source exact regulator gains/FF not available.
        d,q=i
        out=current_control.current_control_step(pi,state,reference_d_a=0.,
             reference_q_a=IQ,measured_d_a=float(d),measured_q_a=float(q),period_s=TS,
             feedforward_d_v=-W*L*q,feedforward_q_v=W*(L*d+PSI))
        state=out.next_state
        sat_ref+=int(out.current_reference_limited)
        sat_dq+=int(out.voltage_limited)
        dq=np.array([out.vd_v,out.vq_v])
        max_req=max(max_req,float(np.linalg.norm(dq)))
        max_ref=max(max_ref,abs(out.reference_q_a))
        poles=pole_voltage(dq,t+(TS/2 if epoch=="midpoint" else 0))
        u,clipped,applied=nonlinearity(poles,plant_sign,comp_sign,mode,k)
        sat_pole+=int(clipped)
        sat_applied+=int(applied)
        max_actual=max(max_actual,float(np.linalg.norm(u)))
        max_current=max(max_current,float(np.linalg.norm(i)))
        over+=int(np.linalg.norm(i)>reference_fraction*IQ)
        # Mixed ADC epoch negative: phase B stale, phase A present, synthesize C by KCL.
        mixed=np.array([abc[0],previous_abc[1],-abc[0]-previous_abc[1]])
        _,mq=transforms.park(*transforms.clarke(*mixed)[:2],W*t)
        rows.append([float(abc[0]),1.5*P*PSI*float(q),float(mixed[2]),1.5*P*PSI*mq,
                     float(abc[2])])
        ref=independent(i,t,u)
        i=hu.advance_electrical(SimpleNamespace(w=W,h=TS),motor,i,t,*u,4)
        max_error=max(max_error,float(np.max(abs(i-ref))))
        previous_sign,previous_abc=sample_sign,abc
        if np.all(np.isfinite(i)):
            max_current=max(max_current,float(np.linalg.norm(i)))
        if not np.all(np.isfinite(i)) or np.linalg.norm(i)>2*IQ:
            stop="conditional_doubled_reference_guard"
            break
    result=dict(bandwidth_hz=bandwidth,mode=mode,angle_epoch=epoch,
                reference_limit_fraction=reference_fraction,steps=len(rows),
                native_rk4_substeps=len(rows)*4,stop=stop,current_ref_limit_ticks=sat_ref,
                dq_voltage_limit_ticks=sat_dq,pole_command_clip_ticks=sat_pole,
                actual_pole_clip_ticks=sat_applied,actual_over_ref_limit_ticks=over,
                max_reference_A=max_ref,max_current_A=max_current,max_cmd_dq_V=max_req,
                max_applied_alpha_beta_V=max_actual,max_independent_local_A=max_error)
    if steps==N and stop is None:
        a=np.asarray(rows)
        result["windows"]={}
        for label,start in (("before",1000),("after",5000)):
            v=a[start:start+3000]
            result["windows"][label]=dict(
                current=spectrum(v[:,0]),torque=spectrum(v[:,1],torque=True),
                matched_phase_c=spectrum(v[:,4]),
                wrong_mixed_epoch_current=spectrum(v[:,2]),
                wrong_mixed_epoch_torque=spectrum(v[:,3],torque=True),
                noncoherent_current=spectrum(v[:2800,0],coherent=False),
                noncoherent_torque=spectrum(v[:2800,1],torque=True,coherent=False))
    return result


def inventory():
    out=[(b,m,"midpoint",1.25) for b in (100,300,500)
         for m in ("ideal","baseline","compensated")]
    return out+[(300,m,"midpoint",1.25) for m in ("previous_comp","wrong_comp","previous_plant")]+[
        (300,"baseline","start",1.25),(300,"baseline","midpoint",.8)]


def replay(pdf):
    runner=check_code()
    cui.source_identity(pdf)
    rows=[case(*c) for c in inventory()]
    return dict(doi=cui.DOI,source_sha256=cui.PDF_SHA,runner_sha256=runner,core_pins=PINS,
                runtime=dict(python=platform.python_version(),numpy=np.__version__),
                source_parameters=dict(rpm=RPM,pole_pairs=P,torque_Nm=TORQUE,bus_V=BUS,
                 pwm_period_s=TS,deadtime_s=DEAD,device_drop_V=DROP,r_Ohm=R,l_H=L,flux_Wb=PSI),
                source_metrics=SOURCE,source_compensation_start_s=.4,conditional_current_ref_A=IQ,
                source_iron_loss_convention_unknown=True,source_PI_fuzzy_and_ADC_unknown=True,
                source_original_fft_window_unknown=True,source_raw_waveform_unavailable=True,
                conditional_frozen_sign_error_V=ERROR_V,conditional_no_fit=True,
                conditional_fixed_speed=True,conditional_ref_limit_not_source=True,
                source_scientific_acceptance=False,independent_hardware=False,rows=rows)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args(argv)
    path=atom.checked_output(args.out,args.pdf.parent,args.verify_only)
    with atom.output_directory(path) as fd:
        r=replay(args.pdf)
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,args.pdf.parent,args.verify_only)
        atom.same_parent(path,fd)
        if args.verify_only:
            f=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size != len(raw)
                        or stream.read(len(raw)+1) != raw):
                    raise ValueError("existing result differs")
            return
        name=".cui-inverter-stage-"+secrets.token_hex(16)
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
