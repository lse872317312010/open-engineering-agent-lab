"""Wang et al. Static motor limits, elastic output torque and independent readout gates."""
import math
from dataclasses import asdict, replace
from functools import partial

import numpy as np

from benchmarks.track_e import wang
from experiments.track_e_joint import drive as d
from experiments.track_e_joint import reference as ref
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import decoupling_voltage
from oeal.models import PMSMState, electromagnetic_torque
from oeal.multiphysics import coupled_rhs, joint_terms, rk4
from oeal.transforms import inverse_park

DOI = wang.DOI
N, H, DT = d.N, d.H, d.TS
RATED, PEAK, DEMAND = 107., 169., 3.32  # Table 1, first two at reducer, last at motor
FRAMES = 160
MU = 1/(1/d.JM+1/d.JL)
OMEGA = math.sqrt(d.K/MU)
ROLL = {"rolling": 750, "line_1000": 1000, "phase_1000": 1000}
DIRECT = ("balanced", "capped", "damped", "phase", *ROLL)
FEEDBACK = {"pi": "wpi", "printed": "w29", "opposite": "w29_alt", "mirror": "w29"}
STATE = d.INNER[:11]+["electromagnetic_nm", "twist_rad", "slip_rad_s"]
COMMAND = ["time_s", "load_nm"]+d.INNER[13:]
ROWS = [(2,"FOC",11,25),(2,"ADRC",5,9),(3,"FOC",12,28),(3,"ADRC",5,13)]


def fixture(key):
    d.require(key in (*DIRECT,*FEEDBACK), "unknown Wang case")
    # Phase peak dq voltage. For a line-to-line rms label divide by sqrt(3).
    psi = 13.6*math.sqrt(2 if key.startswith("phase") else 2/3)/(1000*math.tau/60)
    m = replace(d.MOTOR, **wang.PHASE, flux_linkage_wb=psi/d.MOTOR.pole_pairs)
    kt = electromagnetic_torque(PMSMState(iq_a=1), m)
    zeta = .25 if key=="damped" else 0.
    joint = replace(d.JOINT, damping_nms=N**2*2*zeta*MU*OMEGA)
    lim = RATED/(N*kt)
    c,p = d.hardware(d.Condition(amps=lim))
    c = replace(c,duration_s=FRAMES*H)
    ki = m.stator_resistance_ohm*c.bandwidth_per_s
    kp = m.d_inductance_h*c.bandwidth_per_s
    p = replace(p,kp_d_v_per_a=kp,kp_q_v_per_a=kp,ki_d_v_per_as=ki,ki_q_v_per_as=ki)
    return m,joint,c,p,kt,zeta


def initial(key):
    w=ROLL.get(key,0)*math.tau/60
    return [0.,0.,0.,w,0.,w/N,25.,25.,25.]


def direct_q(key,cap,kt):
    return cap if key=="balanced" or key in ROLL else DEMAND/kt


def spec():
    cases={}
    for key in (*DIRECT,*FEEDBACK):
        m,j,c,p,kt,zeta=fixture(key)
        cases[key]=dict(motor=asdict(m),joint=asdict(j),control=asdict(c),pi=asdict(p),
                        kt_nm_per_a=kt,zeta=zeta,load_nm=-RATED if key=="mirror" else RATED,
                        law=FEEDBACK.get(key,"constant current request"),
                        initial=initial(key),initial_rpm=ROLL.get(key,0),
                        raw_q_a=None if key in FEEDBACK else direct_q(key,c.current_limit_a,kt))
    return dict(doi=DOI,url=wang.URL,
        source="Table 1, Eqs. 14–17,22–24,29,35. Tables 2–3, Figs. 13–14,16–17.",
        revision="MDPI updated PDF 14 May 2025, pp. 7–11,13,15–16,18–19. CC BY 4.0.",
        gap="Unavailable robot gains, damping, Eq.19 conversion, TD, poses and joint data.",
        table1=dict(motor_rated_nm=DEMAND,motor_rated_a=19.4,rated_rpm=1500,
                    reducer_rated_nm=RATED,reducer_peak_nm=PEAK,n=N,
                    back_emf_vrms_per_krpm=13.6,phase_r_ohm=.25,phase_l_h=.0049),
        table_rows=["table","law","motor_half_rpm","error_half_arcsec"],
        table_data=[list(row) for row in ROWS],
        intervention="Output load step at t=0. Positive torque opposes positive speed.",
        start="Rest or common speed, zero currents, zero PI states and prior voltage.",
        rolling="750 rpm at half rating, 1000 rpm per Fig.8 as initial motor speed only.",
        hypothesis="Does N|Kt iq_ref| <= 107 Nm imply |shaft| <= 169 Nm?",
        cap="engineering current reference cap 107/(81 Kt). Hardware limit unknown.",
        mapping="Table 1 phase R,L as equal dq. Back EMF line rms except phase* cases.",
        mechanics="synthetic E Joint. e=theta_m-N theta_o. Tshaft=N(K e+D e_dot).",
        clock="states include endpoint. Commands cover left endpoints. Simultaneous encoding.",
        dt_s=DT,frame_s=H,link_s=wang.LINK_S,read_tick=d.READ,bits=wang.BITS,
        thermal=asdict(d.host.THERMAL),inverter=asdict(d.host.INVERTER),
        regulator="E Joint wpi, w29 total z3, or w29_alt. Zero reference. Freeze on excess.",
        kp=d.prior.KP,ki=d.prior.KI,beta=d.prior.BETA.tolist(),b0=1/d.JM,cases=cases)


def simulate(key):
    m,j,c,g,kt,_=fixture(key)
    law=FEEDBACK.get(key)
    # Adapter uses torque units. The legacy d.control map uses d.KT internally.
    aw = d.Condition(amps=RATED/(N*d.KT))
    load=-RATED if key=="mirror" else RATED
    plant=partial(coupled_rhs,motor=m,joint=j,thermal=d.host.THERMAL,
                  control=c,inverter=d.host.INVERTER,load_nm=load)
    x=np.array(initial(key))
    z,v,y,p=CurrentPIState(),(0.,0.),np.zeros(4),d.ZERO
    ask=0. if law else direct_q(key,c.current_limit_a,kt)
    rows,commands,outer=[],[],[]
    for k in range(FRAMES*d.STRIDE+1):
        t=k*DT
        s=PMSMState(x[0],x[1],x[3],x[2])
        te=electromagnetic_torque(s,m)
        _,delta,rate,tau=joint_terms(x[2:6],j)
        rows.append([t,*x,tau,te,N*delta,N*rate])
        d.require(x[6]<d.host.THERMAL.stop_winding_c and x[8]<d.host.THERMAL.stop_board_c,
                  "thermal stop")
        if k==FRAMES*d.STRIDE:
            break
        frame,phase=divmod(k,d.STRIDE)
        if law and not phase:
            p=d.capture(x,p)._replace(torque=te)
        if law and phase==d.READ:
            vals,y=d.control(law,y,(0.,0.,0.),p,aw)
            ask=vals[2]/kt
            outer.append([t,frame*H,0.,0.,0.,*p,*vals])
        fd,fq=decoupling_voltage(m,s)
        cmd=current_control_step(g,z,reference_d_a=0.,reference_q_a=ask,
                measured_d_a=x[0],measured_q_a=x[1],period_s=DT,
                feedforward_d_v=fd,feedforward_q_v=fq)
        commands.append([t,load,ask,cmd.reference_q_a,cmd.vd_v,cmd.vq_v,*v,
                    z.integral_d_v,z.integral_q_v,cmd.current_reference_limited,cmd.voltage_limited])
        z=cmd.next_state
        rhs=partial(plant,alpha=v[0],beta=v[1])
        v=inverse_park(cmd.vd_v,cmd.vq_v,m.pole_pairs*x[2])
        x=rk4(rhs,t,x,DT)
    data={key:(STATE,np.array(rows)),key+"_drive":(COMMAND,np.array(commands))}
    if law:
        data[key+"_outer"]=(d.columns(law),np.array(outer))
    return data


def table_checks():
    """Necessity under common secants. No time pairing of the different plot windows."""
    rows=[]
    for table,law,rpm,e in ROWS:
        # One rpm is 21600 arcsec/s. The phase offset cancels for a common difference.
        bound=2*e/(21600*H)
        rows.append(dict(table=table,law=law,motor_half_rpm=rpm,error_half_arcsec=e,
            max_relative_secant_rpm=bound,min_output_motion_rpm=(rpm-bound)/N,
            min_with_last_digit_rpm=(rpm-.5-2*(e+.5)/(21600*H))/N,
            twist_only_max_interval_s=2*e/(21600*rpm)))
    return dict(rows=rows,
                condition="same support, 1 ms secants, common reference, motor peak attained",
                paired_observations=False,
                reason="Figs. 13 and 14, 16 and 17 show nonoverlapping clock windows")


def ideal(zeta):
    """Peak of held matched steps in the ideal mechanical port."""
    theta=2*math.acos(zeta)
    peak_s=theta/(OMEGA*math.sqrt(1-zeta*zeta))
    peak_nm=RATED*(1+math.exp(-zeta*OMEGA*peak_s))
    return dict(peak_s=peak_s,peak_nm=peak_nm,exceeds=peak_nm>PEAK)


def dynamics(x,u,m,kt,zeta):
    """Independent actuator and one-interval mechanical identities from actual torque."""
    from scipy.linalg import expm

    check=ref.check
    _,i,q,angle,w,phi,v,tw,tc,tb,shaft,te,e,slip=x.T
    check(te,kt*q,"Eq23")
    check(e,angle-N*phi,"Eq14")
    check(slip,w-N*v,"Eq14 speed")
    check(shaft,N*(d.K*e+2*zeta*MU*OMEGA*slip),"shaft port")
    hold=u[:,6]+1j*u[:,7]
    current=i+1j*q
    flux=m.flux_linkage_wb
    z=u[:,8]+1j*u[:,9]
    err=1j*u[:,3]-current[:-1]
    trial=z+.5e3*DT*err
    raw=trial+9.8*err+7j*w[:-1]*(.0049*current[:-1]+flux)
    radius=48/math.sqrt(3)
    limited=raw*radius/np.maximum(radius,abs(raw))
    check(u[:,11],(abs(raw)>radius).astype(float),"voltage flag",0)
    check(u[:,4]+1j*u[:,5],limited,"voltage")
    check(hold,np.r_[0j,(limited*np.exp(7j*angle[:-1]))[:-1]],"hold")
    check(z,np.r_[0j,(trial+(1-np.exp(-2000*DT))*(limited-raw))[:-1]],"antiwindup")

    # Both one-sided slopes use the same held stationary voltage, including the endpoint.
    rs=.25*(1+.00393*(tw-25))
    winding=(1.5*rs*abs(current)**2-(tw-tc)/.8)/60
    case=((tw-tc)/.8+(tb-tc)/1.2+2*zeta*MU*OMEGA*slip**2-(tc-25)/2)/200
    board=(.03*abs(current)**2+2.4*abs(current)-(tb-tc)/1.2-(tb-25)/4)/25
    heat=np.column_stack([winding,case,board])
    dt_heat=check(np.diff(x[:,7:10],axis=0),DT*(heat[:-1]+heat[1:])/2,"heat",1e-6)
    def slopes(k):
        volts=hold*np.exp(-7j*angle[k])
        psi=.0049*current[k]+flux
        a=(te[k]-shaft[k]/N)/d.JM
        f=(volts-rs[k]*current[k]-7j*w[k]*psi)/.0049
        g=(-7j*(w[k]*volts+a*psi+.0049*w[k]*f)-rs[k]*f-
           .25*.00393*winding[k]*current[k])/.0049
        return f,g
    a,da=slopes(slice(None,-1))
    b,db=slopes(slice(1,None))
    dt_i=check(np.diff(current),DT*(a+b)/2+DT**2*(da-db)/12,"Eq22",1e-6)
    # Twist, relative rate, weighted angle/speed, cubic Te and constant external load.
    total=d.JM+d.JL
    mech=np.column_stack([e,slip,(d.JM*angle+d.JL*N*phi)/total,(d.JM*w+d.JL*N*v)/total])
    mat=np.zeros((9,9))
    mat[0,1]=mat[2,3]=DT
    mat[1,[0,1,4,8]]=DT*np.array([-OMEGA**2,-2*zeta*OMEGA,1/d.JM,1/(N*d.JL)])
    mat[3,[4,8]]=DT*np.array([1/total,-1/(N*total)])
    mat[4,5],mat[5,6],mat[6,7]=1.,2.,3.
    pred=expm(mat)[:4]
    slope=DT*kt*a.imag
    ds=DT*kt*b.imag
    args=np.column_stack([mech[:-1],te[:-1],slope,3*np.diff(te)-2*slope-ds,
                          slope+ds-2*np.diff(te),u[:,1]])
    defect=mech[1:]-args@pred.T
    relative=ref.peak(defect[:,::2])
    speed=ref.peak(defect[:,1::2])
    reverse=ref.peak(defect[:,1]+2*u[:,1]*pred[1,8])
    d.require(relative<1e-9 and speed<5e-7 and reverse>.01,"load impulse")
    return dict(heat_c=dt_heat,current_a=dt_i,angle_rad=relative,speed_rad_s=speed,
                reversed_load_defect_rad_s=reverse)


def rolling_check(x,m,kt):
    # Per-interval first-exit check from each recorded left state, no damping.
    # Nonnegative copper losses. The rotating dq coupling drops out of d|i|/dt.
    w=1500*math.tau/60
    cap=48/math.sqrt(3)
    q=RATED/(N*kt)
    span=np.hypot(x[:,1],x[:,2])
    i_upper=max(span)+DT*(cap+7*m.flux_linkage_wb*w)/.0049
    dm=DT*(kt*19.4+300/N)/d.JM
    do=DT*(300+107)/(N*N*d.JL)
    shaft=ref.peak(x[:,10])+DT*N*d.K*(w+N*2)
    d.require(i_upper<19.4 and ref.peak(x[:,4])+dm<w and ref.peak(x[:,6])+do<2
              and shaft<300,"local excursion box")
    speed=x[0,4]
    volts=math.hypot(7*speed*.0049*q,.25*q+7*speed*m.flux_linkage_wb)
    return dict(zero_id_steady_v=volts,dc_limit_v=cap,voltage_possible=volts<=cap,
                motor_floor_rad_s=float(min(x[:,4])-dm),
                output_floor_rad_s=float(min(x[:,6])-do),
                local_current_ceiling_a=float(i_upper),local_shaft_ceiling_nm=float(shaft))


def per_case(key,streams):
    req,check=d.require,ref.check
    m,_,c,_,kt,zeta=fixture(key)
    law=FEEDBACK.get(key)
    def read(suffix,header,n):
        names,data=streams[key+suffix]
        req(list(names)==header and data.shape==(n,len(header)) and np.isfinite(data).all(),
            "stream layout")
        return data
    ticks=FRAMES*d.STRIDE
    x=read("",STATE,ticks+1)
    u=read("_drive",COMMAND,ticks)
    check(x[:,0],DT*np.arange(ticks+1),"states",0)
    check(u[:,0],x[:-1,0],"control",0)
    check(x[0,1:10],initial(key),"initial",0)
    check(u[:,1],-RATED if key=="mirror" else RATED,"load",0)
    lim=c.current_limit_a
    result={}
    if law:
        y=read("_outer",d.columns(law),FRAMES)
        check(y[:,0],u[d.READ::d.STRIDE,0],"dispatch",0)
        check(y[:,1],H*np.arange(FRAMES),"capture",0)
        check(y[:,2:5],0.,"zero command",0)
        captured=x[:-1:d.STRIDE]
        codes=np.rint(captured[:,3:6:2]/wang.PITCH)*wang.PITCH
        check(y[:,5:7],codes,"encoder",0)
        check(y[:,7],np.diff(codes[:,0],prepend=0.)/H,"secant")
        delta=codes[:,0]-N*codes[:,1]
        v=np.diff(delta,prepend=0.)/H
        check(y[:,8:11],np.column_stack([delta,v,np.diff(v,prepend=0.)/H]),"residual")
        check(y[:,11],captured[:,11],"torque latch")
        result.update(ref.regulator(law,d.Condition(amps=RATED/(N*d.KT)),
                                    dict(zip(d.columns(law),y.T,strict=True))))
        check(u[:,2],np.r_[0.,np.repeat(y[:,14]/kt,d.STRIDE)[:-1]],"request hold")
        check(y[:,15],kt*u[d.READ::d.STRIDE,3],"accepted")
        ref_speed=np.diff(codes[:,1],prepend=0.)/H
        check(y[:,7]-N*ref_speed,v,"Eq17 discrete speed")
        req(ref.peak(v)<=np.ptp(delta)/H+1e-9,"secant support")
        result.update(frozen_frames=int(sum(y[:,16]==0)),motor_secant_peak_rad_s=ref.peak(y[:,7]),
                      coded_twist_span_rad=float(np.ptp(delta)),
                      peak_secant_difference_rad_s=ref.peak(v))
    else:
        check(u[:,2],direct_q(key,lim,kt),"direct request")
        result["ideal"]=ideal(zeta)
    check(u[:,3],np.clip(u[:,2],-lim,lim),"current cap")
    check(u[:,10],(abs(u[:,2])>lim).astype(float),"current flag",0)
    result["reference"]=dynamics(x,u,m,kt,zeta)
    shaft=abs(x[:,10])
    hit=np.flatnonzero(shaft>PEAK)
    work=-u[:,1]*np.diff(x[:,5])
    result.update(load_work_j=float(sum(work)),positive_work_j=float(sum(work[work>0])),
                  max_tick_input_j=float(max(work)),output_min_rad_s=float(min(x[:,6])))
    if key in ROLL:
        envelope=rolling_check(x,m,kt)
        req(envelope["output_floor_rad_s"]>0 and envelope["motor_floor_rad_s"]>0
            and max(work)<0,"active load in moving control")
        result["rolling"]=envelope
    result.update(peak_shaft_nm=float(max(shaft)),peak_shaft_s=float(x[shaft.argmax(),0]),
                  peak_exceeded=bool(len(hit)), peak_at_end=bool(shaft.argmax()==ticks),
                  first_over_s=float(x[hit[0],0]) if len(hit) else None,
                  motor_scaled_at_peak_nm=float(N*x[shaft.argmax(),11]),
                  kinetic_term_at_peak_nm=float(N*x[shaft.argmax(),11]-x[shaft.argmax(),10]),
                  exceed_samples=int(len(hit)),peak_motor_scaled_nm=N*ref.peak(x[:,11]),
                  max_scaled_reference_nm=N*kt*ref.peak(u[:,3]),peak_motor_rad_s=ref.peak(x[:,4]),
                  current_limited_ticks=int(sum(u[:,10])),voltage_limited_ticks=int(sum(u[:,11])),
                  span_s=FRAMES*H)
    return result


def verify(streams):
    keys=(*DIRECT,*FEEDBACK)
    names={k+s for k in keys for s in ("","_drive")}|{k+"_outer" for k in FEEDBACK}
    d.require(set(streams)==names,"unexpected traces")
    result={k:per_case(k,streams) for k in keys}
    direct=ref.check(streams["balanced"][1],streams["capped"][1],"equal clipped drive",0)
    mirror=ref.check(streams["printed"][1],streams["mirror"][1]*
                     np.array([1,1,-1,-1,-1,-1,-1,1,1,1,-1,-1,-1,-1]),"load reversal")
    return dict(cases=result,equal_state_defect=direct,mirror_defect=mirror,
                peak_failures=[k for k in result if result[k]["peak_exceeded"]],
                dissipative_failures=[k for k in ROLL if result[k]["peak_exceeded"]],
                static_hypothesis_refuted=bool(result["capped"]["peak_exceeded"] and
                    result["capped"]["max_scaled_reference_nm"]<=RATED+1e-10),
                table_checks=table_checks(),scope="synthetic load step, no six-axis replay")


def run():
    streams={name:data for key in (*DIRECT,*FEEDBACK)
             for name,data in simulate(key).items()}
    return verify(streams),streams
