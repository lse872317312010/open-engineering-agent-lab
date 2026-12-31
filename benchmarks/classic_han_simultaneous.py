"""Han Eq26 same-sample algebraic hypothesis distinct from prior explicit clocks."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import classic_han_full_adrc as prior
from benchmarks.classic_han_td_reachability import fhan
from oeal.multiphysics import rk4

ROOT=Path(__file__).resolve().parents[1]
PINS={
    "benchmarks/classic_han_full_adrc.py": (
        "98fb8fb7afbfab2c371a68d87e07e7331bc4d75f2c2af9226d4e0a65b84d7764"),
    "benchmarks/classic_han_td_reachability.py": (
        "13e3dac2ccd16748295951569aa018fd14c0d0513bc6ddeaa567998e1ad46453"),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
DOI="10.1109/TIE.2008.2011621"
H,B0,H1=.002,1.,.008
SOURCE_URL="https://mechatronics.ucmerced.edu/sites/g/files/ufvvjh1226/f/page/documents/04796887_0.pdf"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(v):
    return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def scale(variant,h1):
    if variant not in ("printed","dimensional") or not math.isfinite(h1) or h1<=0:
        raise ValueError("unsupported fhan scale")
    return h1*prior.R**2 if variant=="printed" else h1*h1*prior.R


def contraction(variant,h1):
    # |da/dv|<=2h1 even at piece transitions, clip is nonexpansive.
    # F'(u)=c*h*fhan_v (b0 cancels), so the bound is dimensionless.
    return 2*prior.C*H*prior.R*h1/scale(variant,h1)


def boundary_check(variant):
    d=scale(variant,H1)
    cap=2*prior.R*H1/d
    slopes=[]
    parity=0.
    for e in (-3*d,-d,0.,d,3*d):
        # y=e+h1*v1=±d, and inner a=e+2*h1*v1=±d.
        points=[(-e+s*d)/H1 for s in (-1.,1.)]
        points += [(-e+s*d)/(2*H1) for s in (-1.,1.)]
        eps=d/H1*1e-6
        for v in points:
            a=fhan(e,v-eps,prior.R,H1,variant)
            b=fhan(e,v+eps,prior.R,H1,variant)
            slopes.append((b-a)/(2*eps))
            parity=max(parity,abs(fhan(e,v,prior.R,H1,variant)-
                                  prior.alternative_fhan(e,v,prior.R,H1,variant)))
    if min(slopes)<-cap*(1+1e-8) or max(slopes)>1e-8 or parity>1e-10:
        raise ValueError("fhan switch boundary derivative or algebra differs")
    return dict(variant=variant,branch_crossing_secants=len(slopes),
                fhan_v_slope_lower_bound=-cap,observed_secant_min=min(slopes),
                observed_secant_max=max(slopes),switch_algebra_max_error=parity,
                contraction_bound_at_declared_h1=contraction(variant,H1))


def clip(u,limit):
    return max(-limit,min(limit,u)) if limit is not None else u


def simultaneous(state,y,ref,variant,limit,oracle=False):
    """Current u appears in updated ESO; solve implicit scalar, not author schedule."""
    if (limit is not None and (not math.isfinite(limit) or limit<=0)
            or not all(math.isfinite(v) for v in (*state,y,ref))):
        raise ValueError("invalid conditional controller state/limit")
    if contraction(variant,H1)>=1:
        raise ValueError("unreviewed fixed point contraction domain")
    v=prior.td(*state[:2],ref,H,variant,oracle)
    z=state[2:]
    fn=prior.alternative_fhan if oracle else fhan

    def cmd(u):
        zn=prior.eso(z,y,u,H,B0,oracle)
        raw=-(fn(v[0]-zn[0],prior.C*(v[1]-zn[1]),prior.R,H1,variant)+zn[2])/B0
        return raw,zn

    def F(u):
        return clip(cmd(u)[0],limit)

    # z3 update independent of held u. Raw magnitude <=(r+|z3+|)/b0.
    bound=(prior.R+abs(cmd(0.)[1][2]))/B0
    if limit is not None:
        bound=min(bound,limit)
    lo,hi=-bound,bound
    if lo-F(lo)>1e-11 or hi-F(hi)<-1e-11:
        raise ValueError("same-sample solution bracket differs")
    if oracle:
        u=0.
        for _ in range(80):
            u=F(u)
    else:
        for _ in range(64):
            mid=(lo+hi)/2
            if mid-F(mid)>0:
                hi=mid
            else:
                lo=mid
        u=(lo+hi)/2
    raw,zn=cmd(u)
    if abs(u-clip(raw,limit))>1e-10:
        raise ValueError("same-sample fixed point residual")
    return (*v,*zn),raw,u


def exact_hold(x,dt,acc):
    return np.asarray([x[0]+dt*x[1]+.5*acc*dt*dt,x[1]+dt*acc])


def case(variant,limit):
    state=(0.,)*5
    independent_state=state
    plant=np.zeros(2)
    same_input=np.zeros(2)
    independent_plant=np.zeros(2)
    previous=0.
    local_same_state_max=0.
    local_u_parity=0.
    fixed_residual=0.
    local_explicit={"listed":0.,"predict":0.}
    native_exact=np.zeros(2)
    ind_closed=np.zeros(2)
    ind_command=0.
    wrong_raw_feedback_z2=0.
    clipped=0
    errors=[]
    tail=[]
    raw_peak=0.
    segments=0
    stopped=False
    for k in range(round(prior.DURATION/H)):
        t=k*H
        ref=1. if t>=.2 else 0.
        y=float(plant[0])
        next_state,raw,u=simultaneous(state,y,ref,variant,limit)
        alt,alt_raw,alt_u=simultaneous(state,y,ref,variant,limit,True)
        local_same_state_max=max(local_same_state_max,max(abs(a-b) for a,b in
                                 zip(next_state,alt,strict=True)),abs(raw-alt_raw))
        local_u_parity=max(local_u_parity,abs(u-alt_u))
        fixed_residual=max(fixed_residual,abs(u-clip(raw,limit)))
        for name in local_explicit:
            # Identical old state and measured y, not repeated explicit trajectories.
            _,_,other_u=prior.controller(state,y,ref,previous,H,B0,H1,variant,
                                          name,limit,"actual")
            local_explicit[name]=max(local_explicit[name],abs(u-other_u))
        if abs(raw-u)>1e-10:
            clipped+=1
            wrong=prior.eso(state[2:],y,raw,H,B0)
            wrong_raw_feedback_z2=max(wrong_raw_feedback_z2,abs(wrong[1]-next_state[3]))
        independent_state,_,iu=simultaneous(independent_state,float(independent_plant[0]),
                                             ref,variant,limit,True)
        ind_command=max(ind_command,abs(u-iu))
        for a,b,f in prior.disturbance_segments(t,H):
            dt=b-a
            acc=f+prior.B*u
            plant=rk4(lambda _,q,acc=acc: np.array([q[1],acc]),a,plant,dt)
            same_input=exact_hold(same_input,dt,acc)
            independent_plant=exact_hold(independent_plant,dt,f+prior.B*iu)
            segments+=1
        native_exact=np.maximum(native_exact,abs(plant-same_input))
        ind_closed=np.maximum(ind_closed,abs(plant-independent_plant))
        state=next_state
        previous=u
        e=float(plant[0])-ref
        errors.append(e)
        if t+H>=prior.DURATION-1:
            tail.append(e)
        raw_peak=max(raw_peak,abs(raw))
        if max(abs(v) for v in (*state,*plant,*independent_state,*independent_plant)) > (
                prior.SCOPE_BOUND):
            stopped=True
            break
    return dict(variant=variant,conditional_applied_limit=limit,ticks=len(errors),
                native_segments=segments,
                stopped_scope=stopped,fixed_point_residual_max=fixed_residual,
                same_state_independent_transition_max=local_same_state_max,
                same_state_independent_u_max=local_u_parity,
                same_state_explicit_order_applied_u_difference_max=local_explicit,
                same_input_native_position_speed_max=native_exact.tolist(),
                independently_evolved_position_speed_max=ind_closed.tolist(),
                independently_evolved_applied_u_max=ind_command,
                max_wrong_raw_feedback_z2_delta=wrong_raw_feedback_z2,
                clipped_ticks=clipped,peak_raw_demand=raw_peak,
                raw_reference_rms=float(np.sqrt(np.mean(np.array(errors)**2))),
                final_1s_rms=(float(np.sqrt(np.mean(np.array(tail)**2))) if not stopped else None),
                endpoint_position=float(plant[0]),endpoint_td_position=state[0])


def run():
    for rel,digest in PINS.items():
        q=ROOT/rel
        if q.resolve()!=q or sha(q.read_bytes())!=digest:
            raise ValueError("reviewed native dependency differs")
    rows=[case("printed",None),case("dimensional",None),case("dimensional",2.)]
    return dict(schema="oeal.classic-han-simultaneous/1",doi=DOI,
                source_scope=("Institutional PDF indexed text and page903 visual Eq26; "
                              "no local binary"),
                source_url=SOURCE_URL,prior_pdf_sha256=prior.SOURCE_SHA,
                source_pdf_binary_reverified=False,code_pins=PINS,
                runner_sha256=sha(Path(__file__).read_bytes()),
                normalized_scope=dict(h_s=H,h1_s=H1,b0=B0,b=prior.B,r=prior.R,r0=prior.R0,c=prior.C),
                boundary_checks=[boundary_check(v) for v in ("printed","dimensional")],
                rows=rows,actual_new_native_segments=sum(r["native_segments"] for r in rows),
                prior_explicit_trajectories_replayed=False,actual_author_order_known=False,
                original_numerical_acceptance=False,independent_hardware=False,
                scope=("Current-sample algebraic hypothesis with same-sample measured y. "
                       "Unique scalar solution for stated map, not proof of closed-loop stability, "
                       "author scheduling or motor/actuator. Prior explicit trajectory failures "
                       "retained; normalized same-input and independently evolved checks "
                       "separate."))


if __name__=="__main__":
    print(canonical(run()).decode(),end="")
