"""Yu Table2 source-scoped coherent sampled-current spectrum, not switching THD."""
import argparse
import cmath
import json
import math
import os
import platform
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_yu_lns_dpcc as yu
from benchmarks import jakobeit_stratified as atom
from oeal.models import pmsm

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_yu_lns_dpcc.py":
        "a2caaa83d3946ba93e43f777d5f2fef08e396525847ad57ba8c074cfb6f72420",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    **yu.CORE_PINS,
}
N = 3600
STEP = 120
WINDOW = 1200
W = yu.W
TS = yu.TS
TARGET = 1j*.5/(1.5*yu.P*yu.PSI)


def check_code():
    yu.verify_core()
    for name, mod in zip(tuple(PINS)[:2], (yu, atom), strict=True):
        p = ROOT/name
        if (p.resolve()!=p or Path(mod.__file__).resolve()!=p
                or yu.digest(p.read_bytes())!=PINS[name]):
            raise ValueError("reviewed dependency differs: "+name)
    return yu.digest(Path(__file__).read_bytes())


def spectrum(x, coherent=True):
    a=np.asarray(x,dtype=float)
    n=len(a)
    if n not in (WINDOW,1100) or (coherent and n!=WINDOW):
        raise ValueError("invalid fixed spectral window")
    if not np.all(np.isfinite(a)):
        raise ValueError("nonfinite sample")
    k=round(W*n*TS/math.tau)
    fft=np.fft.rfft(a)/n
    bins=2*abs(fft[np.arange(1,51)*k])
    t=np.arange(n)*TS
    direct=np.abs(2*(np.exp(-1j*W*np.arange(1,51)[:,None]*t)@a)/n)
    amplitude_error=float(np.max(abs(bins-direct)))
    if coherent and amplitude_error>1e-8:
        raise ValueError("coherent DFT disagreement")
    if bins[0]<1e-9:
        return dict(status="zero_fundamental",samples=n,coherent=coherent)
    return dict(status="finite",samples=n,coherent=coherent,nearest_fundamental_bin=k,
                fundamental_peak_A=float(bins[0]),fundamental_RMS_A=float(bins[0]/math.sqrt(2)),
                thd_2_25_percent=float(100*np.linalg.norm(bins[1:25])/bins[0]),
                thd_2_50_percent=float(100*np.linalg.norm(bins[1:])/bins[0]),
                direct_dft_2_50_percent=float(100*np.linalg.norm(direct[1:])/direct[0])
                if direct[0]>1e-9 else None,fft_direct_max_A=amplitude_error)


def phase(i,k):
    z=i*cmath.exp(1j*W*k*TS)
    return (z.real,(z*cmath.exp(-2j*math.pi/3)).real,(z*cmath.exp(2j*math.pi/3)).real)


def case(model,ratio,name,delayed,steps=N):
    if (ratio not in yu.RATIOS or name not in yu.NAMES or delayed not in (True,False)
            or not 1<=steps<=N):
        raise ValueError("invalid finite case")
    lm=yu.L*ratio
    mot=pmsm.MotorParameters(yu.R,yu.L,yu.L,yu.PSI,yu.P,yu.J)
    lam=-yu.R/yu.L-1j*W
    ex=cmath.exp(lam*TS)
    i=z1=z2=held=0j
    parity=cmd_error=obs_error=peak=0.
    trace=[]
    prev_b=0.
    caps=0
    stop=None
    n=0
    for k in range(steps):
        ref=0j if k<STEP else TARGET
        a,b,c=phase(i,k)
        trace.append([a,c,-a-prev_b,abs(i-ref),abs(i)])
        prev_b=b
        if name=="DPCC":
            pred=i+TS*((held-yu.R*i-1j*W*(lm*i+yu.PSI))/lm) if delayed else i
            q=yu.ev(model,lm=lm,idc=pred.real,iq=pred.imag,rd=ref.real,rq=ref.imag)
            u=complex(q["vd"],q["vq"])
            expected=lm*(ref-pred)/TS+yu.R*pred+1j*W*(lm*pred+yu.PSI)
        else:
            pred=i+TS*(z2+held/lm) if delayed else i
            u=complex(*(yu.ev(model,lm=lm,ref=a,i=b,z2=c)["u"]
                        for a,b,c in ((ref.real,pred.real,z2.real),
                                      (ref.imag,pred.imag,z2.imag))))
            expected=lm*((ref-pred)/TS-z2)
        cmd_error=max(cmd_error,abs(u-expected))
        if abs(u)>200:
            caps+=1
            u*=200/abs(u)
        applied=held if delayed else u
        if name!="DPCC":
            p1,p2=yu.SETTINGS[name]
            nexts=[]
            for a,b,c,d in ((z1.real,z2.real,i.real,applied.real),
                            (z1.imag,z2.imag,i.imag,applied.imag)):
                in1,in2=yu.injection(a-c,p1),yu.injection(a-c,p2)
                q=yu.ev(model,lm=lm,z1=a,z2=b,up=d,inj1=in1,inj2=in2)
                obs_error=max(obs_error,abs(q["z1new"]-(a+TS*(b-in1+d/lm))),
                              abs(q["z2new"]-(b-TS*in2)))
                nexts.append((q["z1new"],q["z2new"]))
            z1=complex(nexts[0][0],nexts[1][0])
            z2=complex(nexts[0][1],nexts[1][1])
        exact=ex*i+(applied-1j*W*yu.PSI)/yu.L*(ex-1)/lam
        def f(x,applied=applied):
            d=pmsm.state_derivative(pmsm.PMSMState(x.real,x.imag,W/yu.P,0.),
                                   pmsm.PMSMInput(applied.real,applied.imag,0.),mot)
            return complex(d.id_a,d.iq_a)
        h=TS/8
        for _ in range(8):
            aa=f(i)
            bb=f(i+h*aa/2)
            cc=f(i+h*bb/2)
            dd=f(i+h*cc)
            i+=h*(aa+2*bb+2*cc+dd)/6
        n+=1
        held=u
        if not math.isfinite(abs(i)):
            stop="nonfinite_current"
            break
        parity=max(parity,abs(i-exact))
        peak=max(peak,abs(i))
        if peak>30:
            stop="conditional_30A_guard"
            break
    r=dict(ratio=ratio,method=name,delayed=delayed,holds=n,native_steps=n*8,
           stop=stop,voltage_cap_ticks=caps,peak_current_A=peak,
           native_exact_max_A=parity,compiler_command_max_V=cmd_error,
           compiler_observer_max=obs_error,windows={})
    if stop is None and steps==N:
        x=np.asarray(trace)
        for label,start in (("early",1200),("late",2400)):
            v=x[start:start+WINDOW]
            r["windows"][label]=dict(
                start_tick=start,end_tick_exclusive=start+WINDOW,
                phase_a=spectrum(v[:,0]),matched_phase_c=spectrum(v[:,1]),
                wrong_mixed_phase_c=spectrum(v[:,2]),
                noncoherent_phase_a=spectrum(v[:1100,0],False),
                dq_tracking_rms_A=float(np.sqrt(np.mean(v[:,3]**2))),
                peak_current_A=float(np.max(v[:,4])))
    return r


def replay(pdf):
    runner=check_code()
    source=yu.load_source(pdf)
    m=yu.model()
    rows=[case(m,r,n,d) for r in yu.RATIOS for n in yu.NAMES for d in (False,True)]
    return dict(doi=yu.DOI,source_sha256=yu.PDF_SHA,runner_sha256=runner,core_pins=PINS,
                runtime=dict(python=platform.python_version(),numpy=np.__version__),
                source=source,shaft_rpm=3000,pole_pairs=yu.P,electrical_hz=W/math.tau,
                conditional_target_q_A=TARGET.imag,conditional_total_s=N*TS,
                conditional_step_s=STEP*TS,conditional_voltage_cap_V=200,
                conditional_current_guard_A=30,source_fft_window_and_order_unknown=True,
                source_speed_loop_reproduced=False,source_switching_reproduced=False,
                source_scientific_acceptance=False,independent_hardware=False,
                rows=rows)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args(argv)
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
        name=".yu-thd-stage-"+secrets.token_hex(16)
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
