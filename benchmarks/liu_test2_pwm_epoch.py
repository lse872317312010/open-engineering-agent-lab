"""Liu Test2 source-clock local causal discriminator; not original switching replay."""
from __future__ import annotations

import cmath
import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks import liu_source_test2 as prior
from benchmarks.track_e import liu
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import _advance_stationary, average_svpwm, decoupling_voltage
from oeal.models import PMSMInput, PMSMState, state_derivative
from oeal.transforms import inverse_park

ROOT = Path(__file__).resolve().parents[1]
PRIOR_SHA = "e8da5afa42fc11aba9298b016d4ab42afccf29c0fa13614ebbd97d005906c974"
EVENT = 8*liu.HZ
START = EVENT-20
POST = 2000  # 10 ms conditional, no steady settling inference.
STOP = EVENT+POST
CASES = {
    "5us_immediate": (1,0,0),
    "100us_phase0": (20,0,0),
    "100us_phase50us": (20,10,0),
    "100us_phase0_delay100us": (20,0,20),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(v):
    return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def verified(pdf):
    p = ROOT/"benchmarks/liu_source_test2.py"
    if p.resolve()!=p or sha(p.read_bytes())!=PRIOR_SHA or Path(prior.__file__).resolve()!=p:
        raise ValueError("reviewed Test2 runner differs")
    prior.verify_source(pdf)


def initial(law):
    m = replace(liu.NOM, inertia_kg_m2=3*liu.NOM.inertia_kg_m2,
                flux_linkage_wb=1.1*liu.NOM.flux_linkage_wb,
                viscous_friction_nms=6*liu.NOM.viscous_friction_nms)
    th,w,a=liu.reference(2,START)
    kt=1.5*m.pole_pairs*m.flux_linkage_wb
    iq=(m.inertia_kg_m2*a+m.viscous_friction_nms*w)/kt
    rho=a-liu.ALPHA*iq+liu.BETA*w
    state=PMSMState(0.,iq,w,th)
    mem=(-rho,0.,0.) if law=="cta" else (0.,w,rho)
    pi=CurrentPIState(0.,liu.NOM.stator_resistance_ohm*iq+
                      liu.NOM.pole_pairs*w*(m.flux_linkage_wb-liu.NOM.flux_linkage_wb))
    return m,state,mem,pi


def flux(m,s):
    rotor=cmath.exp(1j*m.pole_pairs*s.mechanical_angle_rad)
    cur=rotor*complex(s.id_a,s.iq_a)
    return m.d_inductance_h*cur+m.flux_linkage_wb*rotor,cur


def local_case(law,name):
    if law not in liu.OBS or name not in CASES:
        raise ValueError("unreviewed local case")
    period,phase,delay=CASES[name]
    m,s,mem,pi=initial(law)
    start=s.as_array().tolist()
    initial_mem=list(mem)
    initial_pi=[pi.integral_d_v,pi.integral_q_v]
    kt=1.5*m.pole_pairs*m.flux_linkage_wb
    pending={}
    applied=None
    issued=START  # generation epoch of currently applied voltage
    last_issue_tick=START
    last_issued=None
    ages=[]
    issued_ages=[]
    samples=[]
    event_age=None
    event_ports=None
    event_jump=None
    max_flux=max_momentum=max_angle=0.
    max_candidate_delta=max_issued_delta=0.
    max_candidate_magnitude=max_applied_magnitude=0.
    sat=high=0
    max_current=max_iqref=0.
    for k in range(START,STOP):
        load=0. if k<EVENT else 3.
        ref=liu.reference(2,k)
        iq,rates=liu.control(s,ref,mem,law,False)
        fd,fq=decoupling_voltage(liu.NOM,s)
        cmd=current_control_step(liu.PI,pi,reference_d_a=0.,reference_q_a=iq,
                                 measured_d_a=s.id_a,measured_q_a=s.iq_a,period_s=liu.DT,
                                 feedforward_d_v=fd,feedforward_q_v=fq)
        if cmd.current_reference_limited:
            raise ValueError("unexpected current reference clipping")
        cand=complex(*average_svpwm(*inverse_park(cmd.vd_v,cmd.vq_v,
                                                 m.pole_pairs*s.mechanical_angle_rad),liu.VDC)[:2])
        if abs(cand)>liu.VDC/math.sqrt(3)+1e-10:
            raise ValueError("candidate voltage outside circular limit")
        if applied is None:
            # No pre-window PWM history available: initialize identical candidate
            # and epoch for every case, including delayed branch.
            applied=cand
            last_issued=cand
        if k%period==phase:
            last_issue_tick=k
            last_issued=cand
            pending[k+delay]=(k,cand)
        if k in pending:
            issued,applied=pending.pop(k)
        age=k-issued
        if age<0 or age>period-1+delay or abs(applied)>liu.VDC/math.sqrt(3)+1e-10:
            raise ValueError("held voltage/epoch domain differs")
        if k==EVENT:
            event_age=age
            event_ports={"candidate_alpha_beta_V":[cand.real,cand.imag],
                         "last_issued_alpha_beta_V":[last_issued.real,last_issued.imag],
                         "applied_alpha_beta_V":[applied.real,applied.imag],
                         "candidate_tick":k,"last_issue_tick":last_issue_tick,
                         "applied_generation_tick":issued,
                         "last_issued_age_us":(k-last_issue_tick)*5}
            jump=(state_derivative(s,PMSMInput(0.,0.,3.),m).mechanical_speed_rad_s-
                  state_derivative(s,PMSMInput(0.,0.,0.),m).mechanical_speed_rad_s)
            event_jump=jump
        a,b=flux(m,s)
        new=_advance_stationary(m,s,applied.real,applied.imag,load,liu.DT)
        aa,bb=flux(m,new)
        max_flux=max(max_flux,abs((aa-a)/liu.DT+m.stator_resistance_ohm*(b+bb)/2-applied))
        max_momentum=max(max_momentum,abs(
            m.inertia_kg_m2*(new.mechanical_speed_rad_s-s.mechanical_speed_rad_s)/liu.DT
            +m.viscous_friction_nms*(new.mechanical_speed_rad_s+s.mechanical_speed_rad_s)/2
            +load-kt*(new.iq_a+s.iq_a)/2))
        max_angle=max(max_angle,abs(
            (new.mechanical_angle_rad-s.mechanical_angle_rad)/liu.DT
            -(new.mechanical_speed_rad_s+s.mechanical_speed_rad_s)/2))
        mem=tuple(x+liu.DT*r for x,r in zip(mem,rates,strict=True))
        pi=cmd.next_state  # computed limit, not feedback of held actuation.
        s=new
        if k>=EVENT:
            ages.append(age)
            issued_ages.append(k-last_issue_tick)
            e=liu.reference(2,k+1)[0]-s.mechanical_angle_rad
            samples.append([e,s.mechanical_speed_rad_s,s.id_a,s.iq_a])
            cur=math.hypot(s.id_a,s.iq_a)
            max_current=max(max_current,cur)
            max_iqref=max(max_iqref,abs(iq))
            max_candidate_delta=max(max_candidate_delta,abs(cand-applied))
            max_issued_delta=max(max_issued_delta,abs(last_issued-applied))
            max_candidate_magnitude=max(max_candidate_magnitude,abs(cand))
            max_applied_magnitude=max(max_applied_magnitude,abs(applied))
            sat+=cmd.voltage_limited
            high+=cur>4.
    if max(max_flux,max_momentum,max_angle)>1e-5 or abs(event_jump+3/m.inertia_kg_m2)>1e-9:
        raise ValueError("independent all-interval source balance differs")
    v=np.array(samples)
    row=dict(law=law,case=name,initial_state=start,initial_controller_memory=initial_mem,
             initial_pi_integral_dq_V=initial_pi,period_us=period*5,phase_us=phase*5,
             additional_application_delay_us=delay*5,event_applied_age_us=event_age*5,
             post_age_min_max_us=[min(ages)*5,max(ages)*5],
             post_last_issued_age_min_max_us=[min(issued_ages)*5,max(issued_ages)*5],
             event_ports=event_ports, candidate_applied_max_delta_V=max_candidate_delta,
             last_issued_applied_max_delta_V=max_issued_delta,
             post_max_candidate_magnitude_V=max_candidate_magnitude,
             post_max_applied_magnitude_V=max_applied_magnitude,
             load_acceleration_jump_rad_s2=event_jump,
             local_position_peak_deg=math.degrees(float(np.max(abs(v[:,0])))),
             endpoint_position_error_deg=math.degrees(float(v[-1,0])),
             endpoint_speed_rad_s=float(v[-1,1]),endpoint_iq_A=float(v[-1,3]),
             post_peak_actual_current_A=max_current,post_peak_abs_iq_ref_A=max_iqref,
             post_candidate_voltage_limit_ticks=sat,post_dq_magnitude_gt_4A_ticks=high,
             all_interval_residual_maxima={"stationary_flux_V":max_flux,
                                          "momentum_Nm":max_momentum,"angle_rate_rad_s":max_angle})
    return row,v


def run(pdf):
    verified(pdf)
    rows=[]
    for law in liu.OBS:
        baseline=None
        for name in CASES:
            row,vs=local_case(law,name)
            if baseline is None:
                baseline=vs
            err=vs-baseline
            row.update(max_difference_vs_5us_same_init={"position_deg":math.degrees(
                float(np.max(abs(err[:,0])))),"speed_rad_s":float(np.max(abs(err[:,1]))),
                "dq_A":float(np.max(np.linalg.norm(err[:,2:],axis=1)))})
            rows.append(row)
    return dict(schema="oeal.liu-test2-pwm-epoch/1",doi=prior.DOI,
                source_pdf_sha256=prior.PDF_SHA,prior_runner_sha256=PRIOR_SHA,
                prior_core_pins=prior.PINS,runner_sha256=sha(Path(__file__).read_bytes()),
                source_Table5=liu.TABLES[1],source_sample_us=5,source_pwm_hz=10000,
                source_dc_bus_V=300,source_pi_bandwidth_Hz=500,source_load_Nm=[0,3],
                source_mismatch_J_flux_B=[3,1.1,6],local_start_s=START/liu.HZ,
                local_event_s=8,local_stop_s=STOP/liu.HZ,
                native_local_periods=len(rows)*(STOP-START),post_periods_per_case=POST,rows=rows,
                source_current_peak_rms_unknown=True,source_pwm_update_epoch_unknown=True,
                source_ideal_step_bounded_derivative_assumption_fails=True,
                source_sufficient_a4_bound_fails=True,author_switching_model_reproduced=False,
                author_test2_history_reproduced=False,original_numerical_acceptance=False,
                independent_hardware=False,
                scope=("Local same-initial-state causal clock hypotheses. Existing averaged "
                       "stationary "
                       "voltage native RK4, 5us controller/observer/PI computation; held candidate "
                        "actuation schedule only differs. PI next state computed own limited "
                       "command "
                       "not held feedback. No exact author PWM or prior history, no fitted gains, "
                       "no whole 8-10s metric or settlement inference."))


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    print(canonical(run(p.parse_args().pdf)).decode(),end="")
