"""Zhou source Table10 and conditional native virtual-frame I/F load steps."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
import subprocess
from pathlib import Path

import numpy as np

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source
from oeal.transforms import inverse_park, park

DOI = "10.3390/electronics15194502"
PDF_SHA = "5976879ea5eb7824f5660a9194b067a6e913576ea6932af3377073cd851e99e2"
ROOT = Path(__file__).resolve().parents[1]
TEXT_SHA = {
    "12-16": "22e1a19579b8330637425e766e9f745ab2e39cc7d9663852baedf792e709b530",
    "30-30": "503157ace6f914678d7bc9c4a33dc73bc93c25229fffceae688eac1478123f9d",
    "38-39": "c9e78bcadb61e588a634d49967162a2bdd5e885202a69d98527ac7021dcc76dc",
}
PINS = {
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
R,L,FLUX,P,J,B,BUS,TS=.035,85e-6,.0059,5,1e-4,1e-5,24.,1e-4
KP,KI,CAP=0.22,90.55,15.
RPM=450.
WM=RPM*math.tau/60
WREF=P*WM
KT=1.5*P*FLUX
MOTOR=MotorParameters(R,L,L,FLUX,P,J,B)
PI=CurrentPIParameters(KP,KI,KP,KI,BUS/math.sqrt(3),CAP,2600.)
# Label magnitudes, not asserted simultaneous raw measurements or rotor coordinates.
TABLE = (
    ("conventional",.2,.4,131,.14,(9.8,4.5),(5.8,9.1)),
    ("conventional",.4,.6,None,None,None,None),
    ("conventional",.6,.4,None,None,None,None),
    ("proposed",.2,.4,124,.06,(11.8,4.6),(12.,9.)),
    ("proposed",.4,.6,131,.08,(12.,9.),(13.6,10.3)),
    ("proposed",.6,.4,135,.05,(13.6,10.3),(12.,8.9)),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source(pdf):
    p=Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=74978292:
        raise ValueError("canonical exact oversized Zhou publisher PDF required")
    digest=hashlib.sha256()
    with p.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            digest.update(chunk)
    if digest.hexdigest()!=PDF_SHA:
        raise ValueError("Zhou publisher PDF identity differs")
    for path,pin in PINS.items():
        if sha((ROOT/path).read_bytes())!=pin:
            raise ValueError("native dependency identity differs")
    try:
        ingest_source(p,citation=DOI)
    except ValueError as exc:
        if str(exc)!="empty or oversized input":
            raise
        refusal=str(exc)
    else:
        raise ValueError("expected unchanged strict oversize refusal")
    pages={}
    for a,b in ((12,16),(30,30),(38,39)):
        raw=subprocess.run(["pdftotext","-f",str(a),"-l",str(b),"-layout",str(p),"-"],
                           stdout=subprocess.PIPE,check=True).stdout
        pages[f"{a}-{b}"]=sha(raw)
        s=" ".join(raw.decode().split())
        if (a==12 and not all(k in s for k in ("(33)","(34)","(35)","(39)","(42)",
                                                "transformation matrix is orthogonal"))) or (
            a==30 and not all(k in s for k in ("0.035","0.085","0.0059","90.55","0.22",
                                               "400","1.0 × 10−4","1.0 × 10−5"))) or (
            a==38 and not all(k in s for k in ("450 rpm","10 A","15 A","At 2 s","At 4 s",
                                               "At 6 s","13.6","10.3","Lost sync.","0.08"))):
            raise ValueError("Zhou typed source anchors differ")
    if pages!=TEXT_SHA:
        raise ValueError("Zhou exact derived page text identity differs")
    return dict(strict_source_refusal=refusal,text_page_sha256=pages)


def table_witness():
    rows=[]
    for method,a,b,over,settle,pre,post in TABLE:
        stages=[]
        for name,load,xy in (("pre",a,pre),("post",b,post)):
            if xy is None:
                continue
            d,q=xy
            corners=list(itertools.product((d-.05,d+.05),(q-.05,q+.05)))
            norms=[math.hypot(x,y) for x,y in corners]
            torque=KT*q
            demand=load+B*WM
            stages.append(dict(epoch=name,load_nm=load,display_dq_a=xy,
                               paired_norm_a=math.hypot(*xy),paired_norm_interval_a=(min(norms),
                                                                                  max(norms)),
                               conditional_peak_cap_excluded=min(norms)>CAP,
                               rms_cap_as_peak_includes=max(norms)<=CAP*math.sqrt(2),
                               true_rotor_q_conditional_torque_nm=torque,
                               true_rotor_q_torque_interval_nm=(KT*(q-.05),KT*(q+.05)),
                               conditional_steady_demand_nm=demand,
                               conditional_rotor_q_torque_below_demand=KT*(q+.05)<demand,
                               any_frame_peak_torque_upper_nm=KT*max(norms)))
        rows.append(dict(method=method,load_from_nm=a,load_to_nm=b,source_speed_overshoot_rpm=over,
                         source_settling_s=settle,source_lost_sync=over is None,
                         conditional_pairs=stages))
    return rows


def virtual_to_rotor(d,q,delta):
    return math.sin(delta)*d+math.cos(delta)*q,-math.cos(delta)*d+math.sin(delta)*q


def true_to_virtual(x,t):
    # Native transform; source Eq33 verified separately.
    a,b=inverse_park(float(x[0]),float(x[1]),float(P*x[3]))
    return park(a,b,WREF*t)


def native_rhs(uab,load):
    def rhs(t,x):
        vd,vq=park(*uab,P*float(x[3]))
        return state_derivative(PMSMState.from_array(x),PMSMInput(vd,vq,load),MOTOR).as_array()
    return rhs


def virtual_rhs(uab,load):
    """Independent source Eq34 virtual coordinate equations, common held command."""
    u=complex(*uab)
    def rhs(t,z):
        d,q,w,delta=z
        v=u*complex(math.cos(WREF*t),-math.sin(WREF*t))
        torque=KT*(q*math.sin(delta)-d*math.cos(delta))
        return np.array([
            -R/L*d+WREF*q+FLUX/L*w*math.cos(delta)+v.real/L,
            -R/L*q-WREF*d-FLUX/L*w*math.sin(delta)+v.imag/L,
            P/J*(torque-load)-B/J*w,
            WREF-w,
        ])
    return rhs


def ref_state(x,t):
    d,q=true_to_virtual(x,t)
    return np.array([d,q,P*x[2],WREF*t+math.pi/2-P*x[3]])


def advance_reference(z,t,uab,load):
    step=TS/8
    f=virtual_rhs(uab,load)
    for k in range(8):
        z=rk4(f,t+k*step,z,step)
    return z


def load_at(k):
    return .2 if k<20000 else .4 if k<40000 else .6 if k<60000 else .4


def current_ref(mode,load):
    if mode=="fixed10":
        return 10.
    if mode=="fixed15":
        return 15.
    if mode=="oracle":
        # True applied load supplied to a fixed heuristic, not author estimator.
        return max(10.,(load+B*WM)/(KT*.9))
    raise ValueError("unknown conditional current schedule")


def ideal_barriers():
    # Eq35 reduced ideal-current, fixed virtual speed, pre-step equilibrium.
    # Effective potential derivative = Kt*I*sin(delta)-(TL+B*WM).
    # Positive barrier is a sufficient local first forward-saddle energy
    # separation with nonnegative damping; negative is not a proof of slip.
    rows=[]
    for mode in ("fixed10","fixed15","oracle"):
        for old,new in ((.2,.4),(.4,.6),(.6,.4)):
            old_i=min(CAP,current_ref(mode,old))
            new_i=min(CAP,current_ref(mode,new))
            a=(old+B*WM)/(KT*old_i)
            b=(new+B*WM)/(KT*new_i)
            row=dict(mode=mode,old_load_nm=old,new_load_nm=new,
                     old_static_ratio=a,new_static_ratio=b,
                     old_current_a=old_i,new_current_a=new_i)
            if max(a,b)>=1:
                rows.append(row | dict(status="missing_old_or_new_stable_equilibrium"))
                continue
            old_angle=math.asin(a)
            saddle=math.pi-math.asin(b)
            gap=(KT*new_i*(math.cos(old_angle)-math.cos(saddle))
                 -(new+B*WM)*(saddle-old_angle))
            rows.append(row | dict(status="conditional_ideal_current_barrier",
                                   old_equilibrium_rad=old_angle,
                                   new_forward_saddle_rad=saddle,
                                   effective_potential_gap_nm_rad=gap,
                                   below_forward_saddle_energy=gap>0))
    return rows


def initial(mode):
    iq_ref=min(CAP,current_ref(mode,.2))
    required=(.2+B*WM)/(KT*iq_ref)
    if not 0<required<1:
        raise ValueError("conditional initial equilibrium unavailable")
    delta=math.asin(required)
    idr,iqr=virtual_to_rotor(0.,iq_ref,delta)
    angle=(math.pi/2-delta)/P
    x=np.array([idr,iqr,WM,angle])
    ud=R*idr-WREF*L*iqr
    uq=R*iqr+WREF*(L*idr+FLUX)
    uv=inverse_park(ud,uq,P*angle)
    return x,CurrentPIState(*uv),delta


def coordinate_check():
    err=0.
    torque_err=0.
    for d,q,delta in itertools.product((-3.,0.,3.),(3.,10.,15.),(-.5,.5,1.2,2.)):
        x=np.array([*virtual_to_rotor(d,q,delta),WM,(math.pi/2-delta)/P])
        dv,qv=true_to_virtual(x,0.)
        err=max(err,abs(dv-d),abs(qv-q),abs(math.hypot(*x[:2])-math.hypot(d,q)))
        torque_err=max(torque_err,abs(KT*x[1]-KT*(q*math.sin(delta)-d*math.cos(delta))))
    return dict(cases=36,max_coordinate_a=err,max_torque_nm=torque_err)


def simulate(mode,*,steps=70000,reference_stride=100):
    if type(steps) is not int or not 1<=steps<=70000:
        raise ValueError("invalid conditional observation horizon")
    if type(reference_stride) is not int or reference_stride<1:
        raise ValueError("invalid independent local-check stride")
    x,pi,delta0=initial(mode)
    maxerr=np.zeros(4)
    checks=0
    peak_i=0.
    voltage_clips=reference_clips=actual_over=material_over=stable_out=0
    first_stable_exit=None
    first_slip=None
    status="conditional_horizon_complete"
    records=[]
    seg=None
    for k in range(steps):
        t=k*TS
        load=load_at(k)
        request=current_ref(mode,load)
        if seg is None or load!=seg["load_nm"]:
            seg=dict(load_nm=load,start_s=t,ticks=0,min_speed_rpm=None,max_speed_rpm=None,
                     max_abs_speed_deviation_rpm=0.,max_actual_current_a=0.,
                     actual_over_cap_ticks=0,actual_over_cap_1pct_ticks=0,
                     voltage_clips=0,reference_clips=0,
                     last_outside_2pct_s=None,terminal_speed_rpm=None,
                     terminal_rotor_dq_a=None,terminal_virtual_dq_a=None)
            records.append(seg)
        dv,qv=true_to_virtual(x,t)
        cmd=current_control_step(
            PI,pi,reference_d_a=0.,reference_q_a=request,
            measured_d_a=dv,measured_q_a=qv,period_s=TS,
        )
        pi=cmd.next_state
        uab=inverse_park(cmd.vd_v,cmd.vq_v,WREF*t)
        prior=x.copy()
        # Native model physically receives one stationary voltage over the source clock.
        x=rk4(native_rhs(uab,load),t,x,TS)
        tend=(k+1)*TS
        r=ref_state(x,tend)
        if k%reference_stride==0 or k%20000<5:
            z=advance_reference(ref_state(prior,t),t,uab,load)
            maxerr=np.maximum(maxerr,abs(r-z))
            checks+=1
        actual=math.hypot(*x[:2])
        speed=x[2]*60/math.tau
        delta=float(r[3])
        peak_i=max(peak_i,actual)
        over=int(actual>CAP+1e-8)
        actual_over+=over
        more=int(actual>CAP*1.01)
        material_over+=more
        voltage_clips+=int(cmd.voltage_limited)
        reference_clips+=int(cmd.current_reference_limited)
        seg["ticks"]+=1
        seg["min_speed_rpm"]=speed if seg["min_speed_rpm"] is None else min(
            seg["min_speed_rpm"],speed)
        seg["max_speed_rpm"]=speed if seg["max_speed_rpm"] is None else max(
            seg["max_speed_rpm"],speed)
        seg["max_abs_speed_deviation_rpm"]=max(seg["max_abs_speed_deviation_rpm"],abs(speed-RPM))
        seg["max_actual_current_a"]=max(seg["max_actual_current_a"],actual)
        seg["actual_over_cap_ticks"]+=over
        seg["actual_over_cap_1pct_ticks"]+=more
        seg["voltage_clips"]+=int(cmd.voltage_limited)
        seg["reference_clips"]+=int(cmd.current_reference_limited)
        if abs(speed-RPM)>.02*RPM:
            seg["last_outside_2pct_s"]=tend
        seg["terminal_speed_rpm"]=speed
        seg["terminal_rotor_dq_a"]=x[:2].tolist()
        seg["terminal_virtual_dq_a"]=r[:2].tolist()
        seg["terminal_power_angle_rad"]=delta
        seg["terminal_torque_nm"]=KT*x[1]
        # Eq39 exact mechanical acceleration load difference vs Te alone.
        accel_torque=KT*x[1]-load-B*x[2]
        seg["terminal_te_only_load_error_nm"]=float(KT*x[1]-load)
        seg["terminal_inertial_torque_nm"]=float(accel_torque)
        seg["terminal_ref_q_a"]=float(cmd.reference_q_a)
        if not 0<=delta<=math.pi/2:
            stable_out+=1
            if first_stable_exit is None:
                first_stable_exit=tend
        if abs(delta-delta0)>=math.tau:
            first_slip=tend
            status="conditional_unwrapped_phase_slip"
            break
        if actual>2*CAP or abs(speed)>4*RPM:
            status="conditional_state_guard"
            break
    for idx,seg in enumerate(records):
        # Operational ±2% metric, not the unknown source criterion. 'None'
        # denotes last sample outside, phase slip/guard or no subsequent window.
        if ((idx==len(records)-1 and status!="conditional_horizon_complete")
                or abs(seg["terminal_speed_rpm"]-RPM)>.02*RPM):
            settled=None
        elif seg["last_outside_2pct_s"] is None:
            settled=0.
        else:
            settled=seg["last_outside_2pct_s"]+TS-seg["start_s"]
        seg["conditional_sustained_entry_2pct_s"]=settled
        seg["observed_duration_s"]=seg["ticks"]*TS
    return dict(mode=mode,status=status,accepted_ticks=sum(a["ticks"] for a in records),
                reference_check_stride=reference_stride,reference_local_checks=checks,
                max_reference_virtual_current_diff_a=float(max(maxerr[:2])),
                max_reference_electrical_speed_diff_rad_s=float(maxerr[2]),
                max_reference_power_angle_diff_rad=float(maxerr[3]),
                initial_power_angle_rad=delta0,peak_actual_current_a=peak_i,
                actual_over_cap_ticks=actual_over,actual_over_cap_1pct_ticks=material_over,
                voltage_clips=voltage_clips,
                reference_clips=reference_clips,stable_interval_exit_ticks=stable_out,
                first_stable_interval_exit_s=first_stable_exit,
                first_unwrapped_phase_slip_s=first_slip,segments=records)


def run(pdf):
    source=verify_source(pdf)
    return dict(doi=DOI,source_sha256=PDF_SHA,runner_sha256=sha(Path(__file__).read_bytes()),
                core_sha256=PINS,source=source,table10=table_witness(),
                source_parameters=dict(r_ohm=R,l_h=L,flux_wb=FLUX,pole_pairs=P,j_kg_m2=J,
                                       b_nm_s_per_rad=B,bus_v=BUS,period_s=TS,
                                       kp=KP,ki=KI,current_limit_a=CAP,max_ref_rpm=RPM),
                coordinate=coordinate_check(),ideal_current_barriers=ideal_barriers(),
                native=[simulate(k) for k in ("fixed10","fixed15","oracle")],
                original_scientific_acceptance=False,independent_hardware_acceptance=False,
                scope="Source Table10 labels and conditional source Eq33/34 virtual-frame current "
                      "control/physical PMSM load steps, fixed virtual 450rpm; no author "
                      "frequency/current-compensation gain or adaptive schedule, no source raw "
                      "current convention, original controller, loss-sync or hardware inference.")


def stage_bytes(stream,raw):
    if stream.write(raw)!=len(raw):
        raise OSError("short staged result write")
    stream.flush()
    os.fsync(stream.fileno())


def publish(pdf,output,*,verify_only=False):
    # Trusted operator-local nonconcurrent publication; no overwrite.
    src=Path(pdf).absolute()
    dst=Path(output).absolute()
    if (src.resolve()!=src or dst.parent.resolve()!=dst.parent or ".." in dst.parts
            or dst.is_relative_to(src.parent)):
        raise ValueError("canonical separate output required")
    found=dst.lstat() if os.path.lexists(dst) else None
    if verify_only:
        if found is None or not stat.S_ISREG(found.st_mode) or found.st_size>1048576:
            raise ValueError("verify-only requires bounded regular result")
    elif found is not None:
        raise FileExistsError("output already exists")
    raw=(json.dumps(run(src),indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if verify_only:
        fd=os.open(dst,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as stream:
            st=os.fstat(stream.fileno())
            if (not stat.S_ISREG(st.st_mode) or (st.st_dev,st.st_ino)!=(found.st_dev,found.st_ino)
                    or stream.read(len(raw)+1)!=raw):
                raise ValueError("existing result differs from replay")
        return
    temp=dst.parent/(".zhou-if-load-stage-"+secrets.token_hex(16))
    fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb") as stream:
            stage_bytes(stream,raw)
        os.link(temp,dst,follow_symlinks=False)
    finally:
        temp.unlink()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args()
    publish(a.pdf,a.output,verify_only=a.verify_only)


if __name__=="__main__":
    main()
